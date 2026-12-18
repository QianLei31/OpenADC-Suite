"""Quasistatic OTA transfer around operating point, separate from SDM transient."""
import json,numpy as np
import run_sdm as r
r.DUT=r.ROOT/'sdm3_fast.spi';out=[]
for stage,iref in enumerate(r.CFG['IREF_uA'],1):
    deck=r.head()+f'''
IREF vdd ref {iref}u
VDIFF vd 0 0
EP ip vcm vd 0 .5
EN im vcm vd 0 -.5
XA 0 ref vdd im ip vcm on op ota{stage}
.control
set num_threads=1
set wr_singlescale
set wr_vecnames
set numdgt=12
dc VDIFF -5m 5m 10u
let vo=v(op)-v(on)
let cm=(v(op)+v(on))/2
wrdata swing.dat vo cm
quit
.endc
.end
'''
    f,_,_=r.run(f'ota{stage}_dc_swing',deck)
    d=np.loadtxt(f/'swing.dat',skiprows=1);g=np.gradient(d[:,1],d[:,0]);g0=np.interp(0,d[:,0],g)
    entries=[]
    for target in [0,.2,.35,.53,.6]:
        i=np.argmin(abs(d[:,1]-target));entries.append({'requested_Vout_diff':target,
          'actual_Vout_diff':float(d[i,1]),'CM_V':float(d[i,2]),'local_gain_dB':float(20*np.log10(abs(g[i]))),
          'gain_relative_to_center':float(g[i]/g0)})
    out.append({'stage':stage,'result_folder':str(f),'points':entries})
(r.ROOT/'results/ota_dc_swing.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
