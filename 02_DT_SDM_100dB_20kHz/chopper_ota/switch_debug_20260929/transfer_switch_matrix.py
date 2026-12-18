"""Six-cycle transfer-gate checks; original OTA, references and timing retained."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess,sys
HERE=Path(__file__).resolve().parent
cases=[]
for kind,extra in [('ron410',['--ideal','integrate','--ron','410']),('tg2',['--int-scale','2']),('tg4',['--int-scale','4'])]:
    for code in [4,6]: cases.append(('z_%s_c%d'%(kind,code),code,extra))
for code in [4,6]:
    cases.append(('z_precise_c%d'%code,code,['--reltol','1e-6','--maxstep','1e-10']))

def run(case):
    tag,code,extra=case
    cmd=[sys.executable,str(HERE/'debug_int1.py'),'--tag',tag,'--u','%.15g'%((2*code-7)*.8/7),'--code',str(code),'--cycles','6','--reset-each']+extra
    with (HERE/(tag+'.log')).open('w') as f: rc=subprocess.call(cmd,stdout=f,stderr=subprocess.STDOUT)
    print(tag,rc,flush=True)
with ThreadPoolExecutor(max_workers=3) as pool: list(pool.map(run,cases))
