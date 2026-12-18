import re,json
import run_ota as r
from verify_ota import switched
r.CI=40e-12;r.CP=4e-12;r.CEFF=17e-12;r.BETA=.625
root=r.ROOT/'repair';src=(root/'balanced_r10_p1.2.spi').read_text();rows=[]
def resize(line,factor):
    w=float(re.search(r'\bw=([\d.]+)',line)[1])*factor
    nf=max(1,round(w/10));pd=2*w+.58*nf
    for key,v in [('w',w),('nf',nf),('ad',.29*w),('as',.29*w),('pd',pd),('ps',pd)]:
        line=re.sub(r'\b'+key+r'=[\d.]+',f'{key}={v:.9g}',line)
    return line
for cm,gain,iref in [(4,80,8),(10,80,8),(10,160,6),(20,160,6)]:
    lines=[]
    for line in src.splitlines():
        name=line.split()[0] if line.split() else ''
        if name in ['XCMS','XCMR','XCMT','XCML','XCMLO']:line=resize(line,cm*8/iref)
        if name in ['CCP','CCN']:line=re.sub(r'0.39p$',f'{.39*cm}p',line)
        if name.startswith('XABBOOST') or name in ['XABPP','XABPN']:line=resize(line,gain/80)
        if name=='XABTAIL':line=resize(line,8/iref)
        if name=='R1':line=f'R1 x1 srep {20*50/iref:g}k'
        if name=='RB2':line=f'RB2 vdd x2 {24*50/iref:g}k'
        lines.append(line)
    tag=f'cm{cm}_g{gain}_i{iref}';p=root/f'{tag}.spi';p.write_text('\n'.join(lines)+'\n')
    row={'tag':tag,'iref_uA':iref,'dut':str(p)}
    try:
        row['ac']=r.ac_noise(dut=p,out=f'repair/{tag}',iref=iref*1e-6)
        row['feedback']=r.feedback(dut=p,out=f'repair/{tag}',iref=iref*1e-6,step=.161998172836,resistive_bias=True)
        row['switched']=switched(dut=p,out=f'repair/{tag}',iref=iref*1e-6,step=.161998172836,resistive_bias=True)
        row['status']='completed'
        print(json.dumps({'tag':tag,'quiescent_mW':row['ac']['power_mW'],
            'UGB_MHz':row['ac']['UGB_MHz'],'error85_pct':row['feedback']['total_error_at85ns_percent'],
            'sc_error_pct':row['switched']['swing_error_percent'],
            'sc_cm_mV':row['switched']['sampled_cm_max_error_mV'],
            'active_mW':row['switched']['active_average_power_mW']}),flush=True)
    except Exception as e:row['status']='failed';row['error']=str(e);print(json.dumps(row),flush=True)
    rows.append(row);(root/'cmfb_sweep.json').write_text(json.dumps(rows,indent=2))
