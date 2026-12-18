#!/usr/bin/env python3
from pathlib import Path
import datetime,hashlib,json,re,shutil,subprocess,sys,time
import numpy as np
root=Path('$PROJECT_ROOT/SKY130_SDM_100dB_20kHz')
sys.path.insert(0,str(root/'project/spectre/scripts'))
from psf_ascii import read_psf
tag='single_mos_gm_'+datetime.datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
out=root/'project/spectre/experiments'/tag;out.mkdir(parents=True)
raw=Path('/tmp/sim_work/SKY130_SDM_100dB_20kHz')/tag;raw.mkdir(parents=True)
model=root/'project/spectre/models/sky130_sdm_tt.scs'
text=model.read_text();block=text.split('subckt inv ')[1].split('ends inv')[0]
line=next(s for s in block.splitlines() if s.startswith('MN '));mos=re.sub(r'^MN \([^)]*\)','mtest (d g 0 0)',line)
common='simulator lang=spectre\ninclude "models.scs"\nopts options reltol=1e-8 vabstol=1e-11 iabstol=1e-16 temp=27 tnom=27 gmin=1e-12\n'+mos+'\nvd (d 0) vsource dc=0.9\n'
save='save g d vd:p mtest:gm mtest:ids mtest:vdsat mtest:vth\nsaveOptions options save=selected\n'
records=[]
def run(name,deck,pattern):
 d=raw/name;d.mkdir();dest=out/name;dest.mkdir();shutil.copyfile(str(model),str(d/'models.scs'));(d/'input.scs').write_text(deck)
 start=time.monotonic()
 with (d/'console.log').open('w') as f:p=subprocess.run(['/eda/cadence/SPECTRE211/tools/bin/spectre','-64','input.scs','-format','psfascii','-raw','psf','+log','spectre.log'],cwd=str(d),stdout=f,stderr=subprocess.STDOUT,timeout=120)
 log=(d/'spectre.log').read_text(errors='replace');r={'name':name,'elapsed_s':time.monotonic()-start,'returncode':p.returncode,'diagnostics':[l.strip() for l in log.splitlines() if 'WARNING (' in l or 'ERROR (' in l]};records.append(r)
 for f in ['input.scs','spectre.log']:shutil.copyfile(str(d/f),str(dest/f))
 print(json.dumps(r),flush=True)
 if p.returncode:raise RuntimeError(log[-3000:])
 psf=next((d/'psf').glob(pattern));shutil.copyfile(str(psf),str(dest/psf.name));return read_psf(psf)
dc=run('dc',common+'parameters vg=0.7\nvgsrc (g 0) vsource dc=vg\ndcSweep dc param=vg start=0 stop=1.2 step=0.0005\n'+save,'dcSweep.dc')
vg=dc['vg'];idc=-dc['vd:p'];gterm=np.gradient(idc,vg,edge_order=2)
np.savetxt(str(out/'dc.csv'),np.c_[vg,idc,dc['mtest:gm'],gterm,dc['mtest:vdsat'],dc['mtest:vth']],delimiter=',',header='vgs_V,id_A,intrinsic_gm_S,terminal_gm_S,vdsat_V,vth_V',comments='')
for amp in [.01,.05]:
 d=run('tran_%dmV'%round(amp*1000),common+'vgsrc (g 0) vsource type=sine dc=0.7 ampl=%.12g freq=1000\n'%amp+'tran tran stop=0.005 errpreset=moderate method=gear2only maxstep=1u strobeperiod=1u strobeoutput=strobeonly\n'+save,'tran*.tran')
 np.savetxt(str(out/('tran_%dmV.csv'%round(amp*1000))),np.c_[d['time'],d['g'],-d['vd:p']],delimiter=',',header='time_s,vgs_V,id_A',comments='')
summary={'experiment':'One isolated SKY130 nfet_01v8, fixed drain/source/body voltages','W_um':2,'L_um':.15,'nf':1,'VDS_V':.9,'VBS_V':0,'bias_VGS_V':.7,'DC_range_V':[0,1.2],'DC_step_V':.0005,'corner':'tt','temperature_C':27,'noise_enabled':False,'raw':str(raw),'output':str(out),'model_sha256':hashlib.sha256(model.read_bytes()).hexdigest(),'runs':records}
(out/'summary.json').write_text(json.dumps(summary,indent=2));shutil.copyfile(str(model),str(out/'models.scs'))
(root/'project/spectre/results/latest_single_mos_gm.txt').write_text(str(out)+'\n')
print(json.dumps(summary,indent=2),flush=True)
