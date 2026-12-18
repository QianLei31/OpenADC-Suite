import re,json
import run_ota as r
from verify_ota import switched
r.CI=40e-12;r.CP=4e-12;r.CEFF=17e-12;r.BETA=.625
root=r.ROOT/'repair';src=(root/'ab_d5_g80.spi').read_text();rows=[]
def geometry(line,w,l):
    nf=max(1,round(w/10));ad=.29*w;pd=2*w+.58*nf
    for field,v in [('w',w),('l',l),('nf',nf),('ad',ad),('as',ad),('pd',pd),('ps',pd)]:
        line=re.sub(r'\b'+field+r'=[\d.]+',f'{field}={v:.9g}',line)
    return line
for reference_scale,p_factor in [(10,1),(10,1.2),(10,1.5),(30,1),(30,1.2),(30,1.5)]:
    lines=[]
    for line in src.splitlines():
        name=line.split()[0] if line.split() else ''
        if name.startswith('XABPCOPY'):line=geometry(line,reference_scale,.5)
        elif name=='XABPREF':line=geometry(line,4*reference_scale,.7)
        elif name in ['XABPP','XABPN']:line=geometry(line,160*p_factor,.7)
        lines.append(line)
    tag=f'balanced_r{reference_scale}_p{p_factor:g}';p=root/f'{tag}.spi';p.write_text('\n'.join(lines)+'\n')
    row={'tag':tag,'dut':str(p)}
    try:
        row['ac']=r.ac_noise(dut=p,out=f'repair/{tag}',iref=8e-6)
        row['feedback']=r.feedback(dut=p,out=f'repair/{tag}',iref=8e-6,step=.161998172836,resistive_bias=True)
        row['switched']=switched(dut=p,out=f'repair/{tag}',iref=8e-6,step=.161998172836,resistive_bias=True)
        row['status']='completed'
        print(json.dumps({'tag':tag,'quiescent_mW':row['ac']['power_mW'],
            'UGB_MHz':row['ac']['UGB_MHz'],'error85_pct':row['feedback']['total_error_at85ns_percent'],
            'sc_error_pct':row['switched']['swing_error_percent'],
            'sc_cm_mV':row['switched']['sampled_cm_max_error_mV'],
            'active_mW':row['switched']['active_average_power_mW']}),flush=True)
    except Exception as e:row['status']='failed';row['error']=str(e);print(json.dumps(row),flush=True)
    rows.append(row);(root/'balanced_sweep.json').write_text(json.dumps(rows,indent=2))
