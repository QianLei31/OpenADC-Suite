#!/usr/bin/env python3
"""Deterministic Spectre projection of the already-verified selected-bin deck.

Preserves model equations, coefficients, geometry, MOS topology and MIM law.
No original PDK file is modified. Monte Carlo is deliberately unsupported.
"""
from pathlib import Path
import argparse,re,json,hashlib

ASSIGN=re.compile(r"\b([A-Za-z_]\w*)\s*=\s*(\{[^{}]*\}|'[^']*'|\"[^\"]*\"|[^\s]+)")
def value(text):
    text=text.strip()
    if text[:1] in ['{',"'",'"']:text=text[1:-1]
    def nominal(m):
        args=m[1].split(',')
        assert len(args)==3 and float(args[0])==0,'Unexpected stochastic expression: '+m[0]
        return '0'
    text=re.sub(r'(?i)AGAUSS\(([^()]*)\)',nominal,text)
    assert not re.search(r'(?i)AGAUSS|GAUSS|AUNIF|UNIF',text),text
    return text.lower()

def assignments(text):return [(m[1].lower(),value(m[2])) for m in ASSIGN.finditer(text)]
def parameter_blocks(path):
    blocks=[];current=[]
    for line in path.read_text().splitlines():
        line=line.strip()
        if not line or line.startswith('*'):continue
        line=line.split(';',1)[0]
        if line.lower().startswith('.param '):
            if current:blocks.append(' '.join(current))
            current=[line[7:]]
        elif line.lower()=='.param':
            if current:blocks.append(' '.join(current))
            current=[]
        elif line.startswith('+'):current.append(line[1:])
        else:
            if current:blocks.append(' '.join(current));current=[]
    if current:blocks.append(' '.join(current))
    return dict(item for block in blocks for item in assignments(block))

def numeric(s):
    m=re.fullmatch(r'([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)([a-zA-Z]*)',s)
    assert m,s
    scale={'':1,'t':1e12,'g':1e9,'meg':1e6,'k':1e3,'m':1e-3,'u':1e-6,'n':1e-9,'p':1e-12,'f':1e-15,'a':1e-18}
    return float(m[1])*scale[m[2].lower()]

