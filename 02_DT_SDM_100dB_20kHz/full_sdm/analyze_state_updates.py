"""Descriptive single-state regression; not a noise/SNDR or stability model."""
import argparse,json
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('folder');p.add_argument('--output-name',default='state_update_fit.json');a=p.parse_args();folder=Path(a.folder)
if not folder.is_absolute():folder=R/folder
d=np.loadtxt(folder/'full.dat',skiprows=1);t=d[:,0];x=d[:,1:4]
edge=np.flatnonzero((d[:-1,20]<.9)&(d[1:,20]>=.9))+1
falls=np.flatnonzero((d[:-1,17]>=.9)&(d[1:,17]<.9))+1
at=np.array([t[falls][t[falls]<t[i]][-1]-.5e-9 for i in edge])
state=np.array([np.interp(at,t,x[:,j]) for j in range(3)]).T
q=np.sum(np.array([np.interp(t[edge]+20e-9,t,d[:,j]) for j in range(7,14)]).T>.9,axis=1)
m=json.loads((folder/'metrics.json').read_text());fin=m['input_frequency_Hz'];amp=m['input_peak_V']
u=amp*np.sin(2*np.pi*fin*at);dac=(2*q-7)*.8/7
inputs=[u-dac,state[:,0],state[:,1]];ideal=[.5,1.9181098144002393,.5019697068237571]
mask=(at[:-1]>1e-6+64/5.12e6)&(at[1:]<t[-1])
out=[]
for k in range(3):
    features=np.c_[state[:-1,k],inputs[k][:-1],np.ones(len(at)-1)][mask]
    y=state[1:,k][mask];coef=np.linalg.lstsq(features,y,rcond=None)[0]
    out.append({'stage':k+1,'samples':len(y),'ideal_increment_coefficient':ideal[k],
      'fitted_increment_coefficient':float(coef[1]),'relative_error_percent':float(100*(coef[1]/ideal[k]-1)),
      'fitted_retention':float(coef[0]),'fitted_intercept_V':float(coef[2]),
      'regression_residual_rms_V':float(np.sqrt(np.mean((y-features@coef)**2)))})
res={'scope':'Descriptive regression of x_next = retention*x + coefficient*input + intercept; ignores virtual-node memory, feedthrough and finite acquisition delay. Residual is NOT input noise or SNDR; fitted retention is NOT a stability pole.',
 'sample_convention':'0.5ns before actual phi1 falling edge, using the same acquisition aperture before and after the clock change',
 'results':out}
(folder/a.output_name).write_text(json.dumps(res,indent=2));print(json.dumps(res,indent=2))
