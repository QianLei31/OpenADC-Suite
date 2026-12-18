"""Retune cascode IR offsets while reducing global reference current."""
import re,json
import run_ota as r
from verify_ota import switched
base=r.ROOT/'optimization';source=(base/'baseline_50uA.spi').read_text();rows=[]
for current in [10,15,20,25,30]:
    text=re.sub(r'^R1 x1 srep .*$',f'R1 x1 srep {20*50/current:.9g}k',source,flags=re.M)
    text=re.sub(r'^RB2 vdd x2 .*$',f'RB2 vdd x2 {24*50/current:.9g}k',text,flags=re.M)
    path=base/f'rebias_{current}uA.spi'
    path.write_text(f'* REFERENCE_CURRENT_UA={current}; cascode IR offsets preserved.\n'+text)
    out=f'optimization/rebias_{current}uA'
    row={'iref_uA':current,'dut':str(path)}
    try:
        row['ac']=r.ac_noise(dut=path,out=out,iref=current*1e-6)
        row['feedback']=r.feedback(dut=path,out=out,iref=current*1e-6)
        row['switched']=switched(dut=path,out=out,iref=current*1e-6)
        row['status']='completed'
        print(json.dumps({'iref_uA':current,'power_mW':row['ac']['power_mW'],
            'gain_dB':row['ac']['gain_dB'],'UGB_MHz':row['ac']['UGB_MHz'],
            'closed_3dB_MHz':row['feedback']['closed_3dB_MHz'],
            'error85_percent':row['feedback']['total_error_at85ns_percent'],
            'sc_error_percent':row['switched']['swing_error_percent'],
            'sc_cm_mV':row['switched']['sampled_cm_max_error_mV'],
            'noise_uV':row['ac']['CT_input_noise_10Hz_20kHz_uV']}),flush=True)
    except Exception as e:row['status']='failed';row['error']=str(e);print(json.dumps(row),flush=True)
    rows.append(row);(base/'rebias_sweep.json').write_text(json.dumps(rows,indent=2))
