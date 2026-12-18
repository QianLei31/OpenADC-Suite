import json
import run_ota as r
from verify_ota import switched
rows=[]
for tag,current in [('gmid2_25uA',25),('gmid4_20uA',20),('gmid4_25uA',25)]:
    path=r.ROOT/'optimization'/f'{tag}.spi'
    for corner,supply,temp in [('tt',1.8,27),('ss',1.62,125),('ff',1.98,-40)]:
        row={'candidate':tag,'iref_uA':current,'corner':corner,'supply_V':supply,'temperature_C':temp}
        try:
            kwargs=dict(corner=corner,supply=supply,temp=temp,dut=path,out=f'optimization/{tag}_verify',iref=current*1e-6)
            row['ac']=r.ac_noise(**kwargs);row['feedback']=r.feedback(**kwargs)
            row['switched']=switched(**kwargs,smooth=True);row['status']='completed'
            print(json.dumps({'candidate':tag,'point':[corner,supply,temp],
                'power_mW':row['ac']['power_mW'],'gain_dB':row['ac']['gain_dB'],
                'bandwidth_MHz':row['feedback']['closed_3dB_MHz'],
                'settling1pct_ns':row['feedback']['rise_last_entry_1pct_ns'],
                'error85_pct':row['feedback']['total_error_at85ns_percent'],
                'sc_error_pct':row['switched']['swing_error_percent'],
                'sc_cm_mV':row['switched']['sampled_cm_max_error_mV']}),flush=True)
        except Exception as e:row['status']='failed';row['error']=str(e);print(json.dumps(row),flush=True)
        rows.append(row);(r.ROOT/'optimization/lowpower_verification.json').write_text(json.dumps(rows,indent=2))
