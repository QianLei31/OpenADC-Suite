import json
import numpy as np
import run_sdm as r
from build_sdm import cap

fs=r.CFG['fs_Hz'];ts=1/fs
deck=r.head()+f'''
VIN vin 0 SIN(0.9 0.3 80000)
VCLK clk 0 PULSE(0 1.8 2n 500p 500p {ts/2-500e-12:.12g} {ts:.12g})
VRST rst 0 PWL(0 1.8 500n 1.8 501n 0)
XPH vdd 0 clk rst p1 p1b ps psb pq pqb p2 p2b p1l p1lb phases
XBS vdd 0 p1lb vin held boot_switch
{cap('HOLD','held','vcm',20e-12)}
RH held vcm 100G noisy=0
.save v(vin) v(held) v(xbs.gb) v(p1l) v(p1lb) v(vdd) i(VDD)
.control
set num_threads=1
set wr_singlescale
set wr_vecnames
set numdgt=12
tran 200p 26u 0 1n
let vgs=v(xbs.gb)-v(vin)
let vgd=v(xbs.gb)-v(held)
let power=-v(vdd)*i(VDD)
wrdata bootstrap.dat v(vin) v(held) v(xbs.gb) v(p1l) vgs vgd power
quit
.endc
.end
'''
folder,_,secs=r.run('bootstrap',deck)
d=np.loadtxt(folder/'bootstrap.dat',skiprows=1);t=d[:,0]
active=t>2e-6
on=(d[:,4]>1.62)&active
# Use settled centers of the track intervals for tracking figures.
high=d[:,4]>.9;rise=np.flatnonzero((~high[:-1])&high[1:])+1;fall=np.flatnonzero(high[:-1]&(~high[1:]))+1
centers=[]
for a in rise:
    b=fall[fall>a]
    if len(b) and t[a]>2e-6:centers.append((t[a]+t[b[0]])/2)
vgs=np.interp(centers,t,d[:,5]);err=np.interp(centers,t,d[:,2]-d[:,1])
result={'test_input_Hz':80000,'load_pF':20,'settled_track_vgs_min_V':float(min(vgs)),
    'track_center_max_error_V':float(max(abs(err))),
    'maximum_abs_main_VGS_V':float(max(abs(d[active,5]))),
    'maximum_abs_main_VGD_V':float(max(abs(d[active,6]))),
    'boost_gate_max_V':float(max(d[active,3])),
    'driver_and_clock_power_mW':float(np.trapz(d[active,7],t[active])/(t[active][-1]-t[active][0])*1e3),
    'seconds':secs}
(folder/'metrics.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
