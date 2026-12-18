import re,json
import run_ota as r

base=r.ROOT/'candidates'
s=(base/'baseline.spi').read_text()
lines=[]
for line in s.splitlines():
    if line.startswith('*') or line.startswith('.'):
        lines.append(line);continue
    line=re.sub(r'\b(vdd|vss)\b',lambda m:'vss' if m[1]=='vdd' else 'vdd',line)
    line=re.sub(r'sky130_fd_pr__(n|p)fet_01v8',lambda m:'sky130_fd_pr__pfet_01v8' if m[1]=='n' else 'sky130_fd_pr__nfet_01v8',line)
    # Preserve approximate gm/current density on complementary conversion.
    if line.startswith('X'):
        factor=3 if 'pfet_01v8' in line else 1/3
        line=re.sub(r'\bw=([\d.]+)',lambda m:f'w={float(m[1])*factor:.8g}',line)
    lines.append(line)
s='* BIAS_POLARITY=PMOS\n'+'\n'.join(lines)+'\n'
for scale in [1,2,4]:
    candidate=[]
    for line in s.splitlines():
        if line.split() and line.split()[0] in ['XINP','XINN','XR1','XPTP','XPTN','XCML','XCMLO']:
            line=re.sub(r'\bl=([\d.]+)',lambda m:f'l={float(m[1])*scale:.8g}',line)
            line=re.sub(r'\bw=([\d.]+)',lambda m:f'w={float(m[1])*scale:.8g}',line)
            line=re.sub(r'\bnf=(\d+)',lambda m:f'nf={int(m[1])*scale}',line)
        candidate.append(line)
    p=base/f'pmos{scale}.spi';p.write_text('\n'.join(candidate)+'\n')
    try:
        m=r.ac_noise(dut=p,out=f'explore/pmos{scale}');print(json.dumps(m),flush=True)
    except Exception as e:print(str(e),flush=True)
