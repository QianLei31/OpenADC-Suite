#!/usr/bin/env python3
from pathlib import Path
import datetime,hashlib,json,re,shutil,subprocess,sys,time
import numpy as np

ROOT=Path('$PROJECT_ROOT/SKY130_SDM_100dB_20kHz')
sys.path.insert(0,str(ROOT/'project/spectre/scripts'))
from psf_ascii import read_psf
TAG='gm_nonlinearity_'+datetime.datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')
OUT=ROOT/'project/spectre/experiments'/TAG
RAW=Path('/tmp/sim_work/SKY130_SDM_100dB_20kHz')/TAG
OUT.mkdir(parents=True);RAW.mkdir(parents=True)
MODEL=ROOT/'project/spectre/models/sky130_sdm_tt.scs'
shutil.copyfile(str(MODEL),str(OUT/'models.scs'))
common='simulator lang=spectre\ninclude "models.scs"\nopts options reltol=1e-7 vabstol=1e-10 iabstol=1e-15 temp=27 tnom=27 gmin=1e-12\n'
ota='''vddsrc (vdd 0) vsource dc=1.8
vcmsrc (vcm 0) vsource dc=0.9
irefsrc (vdd iref) isource dc=35u
voutp (op 0) vsource dc=0.9
voutn (on 0) vsource dc=0.9
xota (0 iref vdd im ip vcm on op) ota1
'''
saved='save op on ip im iref voutp:p voutn:p xota.tail xota.a1 xota.a2 xota.MINP:gm xota.MINN:gm xota.MINP:ids xota.MINN:ids xota.MINP:vgs xota.MINP:vds xota.MINP:vdsat\nsaveOptions options save=selected\n'
runs=[]
def simulate(name,deck,analysis):
    d=RAW/name;d.mkdir();shutil.copyfile(str(MODEL),str(d/'models.scs'));(d/'input.scs').write_text(deck)
    start=time.monotonic()
    with (d/'console.log').open('w') as log:
        p=subprocess.run(['/eda/cadence/SPECTRE211/tools/bin/spectre','-64','input.scs','-format','psfascii','-raw','psf','+log','spectre.log'],cwd=str(d),stdout=log,stderr=subprocess.STDOUT,timeout=180)
    text=(d/'spectre.log').read_text(errors='replace');record={'name':name,'returncode':p.returncode,'elapsed_s':time.monotonic()-start,'raw':str(d),'diagnostics':[l.strip() for l in text.splitlines() if 'ERROR (' in l or 'WARNING (' in l]}
    runs.append(record);dest=OUT/name;dest.mkdir()
    for f in ['input.scs','spectre.log']:shutil.copyfile(str(d/f),str(dest/f))
    print(json.dumps(record),flush=True)
    if p.returncode:raise RuntimeError(text[-5000:])
    f=next((d/'psf').glob(analysis));shutil.copyfile(str(f),str(dest/f.name))
    data=read_psf(f)
    print('Signals:',list(data),flush=True)
    return data

op=simulate('ota_op',common+ota+'vipsrc (ip 0) vsource dc=0.9\nvinsrc (im 0) vsource dc=0.9\ndcOp dc\n'+saved,'dcOp.dc')
tail=float(op['xota.tail'][0]);drain=float(op['xota.a1'][0]);gm0=float(op['xota.MINP:gm'][0])
dc=simulate('ota_dc',common+'parameters vid=0\n'+ota+'vipsrc (ip 0) vsource dc=(0.9+vid/2)\nvinsrc (im 0) vsource dc=(0.9-vid/2)\ndcSweep dc param=vid start=-0.15 stop=0.15 step=0.0001\n'+saved,'dcSweep.dc')
v=dc['vid'];current=dc['voutp:p']-dc['voutn:p'];slope=np.gradient(current,v,edge_order=2);polarity=1 if slope[np.argmin(abs(v))]>0 else -1
np.savetxt(str(OUT/'ota_dc.csv'),np.column_stack([v,polarity*current,polarity*slope,dc['xota.MINP:gm'],dc['xota.MINN:gm'],dc['xota.tail'],dc['xota.a1'],dc['xota.a2']]),delimiter=',',header='vid_V,output_differential_current_A,Gm_A_per_V,input_p_device_gm_S,input_n_device_gm_S,tail_V,drain_p_V,drain_n_V',comments='')
modeltext=MODEL.read_text();block=modeltext.split('subckt ota1 ')[1].split('ends ota1')[0]
line=next(l for l in block.splitlines() if l.startswith('MINP '))
single=re.sub(r'^MINP \([^)]*\)','mtest (d g s 0)',line)
mos=common+'parameters delta=0\n'+single+'\nvg (g 0) vsource dc=(0.9+delta)\nvs (s 0) vsource dc=%.17g\nvd (d 0) vsource dc=%.17g\n'%(tail,drain)
mos+='dcSweep dc param=delta start=-0.15 stop=0.15 step=0.0001\nsave g s d vd:p mtest:gm mtest:ids mtest:vdsat mtest:vgs mtest:vds\nsaveOptions options save=selected\n'
md=simulate('mos_dc',mos,'dcSweep.dc')
np.savetxt(str(OUT/'mos_dc.csv'),np.column_stack([md['delta'],md['g']-md['s'],-md['vd:p'],md['mtest:gm'],np.gradient(-md['vd:p'],md['delta'],edge_order=2),md['mtest:vdsat']]),delimiter=',',header='delta_vgs_V,vgs_V,id_A,model_gm_S,terminal_gm_S,vdsat_V',comments='')
# Low-frequency, voltage-clamped OTA: real transient currents demonstrate harmonics.
tran=common+ota+'vipsrc (ip 0) vsource type=sine dc=0.9 ampl=0.025 freq=1000\nvinsrc (im 0) vsource type=sine dc=0.9 ampl=0.025 freq=1000 sinephase=180\n'
tran+='tran tran stop=0.004 errpreset=moderate method=gear2only maxstep=1u strobeperiod=1u strobeoutput=strobeonly maxiters=30\n'+saved
td=simulate('ota_tran_50mV',tran,'tran*.tran')
np.savetxt(str(OUT/'ota_tran.csv'),np.column_stack([td['time'],td['ip']-td['im'],polarity*(td['voutp:p']-td['voutn:p'])]),delimiter=',',header='time_s,vid_V,output_differential_current_A',comments='')
summary={'tag':TAG,'output':str(OUT),'raw':str(RAW),'model_sha256':hashlib.sha256(MODEL.read_bytes()).hexdigest(),
 'corner':'tt','temperature_C':27,'VDD_V':1.8,'VCM_V':.9,'IREF_A':35e-6,'output_clamp_V':.9,'polarity_multiplier':polarity,
 'input_device':{'W_um':979.2,'L_um':6,'nf':72,'gm_bias_S':gm0,'Vsource_V':tail,'Vdrain_V':drain,'VGS_bias_V':.9-tail,'VDS_bias_V':drain-tail,'VBS_bias_V':-tail},
 'runs':runs,'scope':'Single input MOS at frozen OTA bias, and full OTA short-circuit differential transconductance; no closed-loop settling or output-swing distortion. Transient noise is off.'}
(OUT/'run_summary.json').write_text(json.dumps(summary,indent=2));(ROOT/'project/spectre/results/latest_gm_experiment.txt').write_text(str(OUT)+'\n')
print(json.dumps(summary,indent=2),flush=True)
