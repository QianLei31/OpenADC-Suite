"""Constant input gate-area variants: shorter L, more parallel W.

No change to Cs, Ci, timing or main current ratio. Track the input replica.
"""
import re,json
import run_ota as r
from verify_ota import switched
base=r.ROOT/'optimization';rows=[]
for current,scale in [(20,2),(25,2),(20,4),(25,4)]:
    source=(base/f'rebias_{current}uA.spi').read_text();lines=[]
    for line in source.splitlines():
        name=line.split()[0] if line.split() else ''
        if name.startswith(('XINP','XINN')):
            line=re.sub(r'\bl=4\b',f'l={4/scale:g}',line)
            for k in range(scale):lines.append(line.replace(name+' ',name+f'_G{k} ',1))
        elif name=='XR1':
            line=re.sub(r'\bl=4\b',f'l={4/scale:g}',line)
            for k in range(scale):lines.append(line.replace(name+' ',name+f'_G{k} ',1))
        else:lines.append(line)
    tag=f'gmid{scale}_{current}uA';path=base/f'{tag}.spi';path.write_text('\n'.join(lines)+'\n')
    row={'iref_uA':current,'input_parallel_scale':scale,'dut':str(path)}
    try:
        row['ac']=r.ac_noise(dut=path,out=f'optimization/{tag}',iref=current*1e-6)
        row['feedback']=r.feedback(dut=path,out=f'optimization/{tag}',iref=current*1e-6)
        row['switched']=switched(dut=path,out=f'optimization/{tag}',iref=current*1e-6)
        row['status']='completed'
        print(json.dumps({'tag':tag,'power_mW':row['ac']['power_mW'],
            'gain_dB':row['ac']['gain_dB'],'closed_3dB_MHz':row['feedback']['closed_3dB_MHz'],
            'error85_percent':row['feedback']['total_error_at85ns_percent'],
            'sc_error_percent':row['switched']['swing_error_percent'],
            'sc_cm_mV':row['switched']['sampled_cm_max_error_mV'],
            'CT_noise_uV':row['ac']['CT_input_noise_10Hz_20kHz_uV']}),flush=True)
    except Exception as e:row['status']='failed';row['error']=str(e);print(json.dumps(row),flush=True)
    rows.append(row);(base/'input_gmid_sweep.json').write_text(json.dumps(rows,indent=2))
