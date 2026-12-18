"""Bias sweep at unchanged geometry, 20 pF/side Cs and 85 ns integration.

Uses the same PDK and loaded AC/transient benches as baseline. Original
netlist/results remain unchanged; all sweep runs have separate output paths.
"""
import json,hashlib
import run_ota as r
from verify_ota import switched

out=r.ROOT/'optimization';out.mkdir(exist_ok=True)
snapshot=out/'baseline_50uA.spi'
if not snapshot.exists():snapshot.write_bytes(r.DUT.read_bytes())
rows=[]
for current in [10,15,20,25,30,40,50]:
    folder=f'optimization/iref_{current}uA'
    row={'iref_uA':current,'dut_sha256':hashlib.sha256(snapshot.read_bytes()).hexdigest()}
    try:
        row['ac']=r.ac_noise(dut=snapshot,out=folder,iref=current*1e-6)
        row['feedback']=r.feedback(dut=snapshot,out=folder,iref=current*1e-6)
        row['switched']=switched(dut=snapshot,out=folder,iref=current*1e-6)
        row['status']='completed'
        print(json.dumps({'iref_uA':current,'power_mW':row['ac']['power_mW'],
            'gain_dB':row['ac']['gain_dB'],'UGB_MHz':row['ac']['UGB_MHz'],
            'closed_3dB_MHz':row['feedback']['closed_3dB_MHz'],
            'error85_percent':row['feedback']['total_error_at85ns_percent'],
            'sc_error_percent':row['switched']['swing_error_percent'],
            'sc_cm_mV':row['switched']['sampled_cm_max_error_mV'],
            'CT_bare_noise_uV':row['ac']['CT_input_noise_10Hz_20kHz_uV']}),flush=True)
    except Exception as e:
        row['status']='failed';row['error']=str(e);print(json.dumps(row),flush=True)
    rows.append(row)
    (out/'bias_sweep.json').write_text(json.dumps(rows,indent=2))
