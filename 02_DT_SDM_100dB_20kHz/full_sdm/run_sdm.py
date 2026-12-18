"""Actual all-MOS/MIM SDM simulations; external fixtures only in the bench."""
from pathlib import Path
import os,subprocess,json,argparse,re,time,shutil,hashlib
import numpy as np

SOURCE_ROOT=Path(__file__).resolve().parent
ROOT=Path(os.environ.get('SDM_DESIGN_DIR',SOURCE_ROOT)).resolve()
EXE=SOURCE_ROOT.parent/'ota/tools/Spice64/bin/ngspice_con.exe'
LIB=Path('E:/Qoder_proj/sky130_pdk/sky130/continuous/sky130.lib.spice')
DUT=ROOT/'sdm3.spi'
CFG=json.loads((ROOT/'config.json').read_text())

def run(name,deck,timeout=300):
    if DUT.name.endswith('_fast.spi'):name='fast_'+name
    name += '_' + hashlib.sha256(DUT.read_bytes()+deck.encode()).hexdigest()[:10]
    folder=ROOT/'results'/name;folder.mkdir(parents=True,exist_ok=True)
    snapshot=folder/'dut_snapshot.spi';shutil.copyfile(DUT,snapshot)
    deck=deck.replace(DUT.as_posix(),snapshot.as_posix())
    p=folder/'bench.spi';p.write_text(deck,encoding='ascii');log=folder/'ngspice.log'
    env=os.environ.copy();env['OMP_NUM_THREADS']='1';start=time.monotonic()
    result=subprocess.run([str(EXE),'-n','-b','-o',str(log),str(p)],cwd=folder,env=env,capture_output=True,text=True,timeout=timeout)
    (folder/'console.txt').write_text(result.stdout+result.stderr)
    (folder/'run_metadata.json').write_text(json.dumps({'dut_sha256':hashlib.sha256(snapshot.read_bytes()).hexdigest(),
        'elapsed_s':time.monotonic()-start,'ngspice_returncode':result.returncode},indent=2))
    content=log.read_text(errors='replace')
    if result.returncode or re.search(r'(?im)^Error|fatal error|timestep too small',content):
        raise RuntimeError(f'{name}: see {log}\n'+content[-2000:])
    return folder,content,time.monotonic()-start

def head(corner='tt',vdd=1.8,temp=27):
    if DUT.name.endswith('_fast.spi'):
        assert corner in {'tt','ss','ff','sf','fs'},'Shared model cards are deterministic-only; use the native PDK netlist for Monte Carlo.'
        mapping=json.loads((ROOT/'model_mapping.json').read_text())
        assert mapping['source_sha256']==CFG['netlist_sha256'],'Rebuild compiled models: source has changed.'
        assert mapping['generated_sha256']==hashlib.sha256(DUT.read_bytes()).hexdigest(),'Compiled model hash mismatch.'
    return f'''* Full SDM testbench: only external references, input, clock/reset.
.lib "{LIB.as_posix()}" {corner}
.include "{DUT.as_posix()}"
.options reltol=1e-4 abstol=1e-12 vntol=1e-7 method=gear itl4=100
.temp {temp}
VDD vdd 0 {vdd}
VCM vcm 0 0.9
VP vp 0 1.3
VN vn 0 0.5
'''

def clock_check():
    fs=CFG['fs_Hz'];ts=1/fs
    deck=head()+f'''
VCLK clk 0 PULSE(0 1.8 2n 500p 500p {ts/2-500e-12:.12g} {ts:.12g})
VRST rst 0 PWL(0 1.8 500n 1.8 501n 0)
XPH vdd 0 clk rst p1 p1b ps psb pq pqb p2 p2b p1l p1lb phases
* Representative distributed clock-gate load, not an ideal clock replacement.
CL1 p1 0 1p
CL2 p2 0 2p
CLQ pq 0 1p
.control
set num_threads=1
set wr_singlescale
set wr_vecnames
set numdgt=12
tran 100p 2u 0 300p
wrdata clocks.dat v(clk) v(rst) v(p1) v(p1l) v(ps) v(pq) v(p2)
quit
.endc
.end
'''
    folder,_,secs=run('clocks',deck)
    d=np.loadtxt(folder/'clocks.dat',skiprows=1);t=d[:,0];mask=t>1e-6
    levels=d[mask,1:];threshold=.9
    p1=d[:,3]>.9;p2=d[:,7]>.9
    overlap=np.any(p1[mask]&p2[mask])
    def edges(column):
        high=d[:,column]>.9;ix=np.flatnonzero((~high[:-1])&high[1:])+1
        return t[ix[t[ix]>1e-6]]
    result={'overlap':bool(overlap),'phi1_rise_ns':(edges(3)*1e9).tolist(),
            'sum_rise_ns':(edges(5)*1e9).tolist(),'quant_rise_ns':(edges(6)*1e9).tolist(),
            'phi2_rise_ns':(edges(7)*1e9).tolist(),'seconds':secs}
    (folder/'metrics.json').write_text(json.dumps(result,indent=2));return result

