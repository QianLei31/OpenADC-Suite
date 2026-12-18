"""Reproducible SKY130 ngspice checks for the first-integrator OTA.

All gain/input/output quantities are differential. Capacitors are per side.
No PDK or original reference files are edited. Only testbench sources may be
ideal; the DUT contains PDK MOS devices plus physical-design placeholder R/C.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import time
import numpy as np

ROOT=Path(__file__).resolve().parent
EXE=ROOT/'tools/Spice64/bin/ngspice_con.exe'
LIB=Path('E:/Qoder_proj/sky130_pdk/sky130/continuous/sky130.lib.spice')
DUT=ROOT/'ota_stage1.spi'
CS=20e-12
CI=CS/1.18519855279
CP=.1*CI
CL=2e-12
CEFF=CL+CI*(CS+CP)/(CI+CS+CP)
BETA=CI/(CI+CS+CP)

def preamble(corner='tt',supply=1.8,temp=27,dut=DUT,iref=50e-6):
    bias='iref vss' if '* BIAS_POLARITY=PMOS' in Path(dut).read_text() else 'vdd iref'
    return f'''* SDM first-integrator OTA characterization
.lib "{LIB.as_posix()}" {corner}
.include "{Path(dut).as_posix()}"
.options reltol=2e-5 abstol=1e-12 vntol=1e-7 gmin=1e-12 method=gear
.temp {temp}
.param supply={supply} vcm=0.9
.param cs={CS:.12g} ci={CI:.12g} cp={CP:.12g} cl={CL:.12g}
VSS vss 0 0
VDD vdd vss {{supply}}
IREF {bias} {iref:.12g}
VCM vocm vss {{vcm}}
'''

def run_deck(name,text,out='results',timeout=90):
    folder=ROOT/out/name
    folder.mkdir(parents=True,exist_ok=True)
    deck=folder/'bench.spi';log=folder/'ngspice.log'
    deck.write_text(text,encoding='ascii')
    env=os.environ.copy();env['OMP_NUM_THREADS']='1'
    start=time.monotonic()
    p=subprocess.run([str(EXE),'-n','-b','-o',str(log),str(deck)],cwd=folder,
                     env=env,capture_output=True,text=True,timeout=timeout)
    (folder/'console.txt').write_text(p.stdout+p.stderr,encoding='utf-8')
    content=log.read_text(errors='replace') if log.exists() else p.stdout+p.stderr
    if p.returncode or re.search(r'(?im)^Error|fatal error|timestep too small',content):
        raise RuntimeError(f'{name}: ngspice failed; see {log}\n'+content[-2500:])
    return folder,content,time.monotonic()-start

def scalar(log,name):
    m=re.search(r'(?im)^'+re.escape(name)+r'\s*=\s*([-+\deE.]+)',log)
    if not m: raise ValueError(f'Missing {name}')
    return float(m.group(1))

def crossing(freq,gain):
    db=20*np.log10(abs(gain));phase=np.unwrap(np.angle(gain))*180/np.pi
    # Positive differential DC gain is required for the chosen feedback sign.
    if abs(phase[0])>90: raise ValueError('Unexpected differential gain polarity')
    falling=np.where((db[:-1]>=0)&(db[1:]<0))[0]
    if len(falling)!=1: raise ValueError(f'Expected one unity crossing, got {len(falling)}')
    k=falling[0];fraction=db[k]/(db[k]-db[k+1])
    f=np.exp(np.log(freq[k])+fraction*np.log(freq[k+1]/freq[k]))
    pm=180+phase[k]+fraction*(phase[k+1]-phase[k])
    return float(f),float(pm)

def ac_noise(corner='tt',supply=1.8,temp=27,out='results',dut=DUT,iref=50e-6):
    name=f'ac_{corner}_{supply:.2f}_{temp:+d}'
    deck=preamble(corner,supply,temp,dut,iref)+f'''
VDIFF vid vss DC 0 AC 1
EIP vinp vocm vid vss 0.5
EIN vinn vocm vid vss -0.5
XOTA vss iref vdd vinn vinp vocm outn outp ota_stage1
CLP outp vss {CEFF:.12g}
CLN outn vss {CEFF:.12g}
.control
set noaskquit
set wr_singlescale
set wr_vecnames
set numdgt=12
op
let power_w=-v(vdd)*i(vdd)
let output_cm=(v(outp)+v(outn))/2
let output_diff=v(outp)-v(outn)
print power_w output_cm output_diff
print v(xota.tail) v(xota.a1) v(xota.a2) v(xota.pn) v(xota.pp) v(xota.vcn) v(xota.vbpc) v(xota.vctrl)
ac dec 100 1 1G
let ad=v(outp)-v(outn)
let ar=real(ad)
let ai=imag(ad)
wrdata ac.dat ar ai
noise v(outp,outn) VDIFF dec 100 1 1G
setplot noise1
wrdata noise.dat onoise_spectrum inoise_spectrum
setplot noise2
print onoise_total inoise_total
quit
.endc
.end
'''
    folder,log,seconds=run_deck(name,deck,out)
    ac=np.loadtxt(folder/'ac.dat',skiprows=1)
    f=ac[:,0];gain=ac[:,1]+1j*ac[:,2]
    ugb,pm=crossing(f,gain);loop_ugb,loop_pm=crossing(f,gain*BETA)
    noise=np.loadtxt(folder/'noise.dat',skiprows=1)
    select=(noise[:,0]>=10)&(noise[:,0]<=20e3)
    # ngspice .noise spectra are V/sqrt(Hz), not noise powers.
    in_noise=np.sqrt(np.trapz(noise[select,2]**2,noise[select,0]))
    result={'corner':corner,'supply_V':supply,'temperature_C':temp,
        'gain_dB':float(20*np.log10(abs(gain[0]))),'UGB_MHz':ugb/1e6,
        'unity_PM_deg':pm,'feedback_crossover_MHz':loop_ugb/1e6,'feedback_PM_deg':loop_pm,
        'power_mW':scalar(log,'power_w')*1e3,'output_cm_V':scalar(log,'output_cm'),
        'output_diff_V':scalar(log,'output_diff'),'CT_input_noise_10Hz_20kHz_uV':float(in_noise*1e6),
        'noise_1kHz_nV_sqrtHz':float(np.interp(1000,noise[:,0],noise[:,2])*1e9),
        'noise_100kHz_nV_sqrtHz':float(np.interp(100e3,noise[:,0],noise[:,2])*1e9),
        'effective_load_pF_per_side':CEFF*1e12,'beta':BETA,'seconds':seconds}
    (folder/'metrics.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result

def feedback(corner='tt',supply=1.8,temp=27,out='results',dut=DUT,step=.384,iref=50e-6,resistive_bias=False):
    """Actual Cs/Ci feedback including intrinsic MOS caps; not switched yet."""
    name=f'feedback_{corner}_{supply:.2f}_{temp:+d}'
    half_input=step/(2*(CS/CI))
    deck=preamble(corner,supply,temp,dut,iref)+f'''
VDIFF vid vss DC 0 AC 1 PWL(0 0 200n 0 201n {2*half_input:.12g} 601n {2*half_input:.12g} 602n 0 1u 0)
EIP srcp vocm vid vss 0.5
EIN srcn vocm vid vss -0.5
CSP srcp vinp {{cs}}
CSN srcn vinn {{cs}}
CFP outn vinp {{ci}}
CFN outp vinn {{ci}}
CPP vinp vss {{cp}}
CPN vinn vss {{cp}}
LBP vocm vinp 1G
LBN vocm vinn 1G
XOTA vss iref vdd vinn vinp vocm outn outp ota_stage1
CLP outp vss {{cl}}
CLN outn vss {{cl}}
.control
set noaskquit
set wr_singlescale
set wr_vecnames
set numdgt=12
ac dec 100 10 1G
let response=v(outp)-v(outn)
let real_response=real(response)
let imag_response=imag(response)
wrdata closed_ac.dat real_response imag_response
noise v(outp,outn) VDIFF dec 100 1 1G
setplot noise1
wrdata closed_noise.dat onoise_spectrum inoise_spectrum
tran 100p 1u 0 200p
let diff=v(outp)-v(outn)
let cm=(v(outp)+v(outn))/2
let virtual_diff=v(vinp)-v(vinn)
wrdata settling.dat diff cm virtual_diff
quit
.endc
.end
'''
    if resistive_bias:
        deck=deck.replace('LBP vocm vinp 1G','RBP vocm vinp 100G noisy=0').replace('LBN vocm vinn 1G','RBN vocm vinn 100G noisy=0')
    folder,log,seconds=run_deck(name,deck,out)
    data=np.loadtxt(folder/'settling.dat',skiprows=1)
    t,y,cm=data[:,0],data[:,1],data[:,2]
    # Positive differential source orientation gives positive commanded output.
    final=float(np.mean(y[(t>=550e-9)&(t<=590e-9)]))
    if final<0:raise ValueError('Feedback sign/step polarity error')
    err85=float(np.interp(286e-9,t,y)-step)
    dyn85=float(np.interp(286e-9,t,y)-final)
    def entry(start,end,target,tol):
        idx=np.where((t>=start)&(t<=end))[0]
        bad=idx[abs(y[idx]-target)>tol]
        if not len(bad):return 0.
        if bad[-1]>=idx[-1]:return None
        return float((t[bad[-1]+1]-start)*1e9)
    noise=np.loadtxt(folder/'closed_noise.dat',skiprows=1)
    use=(noise[:,0]>=10)&(noise[:,0]<=20e3)
    n_ct=np.sqrt(np.trapz(noise[use,2]**2,noise[use,0]))
    # High-frequency output noise sampled once per fs, simple stationary upper
    # proxy. Real SC switched-noise transfer must be computed separately.
    ac=np.loadtxt(folder/'closed_ac.dat',skiprows=1);gain=ac[:,1]+1j*ac[:,2]
    mag=abs(gain);db=20*np.log10(mag/mag[0]);falls=np.where((db[:-1]>=-3)&(db[1:]<-3))[0]
    bw3=None
    if len(falls):
        k=falls[0];weight=(-3-db[k])/(db[k+1]-db[k]);bw3=float(np.exp(np.log(ac[k,0])+weight*np.log(ac[k+1,0]/ac[k,0]))/1e6)
    result={'corner':corner,'supply_V':supply,'temperature_C':temp,'iref_uA':iref*1e6,'resistive_bias_fixture':resistive_bias,
        'commanded_step_V':step,'final_output_V':final,'static_error_uV':(final-step)*1e6,
        'total_error_at85ns_uV':err85*1e6,'dynamic_error_at85ns_uV':dyn85*1e6,
        'total_error_at85ns_percent':abs(err85)/step*100,
        'dynamic_error_at85ns_percent':abs(dyn85)/step*100,
        'rise_last_entry_1pct_ns':entry(201e-9,590e-9,step,.01*step),
        'fall_last_entry_1pct_ns':entry(602e-9,990e-9,0,.01*step),
        'max_cm_error_mV':float(max(abs(cm-.9))*1e3),
        'peak_output_V':float(max(y)),'minimum_output_V':float(min(y)),
        'virtual_diff_peak_mV':float(max(abs(data[:,3]))*1e3),
        'closed_lowfreq_gain':float(abs(gain[0])),
        'closed_3dB_MHz':bw3,
        'closed_peaking_dB':float(20*np.log10(max(abs(gain))/abs(gain[0]))),
        'CT_closed_input_noise_10Hz_20kHz_uV':float(n_ct*1e6),'seconds':seconds}
    (folder/'metrics.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--mode',default='nominal',choices=['nominal','pvt'])
    args=p.parse_args()
    if args.mode=='nominal':
        print(json.dumps(ac_noise(),indent=2))
    else:
        rows=[]
        for corner in ['tt','ss','ff']:
            for supply in [1.62,1.8,1.98]:
                for temp in [-40,27,125]:
                    row=ac_noise(corner,supply,temp);rows.append(row)
                    print(json.dumps(row),flush=True)
        (ROOT/'results/pvt_ac_noise.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
