"""Open-loop deterministic TT OTA checks; loads approximate integration phase."""
import json
import numpy as np
import run_sdm as r
r.DUT=r.ROOT/'sdm3_fast.spi';results=[]
for stage,current,cl in [(1,r.CFG['IREF_uA'][0],17),(2,3,2),(3,1.5,1)]:
    deck=r.head()+f'''
IREF vdd iref {current}u
VID vd 0 DC 0 AC 1
EP vinp vcm vd 0 .5
EN vinn vcm vd 0 -.5
XOTA 0 iref vdd vinn vinp vcm on op ota{stage}
CLP op 0 {cl}p
CLN on 0 {cl}p
.control
set num_threads=1
set wr_singlescale
set wr_vecnames
set numdgt=12
op
wrdata op.dat v(op) v(on) i(VDD)
ac dec 80 1 1G
let ar=real(v(op)-v(on))
let ai=imag(v(op)-v(on))
wrdata ac.dat ar ai
noise v(op,on) VID dec 60 1 20k
setplot noise1
wrdata noise.dat inoise_spectrum onoise_spectrum
quit
.endc
.end
'''
    folder,_,secs=r.run(f'ota{stage}_tt',deck)
    ac=np.loadtxt(folder/'ac.dat',skiprows=1);f=ac[:,0];g=ac[:,1]+1j*ac[:,2]
    gain=20*np.log10(abs(g));phase=np.unwrap(np.angle(g))*180/np.pi
    cross=np.flatnonzero((gain[:-1]>0)&(gain[1:]<=0))
    if len(cross):
        k=cross[0];ratio=gain[k]/(gain[k]-gain[k+1]);ugb=10**(np.log10(f[k])*(1-ratio)+np.log10(f[k+1])*ratio)
        pm=180+phase[k]*(1-ratio)+phase[k+1]*ratio
    else:ugb=pm=None
    op=np.loadtxt(folder/'op.dat',skiprows=1).reshape(-1)
    n=np.loadtxt(folder/'noise.dat',skiprows=1)
    # One independent AC=1 source drives exactly 1 V differential through
    # noiseless external test fixtures. Input-noise normalization is explicit.
    results.append({'stage':stage,'load_per_output_pF':cl,'Iref_uA':current,'A0_dB':float(gain[0]),
        'UGB_MHz':None if ugb is None else ugb/1e6,'phase_margin_deg':pm,
        'voutp_V':float(op[1]),'voutn_V':float(op[2]),'power_mW':float(-1.8*op[3]*1e3),
        'input_noise_1Hz_20kHz_uVrms':float(np.sqrt(np.trapz(n[:,1]**2,n[:,0]))*1e6),
        'noise_note':'Continuous-time differential input noise only; sampled aliasing is not included.',
        'result_folder':str(folder)})
(r.ROOT/'results/ota_characterization.json').write_text(json.dumps(results,indent=2));print(json.dumps(results,indent=2))
