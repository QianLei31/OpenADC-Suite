"""Deterministic transistor checks of selected SC noise sideband transfers.

Inject a small current at the dominant input-pair drain/source noise port;
calibrate its stationary input-equivalent voltage with a separate AC run.
This validates transfer only, not an intrinsic transient-noise simulation.
"""
import json,re,argparse,hashlib
import numpy as np
import run_ota as r

FS=5.12e6;FB=20e3;IAMP=50e-9;UAMP=50e-6
OUT='results/sampled_noise/sideband_checks'
base=(r.ROOT/'results/sc_tt_1.80_+27/bench.spi').read_text()
parser=argparse.ArgumentParser()
parser.add_argument('--reuse-existing',action='store_true',help='Only reuse sideband samples from a matching DUT and base bench.')
args=parser.parse_args()
signature=hashlib.sha256(r.DUT.read_bytes()+base.encode()).hexdigest()
signature_file=r.ROOT/OUT/'source_signature.txt'
if args.reuse_existing:
    assert signature_file.exists() and signature_file.read_text().strip()==signature, 'Cached sideband sources changed; run without --reuse-existing.'
# Keep original phase timing, increase observation length.
TEND=1e-6+512/FS

def fit_complex(t,y):
    select=t>=1e-6+64/FS;t=t[select];y=y[select]
    tt=(t-t.mean())/(t.max()-t.min())
    design=np.c_[np.cos(2*np.pi*FB*t),np.sin(2*np.pi*FB*t),np.ones(t.size),tt,tt**2,tt**3]
    c=np.linalg.lstsq(design,y,rcond=None)[0]
    residual=y-design@c
    return complex(c[0],-c[1]),float(np.sqrt(np.mean(residual**2))),float(np.linalg.cond(design))

def run(case,fin=FB,maxstep=None):
    text=base
    amp=UAMP if case=='signal' else 0
    text=re.sub(r'^VERR err vss .*$',f'VERR err vss SIN(0 {amp} {FB})',text,flags=re.M)
    if case!='signal':
        text=text.replace('.control',f'INOISE xota.a1 xota.tail SIN(0 {IAMP} {fin})\n.control')
    if maxstep is None:maxstep=min(1e-9,1/(40*fin))
    text=re.sub(r'^tran .*$',f'tran {maxstep:.12g} {TEND:.12g} 0 {maxstep:.12g}',text,flags=re.M)
    folder,_,secs=r.run_deck(case,text,OUT,timeout=90)
    d=np.loadtxt(folder/'switched.dat',skiprows=1)
    t=1e-6+np.arange(512)/FS+179e-9
    y=np.interp(t,d[:,0],d[:,1]);h,res,cond=fit_complex(t,y)
    row={'case':case,'injection_frequency_Hz':fin,'sampled_output_tone_V':abs(h),
         'fit_residual_rms_V':res,'fit_condition':cond,'seconds':secs,'maxstep_s':maxstep}
    np.savetxt(folder/'samples.csv',np.c_[t,y],delimiter=',',header='time_s,output_diff_V',comments='')
    print(json.dumps(row),flush=True);return row

ac=r.preamble()+f'''
VINP vinp vss 0.9
VINN vinn vss 0.9
INOISE xota.a1 xota.tail DC 0 AC 1
XOTA vss iref vdd vinn vinp vocm outn outp ota_stage1
CLP outp vss {r.CEFF:.12g}
CLN outn vss {r.CEFF:.12g}
.control
set noaskquit
set wr_singlescale
set wr_vecnames
set numdgt=12
ac dec 100 1 1G
let response=v(outp)-v(outn)
let hr=real(response)
let hi=imag(response)
wrdata port_transfer.dat hr hi
quit
.endc
.end
'''
folder,_,_=r.run_deck('calibrate_current_port',ac,OUT)
hI=np.loadtxt(folder/'port_transfer.dat',skiprows=1)
hV=np.loadtxt(r.ROOT/'results/ac_tt_1.80_+27/ac.dat',skiprows=1)
ratio=(hI[:,1]+1j*hI[:,2])/(hV[:,1]+1j*hV[:,2])
result_path=r.ROOT/OUT/'sideband_results.json'
rows=json.loads(result_path.read_text()) if args.reuse_existing and result_path.exists() else [run('signal')]
signal=next(x for x in rows if x['case']=='signal');signal_gain=signal['sampled_output_tone_V']/UAMP
for k in [0,1,2,4,8]:
    case=f'noise_alias{k}'
    if any(x['case']==case for x in rows):continue
    fin=k*FS+FB;row=run(case,fin)
    equiv=abs(np.interp(fin,hI[:,0],ratio))
    row['stationary_input_equivalent_V_per_A']=equiv
    row['SC_input_equivalent_transfer_magnitude']=row['sampled_output_tone_V']/(IAMP*equiv*signal_gain)
    rows.append(row)
    result_path.write_text(json.dumps(rows,indent=2))
if not any(x['case']=='noise_alias4_halfstep' for x in rows):
    fin=4*FS+FB;row=run('noise_alias4_halfstep',fin,maxstep=.5e-9)
    equiv=abs(np.interp(fin,hI[:,0],ratio))
    row['stationary_input_equivalent_V_per_A']=equiv
    row['SC_input_equivalent_transfer_magnitude']=row['sampled_output_tone_V']/(IAMP*equiv*signal_gain)
    rows.append(row)
result_path.write_text(json.dumps(rows,indent=2))
signature_file.write_text(signature+'\n')
print(json.dumps(rows,indent=2))
