import json,re
import numpy as np
import run_ota as r
r.CI=40e-12;r.CP=4e-12;r.CEFF=17e-12;r.BETA=.625
root=r.ROOT/'repair';src=(r.ROOT/'optimization/ugb10_i10uA.spi').read_text()
def bank(name,d,g,s,b,w,l,pol='n'):
    count=int(np.ceil(w/700));w=w/count;nf=max(1,round(w/12));ad=.29*w;pd=2*w+.58*nf
    return [f'{name}_{k} {d} {g} {s} {b} sky130_fd_pr__{pol}fet_01v8 l={l:g} w={w:.10g} nf={nf} ad={ad:.10g} as={ad:.10g} pd={pd:.10g} ps={pd:.10g}' for k in range(count)]
rows=[]
for ratio,center in [(4.45,0)]+[(k,f) for k in [7,9,11] for f in [.15,.25,.35]]:
    lines=[]
    for line in src.splitlines():
        name=line.split()[0] if line.split() else ''
        if name.startswith(('XTAIL_','XINP','XINN')):continue
        if line.startswith('.ends'):
            lines+=bank('XTLREF','tlref','tlref','vss','vss',384,4)
            lines+=bank('XTLBIAS','tlref','vbp','vdd','vdd',80,.7,'p')
            groups=[('L','tail',(1-center)/2,ratio),('R','tail2',(1-center)/2,1/ratio)]
            if center:groups += [('C','tail3',center,1)]
            for label,tail,weight,kr in groups:
                lines+=bank('XTL'+label,tail,'tlref','vss','vss',5222.4*weight,4)
                small=2611.2*weight/(1+kr)
                lines+=bank('XI'+label+'P','a1','vinp',tail,'vss',small*kr,4)
                lines+=bank('XI'+label+'N','a2','vinn',tail,'vss',small,4)
        lines.append(line)
    tag=f'mt_k{ratio:g}_c{center:g}';p=root/f'{tag}.spi';p.write_text('\n'.join(lines)+'\n')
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
    d=np.loadtxt(folder/'transfer.dat',skiprows=1);sel=abs(d[:,0])<.05
    coef=np.polynomial.polynomial.polyfit(d[sel,0],d[sel,1],7)
    sel=abs(d[:,0])<.07
    linear=coef[1]*d[sel,0]+coef[0]
    err=np.sqrt(np.mean((d[sel,1]-linear)**2))/np.sqrt(np.mean(linear**2))
    row={'tag':tag,'ratio':ratio,'center_weight':center,'gm0_S':coef[1],
        'c3_over_c1':coef[3]/coef[1],'c5_over_c1':coef[5]/coef[1],
        'relative_rms_nonlinearity_70mV':err}
    rows.append(row);print(json.dumps(row),flush=True)
(root/'multitanh_static.json').write_text(json.dumps(rows,indent=2))
