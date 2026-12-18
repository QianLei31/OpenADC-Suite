import argparse,json,time
from pathlib import Path
import numpy as np
p=argparse.ArgumentParser();p.add_argument('design',type=Path);args=p.parse_args()
f=next((args.design/'results').glob('fast_extended*/checkpoint.dat'))
for attempt in range(6):
    try:
        d=np.loadtxt(f,skiprows=1)
        cycles=(d[-1,0]-1e-6)*5.12e6
        if abs(cycles/32-round(cycles/32))>1e-6:raise ValueError('Checkpoint writer is still active.')
        break
    except (ValueError,OSError):
        time.sleep(.5)
else:
    print(json.dumps({'status':'checkpoint is being written; retry later'}));raise SystemExit(0)
t=d[:,0];x=d[:,[1,3,5]]-d[:,[2,4,6]]
e=np.flatnonzero((d[:-1,10]<.9)&(d[1:,10]>=.9))+1
pre=t[e]-.5e-9;post=t[e]+20e-9;valid=(pre>3e-6)&(post<t[-1]);pre=pre[valid];post=post[valid]
dv=np.array([np.interp(pre,t,d[:,j]) for j in range(18,25)]).T
qv=np.array([np.interp(post,t,d[:,j]) for j in range(11,18)]).T
bad=(np.sum(dv>.9,axis=1)!=np.sum(qv>.9,axis=1))|np.any((dv>=.18)&(dv<=1.62),axis=1)
fall=np.flatnonzero((d[:-1,26]>=.9)&(d[1:,26]<.9))+1
at=np.array([t[fall][t[fall]<t[i]][-1]-.5e-9 for i in e])
st=np.array([np.interp(at,t,x[:,j]) for j in range(3)]).T
q=np.sum(np.array([np.interp(t[e]+20e-9,t,d[:,j]) for j in range(11,18)]).T>.9,axis=1)
u=.4*np.sin(2*np.pi*20000*at);dac=(2*q-7)*.8/7
mask=(at[:-1]>3e-6)&(at[1:]<t[-1]);inputs=[u-dac,st[:,0],st[:,1]];coeff=[]
for j in range(3):
    F=np.c_[st[:-1,j],inputs[j][:-1],np.ones(len(at)-1)][mask]
    coeff.append(float(np.linalg.lstsq(F,st[1:,j][mask],rcond=None)[0][1]))
print(json.dumps({'completed_clocks':round((t[-1]-1e-6)*5.12e6),'peak_V':np.max(abs(x[t>3e-6]),axis=0).tolist(),
 'DAC_setup_checks':len(bad),'DAC_setup_violations':int(sum(bad)),'increment_coefficients':coeff,
 'phase_overlap':bool(np.any((d[:,10]>.9)&(d[:,26]>.9)))},indent=2))
