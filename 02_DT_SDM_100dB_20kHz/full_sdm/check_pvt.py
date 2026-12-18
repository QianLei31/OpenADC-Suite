"""OTA open-loop operating-point/AC corners, not full converter PVT signoff."""
import numpy as np
import json
import run_sdm as r
r.DUT=r.ROOT/'sdm3_fast.spi';results=[]
for corner,vdd,temp in [('tt',1.8,27),('ss',1.62,125),('ff',1.98,-40),('sf',1.8,27),('fs',1.8,27)]:
    deck=r.head(corner,vdd,temp)+f'''
IREF vdd iref {r.CFG['IREF_uA'][0]}u
VID vd 0 DC 0 AC 1
EP vinp vcm vd 0 .5
EN vinn vcm vd 0 -.5
XOTA 0 iref vdd vinn vinp vcm on op ota1
CLP op 0 17p
CLN on 0 17p
.control
set num_threads=1
set wr_singlescale
set wr_vecnames
set numdgt=12
op
wrdata op.dat v(op) v(on) i(VDD)
ac dec 60 1 1G
let ar=real(v(op)-v(on))
let ai=imag(v(op)-v(on))
wrdata ac.dat ar ai
quit
.endc
.end
'''
    folder,_,secs=r.run(f'ota1_corner_{corner}',deck)
    a=np.loadtxt(folder/'ac.dat',skiprows=1);f=a[:,0];g=a[:,1]+1j*a[:,2];db=20*np.log10(abs(g));ph=np.unwrap(np.angle(g))*180/np.pi
    k=np.flatnonzero((db[:-1]>0)&(db[1:]<=0))[0];v=db[k]/(db[k]-db[k+1])
    op=np.loadtxt(folder/'op.dat',skiprows=1).reshape(-1)
    results.append({'corner':corner,'VDD_V':vdd,'temperature_C':temp,'A0_dB':float(db[0]),
      'UGB_MHz':float(10**((1-v)*np.log10(f[k])+v*np.log10(f[k+1]))/1e6),
      'unity_feedback_PM_deg':float(180+ph[k]*(1-v)+ph[k+1]*v),'CM_V':float((op[1]+op[2])/2),
      'power_mW':float(-vdd*op[3]*1000),'result_folder':str(folder)})
(r.ROOT/'results/ota1_pvt.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
