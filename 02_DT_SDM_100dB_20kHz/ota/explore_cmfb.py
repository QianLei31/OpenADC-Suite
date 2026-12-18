import re,json
import run_ota as r
base=r.ROOT/'candidates';s=(base/'ln_i2_w1.spi').read_text()
for scale in [2,4,8]:
    lines=[]
    for line in s.splitlines():
        name=line.split()[0] if line.split() else ''
        if name in ['XCMS','XCMR','XCMT','XCML','XCMLO']:
            line=re.sub(r'\bw=([\d.]+)',lambda m:f'w={float(m[1])*scale:.8g}',line)
            line=re.sub(r'\bnf=(\d+)',lambda m:f'nf={int(m[1])*scale}',line)
        lines.append(line)
    tag=f'ln_i2_w1_cm{scale}';p=base/f'{tag}.spi';p.write_text('\n'.join(lines)+'\n')
    print(tag,flush=True)
    try:
        print(json.dumps(r.ac_noise(dut=p,out='explore/'+tag)),flush=True)
        print(json.dumps(r.feedback(dut=p,out='explore/'+tag)),flush=True)
    except Exception as e:print(str(e),flush=True)
