"""Share exact selected PDK BSIM cards for repeated deterministic geometries.

Does not simplify any transistor equation. Original PDK/source DUT unchanged.
This generated deck is for deterministic corners only, NOT mismatch MC: local
random parameter draws must not be shared. MIM wrappers remain unchanged.
"""
from pathlib import Path
import re,json,hashlib

ROOT=Path(__file__).resolve().parent
MODELS=Path('E:/Qoder_proj/sky130_pdk/sky130/continuous/models_fet.spice')

def compile_models():
    text=MODELS.read_text();families={}
    for kind in ['n','p']:
        family=f'sky130_fd_pr__{kind}fet_01v8'
        block=re.search(r'(?ims)^\.subckt\s+'+family+r'\s.*?^\.ends[^\n]*',text).group()
        cards=re.findall(r'(?ims)^\.model\s+\S+\s+[np]mos.*?(?=^\.model|^\.ends)',block)
        active='\n'.join(l for l in block.splitlines() if not l.lstrip().startswith('*'))
        delta=re.search(r'delvto\s*=\s*\{([^}]+)\}',active).group(1)
        local={m[1]:m[2] for m in re.finditer(r'\b(swx_\w+)\s*=\s*\{([^}]+)\}',active)}
        families[family]=(kind,cards,delta,local)
    definitions=[];lines=[];cache={};mapping=[]
    original=ROOT/'sdm3.spi'
    for line in original.read_text().splitlines():
        tokens=line.split()
        if not tokens or not tokens[0].startswith('X') or len(tokens)<6 or tokens[5] not in families:
            lines.append(line);continue
        name,*_=tokens;family=tokens[5];kind,cards,delta,local=families[family]
        values={k:float(v) for k,v in re.findall(r'\b(\w+)=([-+\d.eE]+)',line)}
        defaults={'l':1,'w':1,'nf':1,'ad':0,'as':0,'pd':0,'ps':0,'sa':0,'sb':0,'sd':0,'mult':1}
        defaults.update(values);values=defaults
        values.setdefault('nrd',.14/values['w']);values.setdefault('nrs',.14/values['w'])
        chosen=[]
        for card in cards:
            bounds={k:float(v) for k,v in re.findall(r'\b(lmin|lmax|wmin|wmax)\s*=\s*([-+\d.eE]+)',card,re.I)}
            def in_range(x,lo,hi):
                # Native ngspice INPgetModBin uses 1 nm endpoint tolerance.
                return abs(x-lo)<1e-9 or abs(x-hi)<1e-9 or lo<x<hi
            if in_range(values['l']*1e-6,bounds['lmin'],bounds['lmax']) and in_range(values['w']*1e-6,bounds['wmin'],bounds['wmax']):
                chosen.append(card)
        assert len(chosen)>=1,(name,values,len(chosen))
        # Native model table is prepended: latest matching declaration wins.
        # Confirmed against show all for boundary l=.5um (bin .6, not .5).
        selected=chosen[-1];bin_name=re.search(r'\.model\s+(\S+)',selected,re.I)[1]
        # rsh is the sole geometry-dependent local symbol in these model cards.
        def replace_expr(expr):
            for key,value in local.items():expr=re.sub(r'\b'+key+r'\b','('+value+')',expr)
            for key,value in sorted(values.items(),key=lambda z:-len(z[0])):
                expr=re.sub(r'\b'+re.escape(key)+r'\b',f'({value:.15g})',expr)
            return expr
        model_text=selected
        for key,value in local.items():model_text=re.sub(r'\b'+key+r'\b','('+replace_expr(value)+')',model_text)
        assert not re.search(r'\bswx_\w+',model_text)
        key=hashlib.sha256(model_text.encode()).hexdigest()[:14]
        model_name=f'shared_{kind}_{key}'
        if key not in cache:
            model_text=re.sub(r'(?i)\.model\s+\S+',f'.model {model_name}',model_text,count=1)
            definitions.append(model_text);cache[key]=model_name
        params=' '.join(f'{k}={values[k]:.15g}' for k in ['l','w','nf','ad','as','pd','ps','nrd','nrs','sa','sb','sd'])
        lines.append('M'+name[1:]+' '+' '.join(tokens[1:5])+' '+model_name+' '+params+' delvto={'+replace_expr(delta)+'}')
        mapping.append({'instance_in_subckt':name,'family':family,'selected_bin':bin_name,'shared_model':model_name,'geometry':values})
    out=ROOT/'sdm3_fast.spi'
    out.write_text('* Exact selected-bin/shared-model simulation deck. Deterministic corners only.\n'+
        '\n'.join(definitions)+'\n'+'\n'.join(lines)+'\n',encoding='ascii')
    metadata={'source_sha256':hashlib.sha256(original.read_bytes()).hexdigest(),
        'model_source_sha256':hashlib.sha256(MODELS.read_bytes()).hexdigest(),
        'generated_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),
        'unique_model_cards':len(cache),'mos_definition_instances':len(mapping),
        'restrictions':'tt/ss/ff/sf/fs only; do not use for Monte Carlo/mismatch',
        'mapping':mapping}
    (ROOT/'model_mapping.json').write_text(json.dumps(metadata,indent=2))
    print(json.dumps({k:v for k,v in metadata.items() if k!='mapping'},indent=2))

if __name__=='__main__':compile_models()