def quantizer_check():
    fs=CFG['fs_Hz'];ts=1/fs;G=CFG['passive_sum_divisor'];hold=5*ts
    # Differential ramp covers every decision level; changes happen while reset.
    levels=[-.78,-.60,-.37,-.13,.13,.37,.60,.78]
    pts=[(0,levels[0])]
    for n in range(1,len(levels)):
        pts += [(n*hold,levels[n-1]),(n*hold+10e-9,levels[n])]
    pwl=' '.join(f'{t:.12g} {v:.12g}' for t,v in pts)
    pins=' '.join(f'q{j} qb{j}' for j in range(1,8))
    saves=' '.join(f'v(q{j}) v(qb{j})' for j in range(1,8))
    deck=head()+f'''
VTEST vd 0 PWL({pwl})
EP sp vcm vd 0 {1/(2*G):.12g}
EN sn vcm vd 0 {-1/(2*G):.12g}
VCLK clk 0 PULSE(0 1.8 50n 500p 500p 60n {ts:.12g})
VRST rst 0 PWL(0 1.8 20n 1.8 21n 0)
XQ vdd 0 vp vn vcm clk rst sp sn {pins} b2 b1 b0 quant3
.control
set num_threads=1
set wr_singlescale
set wr_vecnames
set numdgt=12
tran 200p {len(levels)*hold:.12g} 0 1n
wrdata quantizer.dat v(vd) v(clk) {saves} v(b2) v(b1) v(b0)
quit
.endc
.end
'''
    folder,_,secs=run('quantizer',deck)
    d=np.loadtxt(folder/'quantizer.dat',skiprows=1);results=[]
    for n,value in enumerate(levels):
        at=n*hold+3*ts+57e-9
        sample=np.array([np.interp(at,d[:,0],d[:,j]) for j in range(1,d.shape[1])])
        qs=sample[2:16:2];qbs=sample[3:16:2];code=int(np.sum(qs>.9))
        binary=int(sample[16]>.9)*4+int(sample[17]>.9)*2+int(sample[18]>.9)
        valid=bool(np.all(((qs<.18)&(qbs>1.62))|((qs>1.62)&(qbs<.18))))
        results.append({'input_V':value,'thermometer_count':code,'binary_code':binary,'expected':n,'valid':valid})
    result={'levels':results,'all_passed':all(x['valid'] and x['thermometer_count']==x['expected'] and x['binary_code']==x['expected'] for x in results),'seconds':secs}
    (folder/'metrics.json').write_text(json.dumps(result,indent=2));return result

