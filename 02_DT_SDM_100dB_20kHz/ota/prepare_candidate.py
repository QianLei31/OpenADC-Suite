"""Seed an editable, provenance-tracked OTA from the local reference design."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent
SOURCE = Path('E:/Qoder_proj/analog-design-bench/tasks/sky130-telescopic-cascode-ota-pvt-fix/solution/circuit.spi')
source = SOURCE.read_text(encoding='utf-8')
target = ROOT / 'ota_stage1.spi'
if target.exists():
    raise SystemExit('Candidate already exists; refusing to overwrite edits.')
text = source.replace('telescopic_cascode_ota', 'ota_stage1')
header = ('* SDM first-integrator OTA candidate, SKY130 continuous model.\n'
          '* Adapted from local Analog Design Bench telescopic-cascode reference.\n'
          '* See provenance.json; original benchmark content is CC BY-NC 4.0.\n'
          '* Geometry numbers in um; no models or external stimuli in DUT.\n')
target.write_text(header + text, encoding='utf-8')
(ROOT / 'provenance.json').write_text(json.dumps({
    'source': str(SOURCE), 'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
    'model_library': 'E:/Qoder_proj/sky130_pdk/sky130/continuous/sky130.lib.spice',
    'simulator_url': 'https://downloads.sourceforge.net/project/ngspice/ng-spice-rework/old-releases/46/ngspice-46_64.7z',
    'source_license': 'CC BY-NC 4.0 (benchmark content; see original repository LICENSES)',
}, indent=2), encoding='utf-8')
print(target)
