python3 - <<'PY'
from pathlib import Path
import json
root=Path('$PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929/results')
out={}
for p in sorted(root.iterdir()):
    if not p.is_dir():continue
    r={}
    for fn in ['status.json','measurements.json']:
        if (p/fn).exists():r[fn]=json.loads((p/fn).read_text())
    out[p.name]=r
print(json.dumps(out,indent=2))
PY