def full(cycles=128,amplitude=.4,fin=3750,corner='tt',vdd=1.8,temp=27,maxstep=4e-9,reltol=1e-4):
    ts=1/CFG['fs_Hz'];reset_end=1e-6;stop=reset_end+cycles*ts
    qp=' '.join(f'q{j}' for j in range(1,8));qv=' '.join(f'v(q{j})' for j in range(1,8))
    iv=CFG['IREF_uA']
    deck=head(corner,vdd,temp).replace('reltol=1e-4',f'reltol={reltol:g}')+f'''
VINP vip 0 SIN(0.9 {amplitude/2:.12g} {fin:.12g})
VINN vin 0 SIN(0.9 {-amplitude/2:.12g} {fin:.12g})
IREF1 vdd iref1 {iv[0]}u
IREF2 vdd iref2 {iv[1]}u
IREF3 vdd iref3 {iv[2]}u
VCLK clk 0 PULSE(0 {vdd} 2n 500p 500p {ts/2-500e-12:.12g} {ts:.12g})
VRST rst 0 PWL(0 {vdd} {reset_end:.12g} {vdd} {reset_end+1e-9:.12g} 0)
XDUT vdd 0 vcm vp vn vip vin iref1 iref2 iref3 clk rst b2 b1 b0 {qp} x1p x1n x2p x2n x3p x3n sdm3
.save v(x1p) v(x1n) v(x2p) v(x2n) v(x3p) v(x3n) {qv} v(b2) v(b1) v(b0) v(xdut.p1) v(xdut.ps) v(xdut.pq) v(xdut.p2) v(xdut.sum_p) v(xdut.sum_n) v(vdd) i(VDD) v(vp) i(VP) v(vn) i(VN) v(clk) v(rst)
.control
set num_threads=1
set wr_singlescale
set wr_vecnames
set numdgt=12
tran 500p {stop:.12g} 0 {maxstep:.12g}
let s1=v(x1p)-v(x1n)
let s2=v(x2p)-v(x2n)
let s3=v(x3p)-v(x3n)
let cm1=(v(x1p)+v(x1n))/2
let cm2=(v(x2p)+v(x2n))/2
let cm3=(v(x3p)+v(x3n))/2
let sumdiff=v(xdut.sum_p)-v(xdut.sum_n)
let pwr=-v(vdd)*i(VDD)
let pref=-v(vp)*i(VP)-v(vn)*i(VN)
wrdata full.dat s1 s2 s3 cm1 cm2 cm3 {qv} v(b2) v(b1) v(b0) v(xdut.p1) v(xdut.ps) v(xdut.pq) v(xdut.p2) sumdiff pwr pref
quit
.endc
.end
'''
    folder,log,secs=run(f'full_{corner}_{cycles}',deck,timeout=max(1800,cycles*40))
    d=np.loadtxt(folder/'full.dat',skiprows=1)
    t=d[:,0];active=t>reset_end+10*ts
    # Read during integration, long after the comparator evaluates.
    clock_edges=np.flatnonzero((d[:-1,20]<vdd/2)&(d[1:,20]>=vdd/2))+1
    times=t[clock_edges]+20e-9;times=times[(times>reset_end+10*ts)&(times<stop-5e-9)]
    samples=np.vstack([np.interp(times,t,d[:,j]) for j in range(1,d.shape[1])]).T
    q=samples[:,6:13];count=np.sum(q>vdd/2,axis=1)
    valid=np.all((q<vdd*.1)|(q>vdd*.9),axis=1)
    mono=np.all(np.diff((q>vdd/2).astype(int),axis=1)<=0,axis=1)
    binary=(samples[:,13:16]>vdd/2).astype(int)@np.array([4,2,1])
    # Average total core supply plus references; clocks/reset source delivery excluded.
    power=np.trapz(d[active,22],t[active])/(t[active][-1]-t[active][0])
    pref=np.trapz(d[active,23],t[active])/(t[active][-1]-t[active][0])
    result={'cycles':cycles,'input_peak_V':amplitude,'input_frequency_Hz':fin,'reltol':reltol,'samples':len(times),'valid_fraction':float(np.mean(valid)),
            'monotonic_fraction':float(np.mean(mono)),
            'binary_consistency_fraction':float(np.mean(binary==count)),
            'code_min':int(min(count)),'code_max':int(max(count)),
            'state_peaks_V':np.max(abs(d[active,1:4]),axis=0).tolist(),
            'cm_mean_V':(np.trapz(d[active,4:7],t[active],axis=0)/(t[active][-1]-t[active][0])).tolist(),
            'core_power_mW':float(power*1e3),'reference_power_mW':float(pref*1e3),'seconds':secs}
    np.savetxt(folder/'samples.csv',np.c_[times,count,samples],delimiter=',')
    (folder/'metrics.json').write_text(json.dumps(result,indent=2));return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['clocks','quantizer','full']);p.add_argument('--cycles',type=int,default=128)
    p.add_argument('--fast',action='store_true')
    p.add_argument('--fin',type=float,default=3750)
    p.add_argument('--amplitude',type=float,default=.4)
    p.add_argument('--reltol',type=float,default=1e-4)
    args=p.parse_args()
    if args.fast:DUT=ROOT/'sdm3_fast.spi'
    print(json.dumps({'clocks':clock_check,'quantizer':quantizer_check,'full':lambda:full(args.cycles,args.amplitude,args.fin,reltol=args.reltol)}[args.mode](),indent=2))
