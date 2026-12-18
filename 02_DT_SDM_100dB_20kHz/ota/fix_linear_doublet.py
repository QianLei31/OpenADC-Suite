"""PDK multi-tanh-inspired MOS doublet + matched long-channel tail mirrors.
Geometry ratio is swept because SKY130 devices are not ideal exponentials.
"""
import re,json
import numpy as np
import run_ota as r
r.CI=40e-12;r.CP=4e-12;r.CEFF=17e-12;r.BETA=.625
root=r.ROOT/'repair';src=(r.ROOT/'optimization/ugb10_i10uA.spi').read_text()

def bank(name,d,g,s,b,w,l,pol='n'):
    count=int(np.ceil(w/700));wu=w/count;nf=max(1,round(wu/12));ad=.29*wu;pd=2*wu+.58*nf
    return [f'{name}_{k} {d} {g} {s} {b} sky130_fd_pr__{pol}fet_01v8 l={l:g} w={wu:.10g} nf={nf} ad={ad:.10g} as={ad:.10g} pd={pd:.10g} ps={pd:.10g}' for k in range(count)]

rows=[]
for ratio in [1,2,3,3.7320508,5,7]:
    lines=[]
    for line in src.splitlines():
        name=line.split()[0] if line.split() else ''
        if name.startswith(('XTAIL_','XINP','XINN')):continue
        if line.startswith('.ends'):
            lines += bank('XTLREF','tlref','tlref','vss','vss',384,4)
            lines += bank('XTLBIAS','tlref','vbp','vdd','vdd',80,.7,'p')
            lines += bank('XTLEFT','tail','tlref','vss','vss',2611.2,4)
            lines += bank('XTRIGHT','tail2','tlref','vss','vss',2611.2,4)
            wsmall=1305.6/(1+ratio);wlarge=wsmall*ratio
            lines += bank('XLIP','a1','vinp','tail','vss',wlarge,4)
            lines += bank('XLIN','a2','vinn','tail','vss',wsmall,4)
            lines += bank('XRIP','a1','vinp','tail2','vss',wsmall,4)
            lines += bank('XRIN','a2','vinn','tail2','vss',wlarge,4)
        lines.append(line)
    tag=f'doublet_k{ratio:g}';p=root/f'{tag}.spi';p.write_text('\n'.join(lines)+'\n')
    row={'ratio':ratio,'dut':str(p),'tag':tag}
    try:
        row['ac']=r.ac_noise(dut=p,out=f'repair/{tag}',iref=10e-6)
        deck=r.preamble(dut=p,iref=10e-6)+'''
VDIFF vid vss 0
EIP vinp vocm vid vss 0.5
EIN vinn vocm vid vss -0.5
VOP outp vss 0.9
VON outn vss 0.9
XOTA vss iref vdd vinn vinp vocm outn outp ota_stage1
.control
set noaskquit
set num_threads=1
set wr_singlescale
set wr_vecnames
set numdgt=12
dc VDIFF -0.15 0.15 0.0005
let idi=i(VOP)-i(VON)
wrdata transfer.dat idi
quit
.endc
.end
'''
        folder,_,_=r.run_deck('gm_curve',deck,f'repair/{tag}')
        data=np.loadtxt(folder/'transfer.dat',skiprows=1);sel=abs(data[:,0])<.03
        coef=np.polynomial.polynomial.polyfit(data[sel,0],data[sel,1],5)
        row['gm0_S']=coef[1];row['cubic_over_linear_perV2']=coef[3]/coef[1]
        row['status']='completed'
        print(json.dumps({'ratio':ratio,'gain_dB':row['ac']['gain_dB'],
            'UGB_MHz':row['ac']['UGB_MHz'],'power_mW':row['ac']['power_mW'],
            'gm0_S':coef[1],'cubic_ratio':coef[3]/coef[1]}),flush=True)
    except Exception as e:row['status']='failed';row['error']=str(e);print(json.dumps(row),flush=True)
    rows.append(row);(root/'doublet_sweep.json').write_text(json.dumps(rows,indent=2))
