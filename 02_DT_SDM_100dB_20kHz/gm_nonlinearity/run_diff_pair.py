#!/usr/bin/env python3
from pathlib import Path
import datetime,hashlib,json,re,shutil,subprocess,sys,time
import numpy as np
root=Path('$PROJECT_ROOT/SKY130_SDM_100dB_20kHz');sys.path.insert(0,str(root/'project/spectre/scripts'))
from psf_ascii import read_psf
tag='diff_pair_gm_'+datetime.datetime.utcnow().strftime('%Y%m%dT%H%M%SZ');out=root/'project/spectre/experiments'/tag;out.mkdir(parents=True)
raw=Path('/tmp/sim_work/SKY130_SDM_100dB_20kHz')/tag;raw.mkdir(parents=True)
model=root/'project/spectre/models/sky130_sdm_tt.scs';s=model.read_text();block=s.split('subckt inv ')[1].split('ends inv')[0];line=next(l for l in block.splitlines() if l.startswith('MN '))
mp=re.sub(r'^MN \([^)]*\)','mp (dp gp tail 0)',line);mn=re.sub(r'^MN \([^)]*\)','mn (dn gn tail 0)',line)
itail=2*7.449981453559015e-6
common='simulator lang=spectre\ninclude "models.scs"\nopts options reltol=1e-8 vabstol=1e-11 iabstol=1e-16 temp=27 tnom=27 gmin=1e-12\n'+mp+'\n'+mn+'\n'+('itail (tail 0) isource dc=%.17g\n'%itail)+'vdp (dp 0) vsource dc=0.9\nvdn (dn 0) vsource dc=0.9\n'
save='save gp gn tail dp dn vdp:p vdn:p mp:gm mn:gm mp:vdsat mn:vdsat\nsaveOptions options save=selected\n'
records=[]
def run(name,deck,pattern):
 d=raw/name;d.mkdir();dest=out/name;dest.mkdir();shutil.copyfile(str(model),str(d/'models.scs'));(d/'input.scs').write_text(deck);start=time.monotonic()
 with (d/'console.log').open('w') as f:p=subprocess.run(['/eda/cadence/SPECTRE211/tools/bin/spectre','-64','input.scs','-format','psfascii','-raw','psf','+log','spectre.log'],cwd=str(d),stdout=f,stderr=subprocess.STDOUT,timeout=120)
 log=(d/'spectre.log').read_text(errors='replace');rec={'name':name,'elapsed_s':time.monotonic()-start,'returncode':p.returncode,'diagnostics':[l.strip() for l in log.splitlines() if 'WARNING (' in l or 'ERROR (' in l]};records.append(rec);print(json.dumps(rec),flush=True)
 (dest/'input.scs').write_text(deck.replace('include "models.scs"','include "../models.scs"'));shutil.copyfile(str(d/'spectre.log'),str(dest/'spectre.log'))
 if p.returncode:raise RuntimeError(log[-3500:])
 psf=next((d/'psf').glob(pattern));shutil.copyfile(str(psf),str(dest/psf.name));return read_psf(psf)
dc=run('dc',common+'parameters vid=0\nvgp (gp 0) vsource dc=(0.7+vid/2)\nvgn (gn 0) vsource dc=(0.7-vid/2)\ndcSweep dc param=vid start=-0.2 stop=0.2 step=0.0001\n'+save,'dcSweep.dc')
v=dc['vid'];ip=-dc['vdp:p'];inn=-dc['vdn:p'];diff=ip-inn
np.savetxt(str(out/'dc.csv'),np.c_[v,ip,inn,diff,np.gradient(diff,v,edge_order=2),dc['tail'],dc['mp:gm'],dc['mn:gm'],dc['mp:vdsat'],dc['mn:vdsat']],delimiter=',',header='vid_V,ip_A,in_A,idiff_A,Gm_S,tail_V,gm_p_S,gm_n_S,vdsat_p_V,vdsat_n_V',comments='')
for amp in [.01,.02,.05,.1]:
 deck=common+'vgp (gp 0) vsource type=sine dc=0.7 ampl=%.12g freq=1000\nvgn (gn 0) vsource type=sine dc=0.7 ampl=%.12g freq=1000 sinephase=180\n'%(amp/2,amp/2)
 td=run('tran_%dmV'%round(amp*1000),deck+'tran tran stop=0.005 errpreset=moderate method=gear2only maxstep=1u strobeperiod=1u strobeoutput=strobeonly\n'+save,'tran*.tran')
 np.savetxt(str(out/('tran_%dmV.csv'%round(amp*1000))),np.c_[td['time'],td['gp']-td['gn'],-td['vdp:p'],-td['vdn:p'],td['vdn:p']-td['vdp:p'],td['tail']],delimiter=',',header='time_s,vid_V,ip_A,in_A,idiff_A,tail_V',comments='')
summary={'topology':'Matched NMOS differential pair, ideal constant tail current, both drains voltage clamped; no load amplifier or feedback','W_um_each':2,'L_um':.15,'nf_each':1,'input_common_mode_V':.7,'drain_voltage_V':.9,'tail_current_A':itail,'bulk_voltage_V':0,'corner':'tt','temperature_C':27,'noise_enabled':False,'mismatch_enabled':False,'differential_amplitude_definition':'Vgp=VCM+(A/2)*sin; Vgn=VCM-(A/2)*sin; differential peak=A','runs':records,'raw':str(raw),'output':str(out),'model_sha256':hashlib.sha256(model.read_bytes()).hexdigest()}
(out/'summary.json').write_text(json.dumps(summary,indent=2));shutil.copyfile(str(model),str(out/'models.scs'));(root/'project/spectre/results/latest_diff_pair_gm.txt').write_text(str(out)+'\n');print(json.dumps(summary,indent=2),flush=True)
