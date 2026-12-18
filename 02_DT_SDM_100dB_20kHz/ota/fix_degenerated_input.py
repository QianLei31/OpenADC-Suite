"""Linearized input pair: keep peak current capability while lowering gm/BW.
Source degeneration is included in the input-tracking bias replica.
"""
import re,json
import run_ota as r
from verify_ota import switched
r.CI=40e-12;r.CP=4e-12;r.CEFF=17e-12;r.BETA=.625
root=r.ROOT/'repair';src=(r.ROOT/'optimization/baseline_50uA.spi').read_text();rows=[]
for current,rs in [(15,200),(15,400),(15,800),(20,200),(20,400),(20,800),(20,1200)]:
    lines=[]
    for line in src.splitlines():
        name=line.split()[0] if line.split() else ''
        if name.startswith('XINP'):line=line.replace('vinp tail vss','vinp dsp vss')
        if name.startswith('XINN'):line=line.replace('vinn tail vss','vinn dsn vss')
        if name=='XR1':line=line.replace('vocm srep vss','vocm dsrep vss')
        if name=='R1':line=f'R1 x1 srep {20*50/current:.9g}k'
        if name=='RB2':line=f'RB2 vdd x2 {24*50/current:.9g}k'
        if line.startswith('.ends'):
            lines += [f'RDEGP dsp tail {rs}',f'RDEGN dsn tail {rs}',f'RDEGREP dsrep srep {34*rs}']
        lines.append(line)
    tag=f'deg_i{current}_r{rs}';p=root/f'{tag}.spi';p.write_text('\n'.join(lines)+'\n')
    row={'tag':tag,'iref_uA':current,'dut':str(p),'Rs_ohm':rs}
    try:
        row['ac']=r.ac_noise(dut=p,out=f'repair/{tag}',iref=current*1e-6)
        row['feedback']=r.feedback(dut=p,out=f'repair/{tag}',iref=current*1e-6,step=.161998172836,resistive_bias=True)
        row['switched']=switched(dut=p,out=f'repair/{tag}',iref=current*1e-6,step=.161998172836,resistive_bias=True)
        row['status']='completed'
        print(json.dumps({'tag':tag,'power_mW':row['ac']['power_mW'],'gain_dB':row['ac']['gain_dB'],
            'UGB_MHz':row['ac']['UGB_MHz'],'error85_pct':row['feedback']['total_error_at85ns_percent'],
            'sc_error_pct':row['switched']['swing_error_percent'],
            'sc_cm_mV':row['switched']['sampled_cm_max_error_mV'],
            'active_mW':row['switched']['active_average_power_mW']}),flush=True)
    except Exception as e:row['status']='failed';row['error']=str(e);print(json.dumps(row),flush=True)
    rows.append(row);(root/'degeneration_sweep.json').write_text(json.dumps(rows,indent=2))
