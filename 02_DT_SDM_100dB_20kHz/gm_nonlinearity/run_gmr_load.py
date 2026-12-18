#!/usr/bin/env python3
from pathlib import Path
import datetime,hashlib,json,re,shutil,subprocess,sys,time
import numpy as np
root=Path('$PROJECT_ROOT/SKY130_SDM_100dB_20kHz');sys.path.insert(0,str(root/'project/spectre/scripts'))
from psf_ascii import read_psf
tag='gmr_resistive_load_'+datetime.datetime.utcnow().strftime('%Y%m%dT%H%M%SZ');out=root/'project/spectre/experiments'/tag;out.mkdir(parents=True)
raw=Path('/tmp/sim_work/SKY130_SDM_100dB_20kHz')/tag;raw.mkdir(parents=True)
model=root/'project/spectre/models/sky130_sdm_tt.scs';s=model.read_text();line=next(l for l in s.split('subckt inv ')[1].split('ends inv')[0].splitlines() if l.startswith('MN '))
i0=7.449981453559015e-6;res=(1.8-.9)/i0
common='simulator lang=spectre\ninclude "models.scs"\nopts options reltol=1e-8 vabstol=1e-11 iabstol=1e-16 temp=27 tnom=27 gmin=1e-12\nvsupply (vdd 0) vsource dc=1.8\n'
single=common+re.sub(r'^MN \([^)]*\)','mtest (d g 0 0)',line)+'\nrl (vdd d) resistor r=%.17g\n'%res
diff=common+re.sub(r'^MN \([^)]*\)','mp (dp gp tail 0)',line)+'\n'+re.sub(r'^MN \([^)]*\)','mn (dn gn tail 0)',line)+'\n'
diff+='rp (vdd dp) resistor r=%.17g\nrn (vdd dn) resistor r=%.17g\nitail (tail 0) isource dc=%.17g\n'%(res,res,2*i0)
ss='save g d mtest:gm mtest:gds mtest:vdsat mtest:vds\nsaveOptions options save=selected\n'
ds='save gp gn dp dn tail mp:gm mn:gm mp:gds mn:gds mp:vdsat mn:vdsat mp:vds mn:vds\nsaveOptions options save=selected\n'
records=[]
def run(name,deck,pattern):
 d=raw/name;d.mkdir();dest=out/name;dest.mkdir();shutil.copyfile(str(model),str(d/'models.scs'));(d/'input.scs').write_text(deck);start=time.monotonic()
 with (d/'console.log').open('w') as f:p=subprocess.run(['/eda/cadence/SPECTRE211/tools/bin/spectre','-64','input.scs','-format','psfascii','-raw','psf','+log','spectre.log'],cwd=str(d),stdout=f,stderr=subprocess.STDOUT,timeout=120)
 log=(d/'spectre.log').read_text(errors='replace');rec={'name':name,'elapsed_s':time.monotonic()-start,'returncode':p.returncode,'diagnostics':[l.strip() for l in log.splitlines() if 'WARNING (' in l or 'ERROR (' in l]};records.append(rec);print(json.dumps(rec),flush=True)
 (dest/'input.scs').write_text(deck.replace('include "models.scs"','include "../models.scs"'));shutil.copyfile(str(d/'spectre.log'),str(dest/'spectre.log'))
 if p.returncode:raise RuntimeError(log[-3500:])
 psf=next((d/'psf').glob(pattern));shutil.copyfile(str(psf),str(dest/psf.name));return read_psf(psf)
d=run('single_dc',single+'parameters vg=0.7\nvgsrc (g 0) vsource dc=vg\ndcSweep dc param=vg start=0.6 stop=0.8 step=0.0001\n'+ss,'dcSweep.dc')
np.savetxt(str(out/'single_dc.csv'),np.c_[d['vg'],d['d'],(1.8-d['d'])/res,d['mtest:gm'],d['mtest:gds'],d['mtest:vdsat'],d['mtest:vds']],delimiter=',',header='vgs_V,vout_V,id_A,gm_S,gds_S,vdsat_V,vds_intrinsic_V',comments='')
d=run('diff_dc',diff+'parameters vid=0\nvgp (gp 0) vsource dc=(0.7+vid/2)\nvgn (gn 0) vsource dc=(0.7-vid/2)\ndcSweep dc param=vid start=-0.2 stop=0.2 step=0.0001\n'+ds,'dcSweep.dc')
np.savetxt(str(out/'diff_dc.csv'),np.c_[d['vid'],d['dp'],d['dn'],d['dp']-d['dn'],d['tail'],d['mp:gm'],d['mp:gds'],d['mp:vdsat'],d['mn:vdsat'],d['mp:vds'],d['mn:vds']],delimiter=',',header='vid_V,vop_V,von_V,vod_V,tail_V,gm_p_S,gds_p_S,vdsat_p_V,vdsat_n_V,vds_p_intrinsic_V,vds_n_intrinsic_V',comments='')
for kind,amps in [('single',[.01,.05]),('diff',[.01,.02,.05,.1])]:
 for amp in amps:
  if kind=='single':deck=single+'vgsrc (g 0) vsource type=sine dc=0.7 ampl=%.12g freq=1000\n'%amp;save=ss
  else:deck=diff+'vgp (gp 0) vsource type=sine dc=0.7 ampl=%.12g freq=1000\nvgn (gn 0) vsource type=sine dc=0.7 ampl=%.12g freq=1000 sinephase=180\n'%(amp/2,amp/2);save=ds
  d=run('%s_tran_%dmV'%(kind,round(amp*1000)),deck+'tran tran stop=0.005 errpreset=moderate method=gear2only maxstep=1u strobeperiod=1u strobeoutput=strobeonly\n'+save,'tran*.tran')
  if kind=='single':arr=np.c_[d['time'],d['g'],d['d']];head='time_s,vin_V,vout_V'
  else:arr=np.c_[d['time'],d['gp']-d['gn'],d['dp']-d['dn'],d['dp'],d['dn'],d['tail']];head='time_s,vid_V,vod_V,vop_V,von_V,tail_V'
  np.savetxt(str(out/('%s_tran_%dmV.csv'%(kind,round(amp*1000)))),arr,delimiter=',',header=head,comments='')
summary={'experiment':'Ideal constant resistor loading vs previously measured fixed-drain single MOS and matched differential pair','W_um_each':2,'L_um':.15,'nf_each':1,'VDD_V':1.8,'R_ohm_each':res,'target_quiescent_drain_V':.9,'input_bias_V':.7,'target_branch_current_A':i0,'ideal_tail_A':2*i0,'corner':'tt','temperature_C':27,'noise_enabled':False,'mismatch_enabled':False,'resistor_is_linear':True,'output':str(out),'raw':str(raw),'runs':records,'model_sha256':hashlib.sha256(model.read_bytes()).hexdigest()}
(out/'summary.json').write_text(json.dumps(summary,indent=2));shutil.copyfile(str(model),str(out/'models.scs'));(root/'project/spectre/results/latest_gmr_load.txt').write_text(str(out)+'\n');print(json.dumps(summary,indent=2),flush=True)
