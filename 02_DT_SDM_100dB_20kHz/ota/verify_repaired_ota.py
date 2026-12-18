import json
import run_ota as r
from verify_ota import switched
r.CI=40e-12;r.CP=4e-12;r.CEFF=17e-12;r.BETA=.625
rows=[]
for area in [1,2]:
    dut=r.ROOT/'repair'/f'ota_repaired_area{area}.spi'
    for corner,supply,temp in [('tt',1.8,27),('ss',1.62,125),('ff',1.98,-40)]:
        row={'area':area,'corner':corner,'supply_V':supply,'temp_C':temp}
        kwargs=dict(dut=dut,out=f'repair/ota_repaired_area{area}_verify',iref=10e-6,
                    corner=corner,supply=supply,temp=temp)
        try:
            row['ac']=r.ac_noise(**kwargs)
            row['feedback']=r.feedback(**kwargs,step=.161998172836,resistive_bias=True)
            row['sc']=switched(**kwargs,step=.161998172836,resistive_bias=True)
            row['status']='completed'
            print(json.dumps({'area':area,'point':[corner,supply,temp],
                'gain_dB':row['ac']['gain_dB'],'UGB_MHz':row['ac']['UGB_MHz'],
                'power_mW':row['ac']['power_mW'],'sampled_cm_mV':row['sc']['sampled_cm_max_error_mV'],
                'sc_step_error_percent':row['sc']['swing_error_percent']}),flush=True)
        except Exception as e:row['status']='failed';row['error']=str(e);print(json.dumps(row),flush=True)
        rows.append(row);(r.ROOT/'repair/repaired_pvt.json').write_text(json.dumps(rows,indent=2))
