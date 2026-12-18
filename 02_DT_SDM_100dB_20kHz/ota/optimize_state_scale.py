"""Try halving first state by doubling Ci. Cs and clocks unchanged.

Requires a corresponding similarity transform of CIFF before circuit use.
This is an exploratory alternative, not an automatic design replacement.
"""
import re,json
import run_ota as r
from verify_ota import switched
base=r.ROOT/'optimization';source=(base/'baseline_50uA.spi').read_text()
r.CI*=2;r.CP=.1*r.CI
r.CEFF=r.CL+r.CI*(r.CS+r.CP)/(r.CI+r.CS+r.CP)
r.BETA=r.CI/(r.CI+r.CS+r.CP)
rows=[]
for current in [15,20,25]:
    path=base/f'rebias_{current}uA.spi'
    if not path.exists():
        text=re.sub(r'^R1 x1 srep .*$',f'R1 x1 srep {20*50/current:.9g}k',source,flags=re.M)
        text=re.sub(r'^RB2 vdd x2 .*$',f'RB2 vdd x2 {24*50/current:.9g}k',text,flags=re.M)
        path.write_text(f'* REFERENCE_CURRENT_UA={current}\n'+text)
    out=f'optimization/scale_half_{current}uA';row={'iref_uA':current,'state_scale':.5}
    try:
        row['ac']=r.ac_noise(dut=path,out=out,iref=current*1e-6)
        row['feedback']=r.feedback(dut=path,out=out,iref=current*1e-6,step=.192)
        row['switched']=switched(dut=path,out=out,iref=current*1e-6,step=.192)
        row['status']='completed'
        print(json.dumps({'iref_uA':current,'power_mW':row['ac']['power_mW'],
            'gain_dB':row['ac']['gain_dB'],'closed_3dB_MHz':row['feedback']['closed_3dB_MHz'],
            'error85_percent':row['feedback']['total_error_at85ns_percent'],
            'sc_error_percent':row['switched']['swing_error_percent'],
            'sc_cm_mV':row['switched']['sampled_cm_max_error_mV']}),flush=True)
    except Exception as e:row['status']='failed';row['error']=str(e);print(json.dumps(row),flush=True)
    rows.append(row);(base/'state_scale_sweep.json').write_text(json.dumps(rows,indent=2))
