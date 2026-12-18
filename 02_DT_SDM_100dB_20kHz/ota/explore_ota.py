from pathlib import Path
import re,json
import run_ota as r

source=r.DUT.read_text()
base=r.ROOT/'candidates';base.mkdir(exist_ok=True)
(base/'baseline.spi').write_text(source)

def sized(text,names,scale_l,scale_w):
    lines=[]
    for line in text.splitlines():
        if line.split() and line.split()[0] in names:
            line=re.sub(r'\bl=([\d.]+)',lambda m:f'l={float(m[1])*scale_l:.6g}',line)
            line=re.sub(r'\bw=([\d.]+)',lambda m:f'w={float(m[1])*scale_w:.6g}',line)
            line=re.sub(r'\bnf=(\d+)',lambda m:f'nf={max(1,round(int(m[1])*scale_w))}',line)
        lines.append(line)
    return '\n'.join(lines)+'\n'

rows=[]
for scale in [2,4,8]:
    s=sized(source,['XINP','XINN','XR1'],scale,scale)
    s=sized(s,['XPTP','XPTN','XCML','XCMLO'],scale,scale)
    p=base/f'long{scale}.spi';p.write_text(s)
    try:
        m=r.ac_noise(dut=p,out=f'explore/long{scale}');m['candidate']=p.name
        rows.append(m);print(json.dumps(m),flush=True)
    except Exception as e: print(p.name,str(e),flush=True)
(base/'explore.json').write_text(json.dumps(rows,indent=2))
