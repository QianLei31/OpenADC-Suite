import json,hashlib
import sys
import numpy as np
from pathlib import Path
R=Path(__file__).resolve().parent
if (R/'ACTIVE_REVISION.json').exists():
    active=json.loads((R/'ACTIVE_REVISION.json').read_text())
    actual=hashlib.sha256((R/'sdm3.spi').read_bytes()).hexdigest()
    assert actual==active['source_sha256'],'Current netlist changed after the published regression.'
    summary=json.loads((Path(active['design_directory'])/'verification_summary.json').read_text())
    assert summary['source_sha256']==actual
    assert hashlib.sha256((R/'sdm3_fast.spi').read_bytes()).hexdigest()==summary['compiled_sha256']
    (R/'VERIFICATION.json').write_text(json.dumps(summary,indent=2))
    print(json.dumps({'status':summary['status'],'full_run':summary['after'],'interface_corners':list(summary['dynamic_interface_corners'])},indent=2))
    sys.exit(0)
cfg=json.loads((R/'config.json').read_text());mapping=json.loads((R/'model_mapping.json').read_text())
current=mapping['generated_sha256'];checks=[]
for p in sorted((R/'results').glob('*/metrics.json')):
    meta=p.parent/'run_metadata.json'
    if not meta.exists():continue
    m=json.loads(meta.read_text())
    if m['dut_sha256']!=current or m['ngspice_returncode']!=0:continue
    metric=json.loads(p.read_text())
    if 'INVALID' in metric.get('status',''):continue
    if 'checkpoint_selfcheck' in p.parent.name:continue
    checks.append({'directory':p.parent.name,'metrics':metric})
f=R/'results/fast_full_tt_32_b4ec9d4d27'
s=np.loadtxt(f/'samples.csv',delimiter=',');d=np.loadtxt(f/'full.dat',skiprows=1)
bits=s[:,15:18]>.9
full_extra={'binary_equals_thermometer_count':bool(np.all(bits.astype(int)@np.array([4,2,1])==s[:,1]))}
active=d[:,0]>1e-6+10/cfg['fs_Hz'];t=d[active,0]
full_extra['time_weighted_CM_V']=(np.trapz(d[active,4:7],t,axis=0)/(t[-1]-t[0])).tolist()
full_extra['sample_integrate_no_overlap']=bool(not np.any((d[active,17]>.9)&(d[active,20]>.9)))
full_extra['input_frequency_Hz']=20000
failed=[c['directory'] for c in checks if c['metrics'].get('all_passed') is False]
result={'source_sha256':cfg['netlist_sha256'],'compiled_sha256':current,
 'status':'Complete transistor-level core; loaded quantizer threshold check FAILED; 100 dB SNDR NOT verified.' if failed else 'Complete transistor-level core; short nominal functional checks passed. 100 dB SNDR NOT verified.',
 'failed_checks':failed,
 'current_netlist_test_results':checks,'additional_full_record_checks':full_extra,
 'not_verified':['long-record full-circuit SNDR','sampled intrinsic noise','closed-loop periodic/CMFB stability margin','all-circuit PVT','device/capacitor mismatch','all bootstrap device terminal stress','layout and extraction'],
 'historical_note':'fast_full_tt_64_1b17c768ca used the preceding OTA1 geometry and 50uA reference. Do not quote as the current design.'}
(R/'VERIFICATION.json').write_text(json.dumps(result,indent=2));print(json.dumps({'tests':len(checks),'extra':full_extra},indent=2))
