"""Actual MOS-only slew-current assistance for the low-GBW OTA.

Rectify input-pair imbalance and boost tail plus BOTH PMOS supply branches.
The steady small-signal bias is kept low; this is an exploratory class-AB
extension, verified before any promotion to the active candidate.
"""
import re,json
import run_ota as r
from verify_ota import switched

r.CI=40e-12;r.CP=.1*r.CI
r.CEFF=r.CL+r.CI*(r.CS+r.CP)/(r.CI+r.CS+r.CP);r.BETA=r.CI/(r.CI+r.CS+r.CP)
root=r.ROOT/'repair';root.mkdir(exist_ok=True)
source=(r.ROOT/'optimization/ugb10_i8uA.spi').read_text()

def mos(name,d,g,s,b,pol,w,l=.5):
    nf=max(1,round(w/10));ad=.29*w;pd=2*w+.58*nf
    return f'{name} {d} {g} {s} {b} sky130_fd_pr__{pol}fet_01v8 l={l:g} w={w:g} nf={nf} ad={ad:g} as={ad:g} pd={pd:g} ps={pd:g}'

def addition(idet,gain):
    z=['* MOS differential-current rectifier and symmetric slew boost.']
    z += [mos('XABTAIL','abt','iref','vss','vss','n',48*idet/8),
          mos('XABIP','abdp','vinp','abt','vss','n',8),
          mos('XABIN','abdn','vinn','abt','vss','n',8),
          mos('XABLP','abdp','abdp','vdd','vdd','p',8,.7),
          mos('XABLN','abdn','abdn','vdd','vdd','p',8,.7)]
    for suffix,load in [('P','abdp'),('N','abdn')]:
        nr='abnr'+suffix.lower()
        z += [mos('XABREFP'+suffix,nr,load,'vdd','vdd','p',8,.7),
              mos('XABREFN'+suffix,nr,nr,'vss','vss','n',2)]
    for suffix,load,opposite in [('P','abdp','abnrn'),('N','abdn','abnrp')]:
        rect='abrect'+suffix.lower()
        z += [mos('XABSR'+suffix,rect,load,'vdd','vdd','p',8,.7),
              mos('XABSUB'+suffix,rect,opposite,'vss','vss','n',2),
              mos('XABRECT'+suffix,rect,rect,'vss','vss','n',1),
              mos('XABBOOST'+suffix,'tail',rect,'vss','vss','n',gain),
              mos('XABPCOPY'+suffix,'abpb',rect,'vss','vss','n',1)]
    z += [mos('XABPREF','abpb','abpb','vdd','vdd','p',2,.35),
          mos('XABPP','pp','abpb','vdd','vdd','p',gain,.35),
          mos('XABPN','pn','abpb','vdd','vdd','p',gain,.35),
          'RABOFF abpb vdd 1G']
    return '\n'.join(z)+'\n'

rows=[]
for idet,gain in [(2,40),(5,40),(5,80),(10,80)]:
    tag=f'ab_d{idet}_g{gain}';p=root/f'{tag}.spi'
    p.write_text(source.replace('.ends ota_stage1',addition(idet,gain)+'.ends ota_stage1'))
    row={'tag':tag,'idet_uA':idet,'boost_gain':gain,'dut':str(p)}
    try:
        row['ac']=r.ac_noise(dut=p,out=f'repair/{tag}',iref=8e-6)
        row['feedback']=r.feedback(dut=p,out=f'repair/{tag}',iref=8e-6,step=.384*.5/1.18519855279)
        row['switched']=switched(dut=p,out=f'repair/{tag}',iref=8e-6,step=.384*.5/1.18519855279)
        row['status']='completed'
    except Exception as e:row['status']='failed';row['error']=str(e)
    rows.append(row);(root/'adaptive_sweep.json').write_text(json.dumps(rows,indent=2))
    print(json.dumps(row),flush=True)
