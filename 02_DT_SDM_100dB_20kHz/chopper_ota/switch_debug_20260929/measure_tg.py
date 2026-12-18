"""Small-signal Ron of the existing N16/P32 SKY130 transmission gate."""
import json
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'opt'))
import ota_ng
deck='* Existing transmission gate DC conductance\n'+ota_ng.LIB+'\n'
deck += 'VDD vdd 0 1.8\nVEN en 0 1.8\nVENB enb 0 0\nVBIAS b 0 0.9\nVTEST a b 1m\n'
deck += ota_ng.mos('XN','a','en','b','0','n',16,.15,2)+'\n'
deck += ota_ng.mos('XP','a','enb','b','vdd','p',32,.15,4)+'\n'
deck += '.control\nset wr_singlescale\nset wr_vecnames\ndc VBIAS 0.4 1.4 .01\nlet ron=abs(0.001/i(VTEST))\nwrdata dc.dat ron\n.endc\n.end\n'
log,files=ota_ng._run(deck)
a=ota_ng._table(files['dc.dat'])
np.savetxt(HERE/'tg_ron.csv',a,delimiter=',',header='common_mode_V,Ron_ohm',comments='')
out={str(v):float(np.interp(v,a[:,0],a[:,1])) for v in [.5,.8,.9,1.0,1.3]}
(HERE/'tg_ron_summary.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out,indent=2))
