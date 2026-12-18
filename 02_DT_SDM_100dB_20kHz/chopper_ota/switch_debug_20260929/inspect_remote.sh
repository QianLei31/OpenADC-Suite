python3 - <<'PY'
from pathlib import Path
import re
root=Path('$PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre')
text=(root/'review_chop/add_P12_E1.scs').read_text()
print('HEADER')
print('\n'.join(text.splitlines()[:12]))
print('INT1 NONCAP INSTANCE LINES')
m=re.search(r'^subckt int1_full \(.*?^ends int1_full\s*$',text,re.M|re.S)
print('\n'.join(l for l in m.group(0).splitlines() if not l.startswith('XCI') and not l.startswith('XCS')))
print('PHASE VA')
for line in text.splitlines():
    if line.startswith('ahdl_include') and 'phase_gen' in line:
        p=Path(re.search(r'"([^"]+)"',line).group(1))
        print(p, p.read_text())
print('MIM')
m=re.search(r'^subckt sky130_fd_pr__cap_mim_m3_1 \(.*?^ends sky130_fd_pr__cap_mim_m3_1\s*$',text,re.M|re.S)
print(m.group(0) if m else 'not inlined')
PY
