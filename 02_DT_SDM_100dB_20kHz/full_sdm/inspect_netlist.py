"""Expand all DUT subcircuits to a reviewable PDK device connection table."""
import re,csv,json,hashlib
from pathlib import Path
R=Path(__file__).resolve().parent
text=(R/'sdm3.spi').read_text();sub={};name=None
for raw in text.splitlines():
    line=raw.strip();t=line.split()
    if not t or line.startswith('*'):continue
    if t[0].lower()=='.subckt':name=t[1];sub[name]=(t[2:],[])
    elif t[0].lower()=='.ends':name=None
    elif name:sub[name][1].append(t)
rows=[]
def expand(name,prefix,ports):
    pins,body=sub[name];assert len(pins)==len(ports),(name,len(pins),len(ports))
    mapped=dict(zip(pins,ports))
    def net(n):return mapped.get(n,prefix+'.'+n)
    for t in body:
        instance=prefix+'.'+t[0]
        if t[0][0].upper()=='R':
            rows.append(dict(instance=instance,kind='R',model='resistor',nodes=' '.join(map(net,t[1:3])),parameters=' '.join(t[3:])))
        elif t[0][0].upper()=='X':
            idx=next((i for i,s in enumerate(t) if s in sub or s.startswith('sky130_')),None)
            assert idx, t
            model=t[idx];nodes=list(map(net,t[1:idx]))
            if model in sub:expand(model,instance,nodes)
            else:
                kind='MOS' if 'fet_' in model else 'MIM'
                assert len(nodes)==(4 if kind=='MOS' else 2),t
                rows.append(dict(instance=instance,kind=kind,model=model,nodes=' '.join(nodes),parameters=' '.join(t[idx+1:])))
        else:raise AssertionError('Unexpected active/ideal element: '+str(t))
expand('sdm3','XDUT',sub['sdm3'][0])
assert len(set(r['instance'] for r in rows))==len(rows)
with (R/'devices.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
summary={k:sum(r['kind']==k for r in rows) for k in ['MOS','MIM','R']}
summary['total_leaf_devices']=len(rows);summary['source_sha256']=hashlib.sha256((R/'sdm3.spi').read_bytes()).hexdigest()
summary['all_subcircuit_pin_counts_correct']=True
summary['ideal_active_devices_in_DUT']=False
summary['note']='Connectivity audit only. MOS model wrappers/physical parasitics and layout are not expanded.'
(R/'netlist_audit.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
