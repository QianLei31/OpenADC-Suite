"""Explore actual OTA unity-gain bandwidth around 10 MHz, not closed BW.

Cs=20 pF unchanged. Ci=40 pF makes a1=.5; this requires the accompanying
MATLAB similarity transform and lowers the physical first-state swing.
The 1%-settling time is recorded only, not used as an acceptance criterion.
"""
import re,json
import run_ota as r
from verify_ota import switched
root=r.ROOT/'optimization';source=(root/'baseline_50uA.spi').read_text()
r.CI=40e-12;r.CP=.1*r.CI
r.CEFF=r.CL+r.CI*(r.CS+r.CP)/(r.CI+r.CS+r.CP);r.BETA=r.CI/(r.CI+r.CS+r.CP)
step=.384*(.5/1.18519855279)
rows=[]
for current in [6,8,10,12]:
    text=re.sub(r'^R1 x1 srep .*$',f'R1 x1 srep {20*50/current:.9g}k',source,flags=re.M)
    text=re.sub(r'^RB2 vdd x2 .*$',f'RB2 vdd x2 {24*50/current:.9g}k',text,flags=re.M)
    path=root/f'ugb10_i{current}uA.spi';path.write_text(f'* REFERENCE_CURRENT_UA={current}; Cs=20p, Ci=40p, a1=0.5.\n'+text)
    row={'iref_uA':current,'dut':str(path),'Cs_pF':20,'Ci_pF':40,'first_coefficient':.5}
    out=f'optimization/ugb10_i{current}uA'
    try:
        row['ac']=r.ac_noise(dut=path,out=out,iref=current*1e-6)
        row['feedback']=r.feedback(dut=path,out=out,iref=current*1e-6,step=step)
        row['switched']=switched(dut=path,out=out,iref=current*1e-6,step=step,smooth=True)
        row['status']='completed'
        print(json.dumps({'iref_uA':current,'power_mW':row['ac']['power_mW'],
            'gain_dB':row['ac']['gain_dB'],'OTA_UGB_MHz':row['ac']['UGB_MHz'],
            'closed_3dB_MHz':row['feedback']['closed_3dB_MHz'],
            'error85_percent':row['feedback']['total_error_at85ns_percent'],
            'sc_error_percent':row['switched']['swing_error_percent'],
            'sc_cm_mV':row['switched']['sampled_cm_max_error_mV']}),flush=True)
    except Exception as e:row['status']='incomplete';row['error']=str(e);print(json.dumps(row),flush=True)
    rows.append(row);(root/'ugb10_sweep.json').write_text(json.dumps(rows,indent=2))
