python3 - <<'PY'
from pathlib import Path
import json
root=Path('$PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929')
for p in sorted((root/'results').glob('*/status.json')):
    if not p.parent.name.startswith(('v3c_','replay_staged')):continue
    s=json.loads(p.read_text());q=s.get('summary',{})
    print(p.parent.name,s['status'],'wall_s',s.get('elapsed_s'),'held_rms_uV',q.get('held_residual_rms_uV'),'held_peak_uV',q.get('held_residual_peak_uV'),'coef',q.get('held_linear_fit_coefficients'))
    if s['status'] in ['failed','timeout']:
        print((root/(p.parent.name+'.log')).read_text(errors='replace')[-1000:])
PY
