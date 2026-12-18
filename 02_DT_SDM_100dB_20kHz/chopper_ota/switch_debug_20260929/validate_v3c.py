"""32-cycle checks with measured v3c phase timing and the real chopper divider."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess,sys
HERE=Path(__file__).resolve().parent
cases=[('v3c_base32',1,'1e-5','2e-10'),('v3c_tg4_32',4,'1e-5','2e-10'),
       ('v3c_base32_tol6',1,'1e-6','1e-10'),('v3c_tg4_32_tol6',4,'1e-6','1e-10')]
def run(case):
    tag,scale,tol,step=case
    cmd=[sys.executable,str(HERE/'debug_int1.py'),'--tag',tag,'--replay','replay_peak32.json','--cycles','32',
         '--int-scale',str(scale),'--phase-profile','phase_v3c.json','--real-chop','--reltol',tol,'--maxstep',step]
    with (HERE/(tag+'.log')).open('w') as f:rc=subprocess.call(cmd,stdout=f,stderr=subprocess.STDOUT)
    print(tag,rc,flush=True)
with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(run,cases))
