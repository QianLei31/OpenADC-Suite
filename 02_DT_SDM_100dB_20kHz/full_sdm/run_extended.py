"""Continuous full-transistor transient with progress checkpoints.

No state reset/restart between checkpoints. The authoritative DUT is unmodified.
"""
import argparse,re,json,time
import numpy as np
import run_sdm as r

def analyze(folder,fs,fin,amplitude,discard=64):
    d=np.loadtxt(folder/'full.dat',skiprows=1);t=d[:,0]
    edges=np.flatnonzero((d[:-1,20]<.9)&(d[1:,20]>=.9))+1
    times=t[edges]+20e-9
    times=times[(times>1e-6+discard/fs)&(times<t[-1]-5e-9)]
    vals=np.array([np.interp(times,t,d[:,k]) for k in range(1,d.shape[1])]).T
    q=(vals[:,6:13]>.9).astype(int);counts=np.sum(q,axis=1)
    binary=(vals[:,13:16]>.9).astype(int)@np.array([4,2,1])
    v=(2*counts-7)*.8/7
    active=t>1e-6+discard/fs
    measured={'samples_after_discard':len(times),'input_frequency_Hz':fin,'input_peak_V':amplitude,
        'post_reset_clock_cycles':int(round((t[-1]-1e-6)*fs)),
        'valid_thermometer_fraction':float(np.mean(np.all((vals[:,6:13]<.18)|(vals[:,6:13]>1.62),axis=1))),
        'monotonic_fraction':float(np.mean(np.all(np.diff(q,axis=1)<=0,axis=1))),
        'binary_consistency_fraction':float(np.mean(binary==counts)),
        'code_range':[int(min(counts)),int(max(counts))],
        'state_peak_V':np.max(abs(d[active,1:4]),axis=0).tolist(),
        'sampled_state_peak_V':np.max(abs(vals[:,:3]),axis=0).tolist(),
        'mean_CM_V':(np.trapz(d[active,4:7],t[active],axis=0)/(t[active][-1]-t[active][0])).tolist(),
        'core_power_mW':float(np.trapz(d[active,22],t[active])/(t[active][-1]-t[active][0])*1e3),
        'reference_power_mW':float(np.trapz(d[active,23],t[active])/(t[active][-1]-t[active][0])*1e3)}
    # Approximate end-of-record trend versus first retained quarter. Flag only;
    # a finite record never constitutes a long-term stability guarantee.
    measured['state_last_quarter_peak_V']=np.max(abs(vals[-max(1,len(vals)//4):,:3]),axis=0).tolist()
    if d.shape[1]>=31:
        pre=t[edges]-.5e-9
        keep=(pre>1e-6+discard/fs)&(t[edges]+20e-9<t[-1]-5e-9)
        pre=pre[keep];post=t[edges][keep]+20e-9
        dv=np.array([np.interp(pre,t,d[:,j]) for j in range(24,31)]).T
        qv=np.array([np.interp(post,t,d[:,j]) for j in range(7,14)]).T
        invalid=np.any((dv>=.18)&(dv<=1.62),axis=1)
        mismatch=np.sum(dv>.9,axis=1)!=np.sum(qv>.9,axis=1)
        measured['dac_setup_checks']=len(pre)
        measured['dac_setup_violations']=int(np.sum(invalid|mismatch))
        measured['dac_setup_check_note']='DWA output count/rails 0.5ns before phi2 compared with quantizer final count at phi2+20ns.'
    measured['phase_overlap']=bool(np.any((d[active,17]>.9)&(d[active,20]>.9)))
    measured['SNDR_dB']=None
    measured['SNDR_note']='Insufficient in-band FFT resolution; this is a functional transient.'
    np.savetxt(folder/'samples.csv',np.c_[times,counts,binary,v,vals[:,:6]],delimiter=',',
        header='time_s,thermometer_code,binary_code,decoded_V,x1_V,x2_V,x3_V,cm1_V,cm2_V,cm3_V',comments='')
    (folder/'metrics.json').write_text(json.dumps(measured,indent=2));return measured

def main():
    p=argparse.ArgumentParser();p.add_argument('--cycles',type=int,default=320)
    p.add_argument('--fin',type=float,default=20000);p.add_argument('--amplitude',type=float,default=.4)
    p.add_argument('--reltol',type=float,default=1e-4);p.add_argument('--threads',type=int,default=1)
    p.add_argument('--chunk',type=int,default=64);p.add_argument('--solver',choices=['klu','sparse'],default='klu')
    a=p.parse_args();r.DUT=r.ROOT/'sdm3_fast.spi';fs=r.CFG['fs_Hz']
    old=r.SOURCE_ROOT/'results/fast_full_tt_32_b4ec9d4d27'
    deck=(old/'bench.spi').read_text().replace((old/'dut_snapshot.spi').as_posix(),r.DUT.as_posix())
    deck=deck.replace('.options reltol=1e-4',f'.options {a.solver} reltol={a.reltol:g}')
    deck=deck.replace('set num_threads=1',f'set num_threads={a.threads}')
    dvec=' '.join(f'v(xdut.d{j})' for j in range(1,8))
    qvec=' '.join(f'v(q{j})' for j in range(1,8))
    deck=deck.replace('.save v(x1p)',f'.save {dvec} v(x1p)')
    deck=re.sub(r'(?m)^wrdata full.dat .+$',lambda m:m[0]+' '+dvec,deck)
    for stage,current in enumerate(r.CFG['IREF_uA'],1):
        deck=re.sub(rf'IREF{stage} vdd iref{stage} [^\n]+',f'IREF{stage} vdd iref{stage} {current}u',deck)
    deck=re.sub(r'VINP vip 0 SIN\([^\n]+',f'VINP vip 0 SIN(0.9 {a.amplitude/2:.12g} {a.fin:.12g})',deck)
    deck=re.sub(r'VINN vin 0 SIN\([^\n]+',f'VINN vin 0 SIN(0.9 {-a.amplitude/2:.12g} {a.fin:.12g})',deck)
    ends=[1e-6+n/fs for n in range(a.chunk,a.cycles,a.chunk)]
    stops=''.join(f'stop when time = {t:.15g}\n' for t in ends)
    # stop/resume are ngspice continuation; internal capacitors and MOS states
    # are retained. Checkpoint output is for inspecting progress, not an FFT.
    launch=stops+f'tran 500p {1e-6+a.cycles/fs:.15g} 0 4n\n'
    for n,tend in enumerate(ends,1):
        launch+=f'echo CHECKPOINT_CLOCKS {n*a.chunk}\nwrdata checkpoint.dat v(x1p) v(x1n) v(x2p) v(x2n) v(x3p) v(x3n) v(b2) v(b1) v(b0) v(xdut.p2) {qvec} {dvec} v(xdut.pq) v(xdut.p1)\nrusage\nresume\n'
    deck=re.sub(r'tran 500p [^\n]+\n',launch,deck).replace('quit\n','rusage all\nquit\n')
    folder,_,secs=r.run(f'extended_{a.cycles}_{a.fin:g}Hz_{a.solver}_t{a.threads}',deck,timeout=max(7200,a.cycles*60))
    result=analyze(folder,fs,a.fin,a.amplitude,min(64,a.cycles//4));result['elapsed_s']=secs
    result['folder']=str(folder);result['reltol']=a.reltol
    (folder/'metrics.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))

if __name__=='__main__':main()
