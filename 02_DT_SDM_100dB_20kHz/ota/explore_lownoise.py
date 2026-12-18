import re,json
import run_ota as r
base=r.ROOT/'candidates'
source=(base/'baseline.spi').read_text()

def set_geom(line,l,w,nf=None):
    line=re.sub(r'\bl=[\d.]+',f'l={l:.8g}',line)
    line=re.sub(r'\bw=[\d.]+',f'w={w:.8g}',line)
    if nf is not None:line=re.sub(r'\bnf=\d+',f'nf={nf}',line)
    return line

rows=[]
for current_scale,input_scale in [(1,1),(2,1),(4,1),(2,2),(4,2),(4,4)]:
    s=[]
    for line in source.splitlines():
        tok=line.split();name=tok[0] if tok else ''
        if name in ['XINP','XINN']:
            line=set_geom(line,4,652.8*current_scale*input_scale,48*current_scale*input_scale)
        elif name=='XR1':
            line=set_geom(line,4,76.8*input_scale,8*input_scale)
        elif name=='XTAIL':
            line=set_geom(line,.5,163.2*current_scale,12*current_scale)
        elif name in ['XNCP','XNCN','XPCN','XPCP']:
            w=float(re.search(r'\bw=([\d.]+)',line)[1]);nf=int(re.search(r'nf=(\d+)',line)[1])
            line=set_geom(line,float(re.search(r'\bl=([\d.]+)',line)[1]),w*current_scale,nf*current_scale)
        elif name in ['XPTN','XPTP']:
            line=set_geom(line,4,130.56*(4/.7)*current_scale,48*current_scale)
        elif name in ['XCML','XCMLO']:
            line=set_geom(line,4,7.68*(4/.7),4)
        if line.startswith('X'):
            width=float(re.search(r'\bw=([\d.]+)',line)[1])
            fingers=int(re.search(r'\bnf=(\d+)',line)[1])
            count=1
            while width/count>800:count*=2
            for index in range(count):
                new=line.replace(name+' ',name+f'_P{index} ',1) if count>1 else line
                new=re.sub(r'\bw=[\d.]+',f'w={width/count:.8g}',new)
                new=re.sub(r'\bnf=\d+',f'nf={max(1,fingers//count)}',new)
                s.append(new)
        else:s.append(line)
    tag=f'ln_i{current_scale}_w{input_scale}';p=base/f'{tag}.spi';p.write_text('\n'.join(s)+'\n')
    try:
        m=r.ac_noise(dut=p,out=f'explore/{tag}');m['candidate']=tag;rows.append(m);print(json.dumps(m),flush=True)
    except Exception as e:print(tag,str(e),flush=True)
(base/'lownoise.json').write_text(json.dumps(rows,indent=2))
