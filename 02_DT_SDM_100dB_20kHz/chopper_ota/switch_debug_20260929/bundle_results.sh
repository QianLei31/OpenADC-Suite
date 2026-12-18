python3 - <<'PY'
from pathlib import Path
import hashlib,json,re,zipfile
root=Path('$PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929')
states=[json.loads(p.read_text()) for p in (root/'results').glob('*/status.json')]
assert states and all(s['status']=='analysed' for s in states),'Wait for every small run to finish'
dest=root/'small_module_results.zip'
with zipfile.ZipFile(str(dest),'w',compression=zipfile.ZIP_DEFLATED) as z:
    for p in sorted((root/'results').glob('*/*')):
        if p.is_file() and p.suffix in ['.json','.csv','.scs','.log']:
            z.write(str(p),str(p.relative_to(root)))
    for p in sorted(root.iterdir()):
        if p.is_file() and p.suffix in ['.py','.json','.scs','.md','.csv']:
            z.write(str(p),p.name)
    for name in re.findall(r'^ahdl_include "([^"]+)"',(root/'baseline_E1.scs').read_text(),re.M):
        p=Path(name);z.write(str(p),'dependencies/'+p.name)
print(json.dumps({'path':str(dest),'bytes':dest.stat().st_size,'sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'runs':len(states)}))
PY
