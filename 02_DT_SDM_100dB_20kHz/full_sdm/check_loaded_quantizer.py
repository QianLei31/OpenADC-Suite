"""Check decision thresholds with the real passive SC summation attached.
Unlike the prior comparator test, its signal inputs are floating sampled nodes.
"""
import argparse,json,numpy as np
import run_sdm as r
r.DUT=r.ROOT/'sdm3_fast.spi';T=1/r.CFG['fs_Hz'];hold=4*T
parser=argparse.ArgumentParser();parser.add_argument('--first-threshold',action='store_true')
parser.add_argument('--fine-first',action='store_true',help='Characterize the first positive threshold; not a pass/fail test.')
parser.add_argument('--toggle',action='store_true',help='Change sign/code every clock to check fresh-decision timing.')
parser.add_argument('--corner',default='tt');parser.add_argument('--vdd',type=float,default=1.8);parser.add_argument('--temp',type=float,default=27)
parser.add_argument('--threads',type=int,default=2);args=parser.parse_args()
levels=[];expected=[]
for j in range(1,8):
    threshold=(2*j-8)*.8/7
    levels += [threshold-.015,threshold+.015];expected += [j-1,j]
if args.first_threshold:
    levels=np.linspace(.22,.34,7).tolist()
    expected=np.searchsorted((2*np.arange(1,8)-8)*.8/7,levels,side='right').tolist()
if args.fine_first:
    levels=[.226,.228,.230,.232,.234,.236]
    expected=np.searchsorted((2*np.arange(1,8)-8)*.8/7,levels,side='right').tolist()
if args.toggle:
    hold=T
    levels=[v for a in [.7007142857,.6707142857,.4721428571,.4421428571,.2435714286,.2135714286,.015] for v in [-a,a]]*2
    expected=np.searchsorted((2*np.arange(1,8)-8)*.8/7,levels,side='right').tolist()
pts=[(0,levels[0])]
for k,v in enumerate(levels[1:],1):pts += [(k*hold,levels[k-1]),(k*hold+1e-9,v)]
pwl=' '.join(f'{t:.12g} {v:.12g}' for t,v in pts)
qp=' '.join(f'q{j} qb{j}' for j in range(1,8));qv=' '.join(f'v(q{j})' for j in range(1,8))
deck=r.head(args.corner,args.vdd,args.temp).replace('.options reltol=','.options klu reltol=')+f'''
VIN vd 0 PWL({pwl})
EP ip vcm vd 0 .5
EN im vcm vd 0 -.5
VCLK clk 0 PULSE(0 {args.vdd} 2n 500p 500p {T/2-500e-12:.12g} {T:.12g})
VRST rst 0 PWL(0 {args.vdd} 50n {args.vdd} 51n 0)
XR rst rstb vdd 0 invbuf
XPH vdd 0 clk rst p1 p1b ps psb pq pqb p2 p2b p1l p1lb phases
XSUM vdd 0 vcm ip im vcm vcm vcm vcm vcm vcm p1 p1b p1l p1lb ps psb rst rstb sp sn csum
XQ vdd 0 vp vn vcm pq rst sp sn {qp} b2 b1 b0 quant3
.control
set num_threads={args.threads}
set wr_singlescale
set wr_vecnames
set numdgt=12
tran 500p {len(levels)*hold:.12g} 0 2n
wrdata loaded_quantizer.dat v(vd) v(sp) v(sn) v(pq) {qv} v(b2) v(b1) v(b0) v(p2) v(p1)
quit
.endc
.end
'''
name='loaded_quantizer_toggle' if args.toggle else ('loaded_quantizer_first_threshold_sweep' if args.first_threshold else 'loaded_quantizer_thresholds')
if args.fine_first:name='loaded_quantizer_first_threshold_fine'
f,_,secs=r.run(name,deck,timeout=1200)
d=np.loadtxt(f/'loaded_quantizer.dat',skiprows=1);result=[]
for k,(v,want) in enumerate(zip(levels,expected)):
    evaluation_cycle=0 if args.toggle else 3
    at=k*hold+evaluation_cycle*T+120e-9
    s=np.array([np.interp(at,d[:,0],d[:,j]) for j in range(1,d.shape[1])])
    half=args.vdd/2
    count=int(np.sum(s[4:11]>half));binary=int((s[11:14]>half).astype(int)@np.array([4,2,1]))
    rises=np.flatnonzero((d[:-1,15]<half)&(d[1:,15]>=half))+1
    times=d[rises,0];times=times[(times>k*hold+evaluation_cycle*T)&(times<k*hold+(evaluation_cycle+1)*T)]
    early=np.array([np.interp(times[0]-.5e-9,d[:,0],d[:,j]) for j in range(5,15)])
    early_code=int(sum(early[:7]>half));early_valid=bool(np.all((early[:7]<args.vdd*.1)|(early[:7]>args.vdd*.9)))
    early_binary=int((early[7:]>half).astype(int)@np.array([4,2,1]))
    result.append({'unscaled_sum_V':v,'expected_code':want,'actual_thermometer_count':count,'binary_code':binary,
       'sampled_sum_diff_V':float(s[1]-s[2]),'sampled_sum_CM_V':float((s[1]+s[2])/2),
       'code_before_phi2':early_code,'binary_before_phi2':early_binary,'valid_before_phi2':early_valid,
       'passed':bool(count==want and binary==want and early_code==want and early_binary==want and early_valid)})
summary={'scope':'Real MOS passive sum and quantizer; upstream states externally held at zero differential',
 'corner':args.corner,'vdd_V':args.vdd,'temperature_C':args.temp,
 'changes_every_clock':args.toggle,
 'phase_overlap':bool(np.any((d[:,15]>args.vdd/2)&(d[:,16]>args.vdd/2))),
 'diagnostic_only':args.fine_first,
 'all_passed':None if args.fine_first else (all(x['passed'] for x in result) and not np.any((d[:,15]>args.vdd/2)&(d[:,16]>args.vdd/2))),
 'points':result,'elapsed_s':secs}
if args.fine_first:
    lo=[x['unscaled_sum_V'] for x in result if x['binary_code']==4]
    hi=[x['unscaled_sum_V'] for x in result if x['binary_code']==5]
    summary['first_positive_threshold_bracket_V']=[max(lo) if lo else None,min(hi) if hi else None]
(f/'metrics.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
