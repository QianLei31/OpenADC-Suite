python3 - <<'PY'
from pathlib import Path
import sys
root=Path('$PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop')
sys.path.insert(0,str(root))
from build_int1_additive import blocks,deps
hm,hs=blocks((root/'switch_debug_20260929/baseline_E1.scs').read_text())
fm,fs=blocks((root/'sky130_sdm_tt_P12_nol_v3c.scs').read_text())
todo=['dff0','buf'];needed=[];cards=set()
while todo:
    n=todo.pop()
    if n in needed or n not in fs:continue
    needed.append(n)
    sc,md=deps(fs[n]);cards|=md
    todo.extend(sc)
text='// Actual full-v3c chopper-divider cells absent from the E1 snapshot.\n'
text+='\n'.join(fm[n] for n in sorted(cards) if n not in hm)
text+='\n'+'\n'.join(fs[n] for n in reversed(needed) if n not in hs)+'\n'
(root/'switch_debug_20260929/chop_cells.scs').write_text(text)
print('Added cells:',[n for n in needed if n not in hs], 'bytes',len(text))
PY
