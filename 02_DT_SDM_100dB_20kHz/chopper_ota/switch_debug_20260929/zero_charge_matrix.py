"""Six-cycle isolated tests with u = DAC value: the ideal transferred charge is zero."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
cases=[]
for code in range(1,7):
    cases.append(('z_real_c%d'%code,code,[]))
for kind,extra in [('linear',['--ota','linear']),('intlin',['--ideal','integrate','--ron','200']),('early',['--dac-advance','8e-9'])]:
    for code in [4,6]: cases.append(('z_%s_c%d'%(kind,code),code,extra))

def run(case):
    tag,code,extra=case
    cmd=[sys.executable,str(HERE/'debug_int1.py'),'--tag',tag,'--u','%.15g'%((2*code-7)*.8/7),'--code',str(code),'--cycles','6','--reset-each']+extra
    with (HERE/(tag+'.log')).open('w') as f:
        rc=subprocess.call(cmd,stdout=f,stderr=subprocess.STDOUT)
    print(tag,rc,flush=True)

with ThreadPoolExecutor(max_workers=3) as pool:
    list(pool.map(run,cases))
