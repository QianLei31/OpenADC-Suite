python3 - <<'PY'
from pathlib import Path
import json
root=Path('$PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929')
for p in sorted((root/'results').glob('replay*/status.json')):
    s=json.loads(p.read_text())
    print(p.parent.name,s['status'],s.get('elapsed_s'),s.get('summary',{}))
    if s['status']!='analysed':
        q=root/(p.parent.name+'.log')
        if q.exists(): print(q.read_text(errors='replace')[-1000:])
PY
