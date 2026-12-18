"""Fit a two-pole Norton OTA to existing P12 small-signal data (local ngspice)."""
import json
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import least_squares

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'opt'))
import ota_ng
p=json.loads((ROOT.parent/'opt/P_t1p2_halfcm.json').read_text())
data=[]
for cl in [1e-12,17e-12]:
    deck=ota_ng._head(p)+('VIP ip 0 dc 0.9 ac 0.5\nVIN im 0 dc 0.9 ac 0.5 180\n'
         'XO 0 iref vdd im ip vcm on op chp chpb ota1c\nCLP op 0 %.12g\nCLN on 0 %.12g\n'
         '.control\nset wr_singlescale\nset wr_vecnames\nac dec 40 100 3e8\n'
         'let hr=real(v(op)-v(on))\nlet hi=imag(v(op)-v(on))\n'
         'let yr=real(i(VIP))\nlet yi=imag(i(VIP))\nwrdata ac.dat hr hi yr yi\n.endc\n.end\n')%(cl,cl)
    log,files=ota_ng._run(deck)
    a=ota_ng._table(files['ac.dat'])
    data.append((cl,a))
    np.savetxt(ROOT/('ota_ac_%gpF.csv'%(cl*1e12)),a,delimiter=',',header='Hz,gain_real,gain_imag,iin_real,iin_imag',comments='')

def model(par,cl,f):
    gm,ro,co,f2=np.exp(par)
    s=2j*np.pi*f
    return gm*ro/((1+s*ro*(cl+co))*(1+s/(2*np.pi*f2)))

def residual(par):
    parts=[]
    for cl,a in data:
        k=(a[:,0]>=1e3)&(a[:,0]<=8e7)
        f=a[k,0]; h=a[k,1]+1j*a[k,2]
        err=model(par,cl,f)/h-1
        parts.extend([err.real,err.imag])
    return np.concatenate(parts)

fit=least_squares(residual,np.log([3e-3,1.5e6,1e-12,150e6]),bounds=(np.log([1e-4,1e4,1e-14,1e7]),np.log([1e-2,1e8,20e-12,2e9])))
gm,ro,co,f2=np.exp(fit.x)
a=data[-1][1]; i=np.argmin(abs(a[:,0]-1e7))
cin=-2*a[i,4]/(2*np.pi*a[i,0])
out=dict(gm_S=gm,ro_ohm=ro,cout_F=co,fp2_Hz=f2,cin_per_input_F=cin,
         A0_dB=20*np.log10(gm*ro),fit_rms_relative=float(np.sqrt(np.mean(fit.fun**2))),
         note='Two-pole small-signal fit, static chopper; omits nonlinear capacitances, CMFB dynamics and slew. No ADC performance claim.')
(ROOT/'linear_ota.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out,indent=2))