def convert(root,corner):
    pdk=root/'pdk/sky130/continuous';full=root/'project/full_sdm';out=root/'project/spectre/models';out.mkdir(parents=True,exist_ok=True)
    cfg=json.loads((full/'config.json').read_text());mapping=json.loads((full/'model_mapping.json').read_text())
    assert hashlib.sha256((full/'sdm3.spi').read_bytes()).hexdigest()==cfg['netlist_sha256']==mapping['source_sha256']
    assert hashlib.sha256((full/'sdm3_fast.spi').read_bytes()).hexdigest()==mapping['generated_sha256']
    defs={'mc_mm_switch':'0','mc_pr_switch':'0','corner_factor':'1','process_mc_factor':'1','mismatch_factor':'1'}
    for name in ['models_global.spice','parameters_fet_'+corner+'.spice','parameters_res_nom.spice','parameters_cap_nom.spice']:
        defs.update(parameter_blocks(pdk/name))
    models=[];circuit=[];active=None;inside=False
    for raw in (full/'sdm3_fast.spi').read_text().splitlines():
        line=raw.strip()
        if not line or line.startswith('*'):continue
        if line.lower().startswith('.subckt'):inside=True
        if inside:circuit.append(line);continue
        if line.lower().startswith('.model'):
            t=line.split();active={'name':t[1],'type':'n' if t[2]=='nmos' else 'p','body':[]};models.append(active)
        elif line.startswith('+') and active:active['body'].append(line[1:])
        else:raise ValueError(line)
    needed=set()
    def symbols(expr):return set(re.findall(r'\b[A-Za-z_]\w*\b',expr.lower()))&set(defs)
    translated=[];removed=[]
    for model in models:
        params=assignments(' '.join(model['body']))
        keep=[]
        for key,v in params:
            if key in ['level','lmin','lmax','wmin','wmax']:
                removed.append({'model':model['name'],'parameter':key,'value':v,'reason':'level mapped to bsim4; bin bounds retained in original model_mapping.json; this is an explicit selected-bin model.'})
                continue
            needed.update(symbols(v));keep.append((key,v))
        translated.append('model '+model['name']+' bsim4 type='+model['type']+' \\\n'+
                          ' \\\n'.join('    '+k+'=('+v+')' for k,v in keep))
    body=['subckt sky130_fd_pr__cap_mim_m3_1 (c0 c1)',
          'parameters w=1 l=1 mult=1',
          'c1 (c0 c1) capacitor c=(sw_cap_mim_ca*(w+sw_cap_mim_dw*1e6)*(l+sw_cap_mim_dw*1e6))',
          'ends sky130_fd_pr__cap_mim_m3_1']
    needed.update(['sw_cap_mim_ca','sw_cap_mim_dw'])
    for line in circuit:
        t=line.split();head=t[0]
        if head.lower()=='.subckt':body.append('subckt '+t[1]+' ('+' '.join(t[2:])+')')
        elif head.lower()=='.ends':body.append('ends '+t[1])
        elif head[0].upper()=='M':
            params=assignments(' '.join(t[6:]));pp=[]
            for key,v in params:
                if key in ['l','w','pd','ps','sa','sb','sd']:v='%.17g'%(numeric(v)*1e-6)
                elif key in ['ad','as']:v='%.17g'%(numeric(v)*1e-12)
                needed.update(symbols(v));pp.append(key+'=('+v+')')
            body.append(head+' ('+' '.join(t[1:5])+') '+t[5]+' '+' '.join(pp))
        elif head[0].upper()=='X':
            idx=next((i for i,x in enumerate(t) if '=' in x),len(t))-1
            body.append(head+' ('+' '.join(t[1:idx])+') '+t[idx]+' '+' '.join(t[idx+1:]))
        elif head[0].upper()=='R':body.append(head+' ('+' '.join(t[1:3])+') resistor r=%.17g'%numeric(t[3]))
        else:raise ValueError('Unexpected DUT line: '+line)
    order=[];visiting=set();done=set()
    def visit(k):
        if k in done:return
        assert k not in visiting,'Parameter cycle: '+k
        visiting.add(k)
        for dep in sorted(symbols(defs[k])):visit(dep)
        visiting.remove(k);done.add(k);order.append(k)
    for k in sorted(needed):visit(k)
    params=['parameters '+k+'=('+defs[k].lower()+')' for k in order]
    text='// Deterministic SKY130 Spectre projection; original PDK retained unchanged.\n// Do not use this adapter for Monte Carlo. Geometry is explicitly SI.\nsimulator lang=spectre\n'+'\n'.join(params+translated+body)+'\n'
    path=out/('sky130_sdm_'+corner+'.scs');path.write_bytes(text.encode('ascii'))
    record={'corner':corner,'source_sha256':cfg['netlist_sha256'],'selected_deck_sha256':mapping['generated_sha256'],
      'spectre_file_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'model_count':len(models),'parameter_count':len(order),
      'transformations':['ngspice expressions converted to native Spectre','Explicit selected bin models preserve the existing ngspice bin assignment','MOS dimensions and areas converted to SI; no global scale option','MIM deterministic capacitance law preserved','AGAUSS nominal zero only; MC disabled'],
      'non_electrical_model_metadata_removed':removed,'unsupported_use':['Monte Carlo/mismatch; no statistical translation implemented']}
    (out/('conversion_'+corner+'.json')).write_text(json.dumps(record,indent=2))
    print(json.dumps({k:v for k,v in record.items() if k not in ['non_electrical_model_metadata_removed','transformations']},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[3]);p.add_argument('--corner',choices=['tt','ss','ff','sf','fs','all'],default='all');a=p.parse_args()
    for c in (['tt','ss','ff','sf','fs'] if a.corner=='all' else [a.corner]):convert(a.root,c)
