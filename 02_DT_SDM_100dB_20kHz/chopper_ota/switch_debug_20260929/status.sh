python3 - <<'PY'
from pathlib import Path
import json,re
root=Path('$PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929')
for p in sorted((root/'results').glob('*/status.json')):
    s=json.loads(p.read_text())
    print(p.parent.name,s.get('status'),s.get('elapsed_s'),s.get('summary',{}))
    if s.get('status')!='analysed':
        log=Path(s['run'])/'spectre.log'
        if log.exists():
            txt=log.read_text(errors='replace')
            errors=[l for l in txt.splitlines() if 'ERROR' in l or 'WARNING' in l]
            print('diagnostics',errors[-4:])
            print(txt[-500:])
        log=root/(p.parent.name+'.log')
        if log.exists(): print('launcher tail',log.read_text(errors='replace')[-700:])
PY
