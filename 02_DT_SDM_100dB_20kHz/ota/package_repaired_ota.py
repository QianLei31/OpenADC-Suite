"""Package only the selected, verified circuit and identify exact evidence."""
from pathlib import Path
import hashlib,json,shutil
from scipy.io import loadmat
import run_ota as r

out=r.ROOT/'repaired';out.mkdir(exist_ok=True)
source=r.ROOT/'repair/ota_repaired_area1_mim56.spi'
target=out/'ota_stage1.spi';shutil.copyfile(source,target)
points=[('tt',1.8,27,2e-9),('ss',1.62,125,4e-9),('ff',1.98,-40,4e-9)]
hybrid=[]
for corner,vdd,temp,dt in points:
    folder=r.ROOT/'repair/hybrid'/f'ota_repaired_area1_mim56_cp4_samplefirst_nt1_n4096_{corner}_{vdd:g}_{temp:+d}_dt{dt:g}'
    row=json.loads((folder/'metrics.json').read_text());row['raw_folder']=str(folder)
    assert row['SNDR_dB']>100 and row['quantizer_input_peak_V']<.8
    assert row['output_code_max_error_V']<1e-6
    hybrid.append(row)
old=json.loads((r.ROOT/'repair/original_same_load/ac_tt_1.80_+27/metrics.json').read_text())
new=json.loads((r.ROOT/'repair/selected_integration_load/ac_tt_1.80_+27/metrics.json').read_text())
ac=json.loads((r.ROOT/'repair/selected_ac_pvt.json').read_text())
model=loadmat(r.ROOT.parent/'matlab/results/lowpower/lowpower_model.mat',squeeze_me=True,struct_as_record=False)['r']
config={'subcircuit':'ota_stage1','ports':['vss','iref','vdd','vinn','vinp','vocm','voutn','voutp'],
        'IREF_uA':10,'VDD_V':1.8,'VCM_V':.9,'fs_Hz':5.12e6,'BW_Hz':20e3,'bits':3,
        'Cs_pF_per_side':20,'Ci_pF_per_side':40,'external_Cp_pF_per_side':4,
        'internal_linearization_MIM_pF_per_side':56,'external_output_CL_pF_per_side':2,
        'CIFF_ABCD':model.ABCD.tolist(),
        'timing_ns':{'phi1_width':85,'phi2_start':95,'phi2_width':85,'quantizer_start':88,'quantizer_width':3,'code_observation':93},
        'dut_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),
        'simulation_scope':'real SKY130 first OTA and MIM; ideal SC switches, later integrators, quantizer and DAC; deterministic transient',
        'full_SDM_noise_signoff':False}
summary={'configuration':config,'hybrid':hybrid,'ac_pvt':ac,'original_same_load':old,'repaired_same_load':new,
         'power_reduction_fraction':1-new['power_mW']/old['power_mW'],
         'selected_source':str(source),
         'known_limitation':'Intrinsic random noise, mismatch, real sampling switches and real quantizer/DAC are not signed off.'}
(out/'configuration.json').write_text(json.dumps(config,indent=2),encoding='utf-8')
(out/'verification.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(json.dumps({'netlist':str(target),'power_mW':new['power_mW'],'UGB_same31p3load_MHz':new['UGB_MHz'],
                  'hybrid_SNDR_dB':[x['SNDR_dB'] for x in hybrid],
                  'power_reduction_percent':summary['power_reduction_fraction']*100},indent=2))
