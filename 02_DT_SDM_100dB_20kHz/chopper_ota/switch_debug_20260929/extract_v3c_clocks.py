"""Read existing full-v3c clock waveforms; no new circuit simulation."""
import json
from pathlib import Path
import numpy as np
from debug_int1 import HERE,TS,read_psf

source=Path('/tmp/sim_work/chop_review/int1node_full_v3c/psf/tran.tran.tran')
d=read_psf(source);t=d['time']
def cross(y,level,rising):
    k=np.flatnonzero((y[:-1]<level)&(y[1:]>=level)) if rising else np.flatnonzero((y[:-1]>level)&(y[1:]<=level))
    return t[k]+(level-y[k])/(y[k+1]-y[k])*(t[k+1]-t[k])
out={'source':str(source),'TS_s':TS,'note':'Mean 50% edges and 10-90% slew from an existing transistor v3c run; 10-90% widths divided by 0.8 for linear PWL ramps.'}
for node in ['p1','p1l','p2']:
    y=d['xdut.'+node];r={}
    for rising,name in [(True,'rise'),(False,'fall')]:
        mid=cross(y,.9,rising);mid=mid[(mid>2e-6)&(mid<t[-1]-TS)]
        lo=cross(y,.18 if rising else 1.62,rising)
        hi=cross(y,1.62 if rising else .18,rising)
        widths=[]
        for z in mid:
            left=lo[(lo<z)&(lo>z-5e-9)];right=hi[(hi>z)&(hi<z+5e-9)]
            if len(left) and len(right):widths.append((right[0]-left[-1])/.8)
        r[name+'_s']=float(np.mean(mid%TS));r[name+'_ramp_s']=float(np.mean(widths))
    out[node]=r
(HERE/'phase_v3c.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out,indent=2))
