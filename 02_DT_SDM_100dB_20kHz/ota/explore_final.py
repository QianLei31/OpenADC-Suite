import re,json
import run_ota as r
base=r.ROOT/'candidates';source=(base/'ln_i2_w1.spi').read_text()
for tag,cas,cm,cap in [('fastcas',3,1,.39),('fastcas_cm',3,2,2),('fastcas_cm4',3,4,4)]:
    lines=[]
    for line in source.splitlines():
        name=line.split()[0] if line.split() else ''
        factor=1
        if name in ['XNCP','XNCN','XPCN','XPCP','XD1','XDP1']:factor=cas
        if name in ['XCMS','XCMR','XCMT','XCML','XCMLO']:factor=cm
        if factor!=1:
            line=re.sub(r'\bw=([\d.]+)',lambda m:f'w={float(m[1])*factor:.8g}',line)
            line=re.sub(r'\bnf=(\d+)',lambda m:f'nf={int(m[1])*factor}',line)
        if name in ['CCP','CCN']:line=re.sub(r'390f$',f'{cap}p',line)
        lines.append(line)
    p=base/f'{tag}.spi';p.write_text('\n'.join(lines)+'\n')
    print(tag,flush=True)
    try:
        print(json.dumps(r.ac_noise(dut=p,out='explore/'+tag)),flush=True)
        print(json.dumps(r.feedback(dut=p,out='explore/'+tag)),flush=True)
    except Exception as e:print(str(e),flush=True)
