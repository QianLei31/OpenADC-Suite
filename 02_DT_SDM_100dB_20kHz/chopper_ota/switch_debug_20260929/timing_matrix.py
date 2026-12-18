"""Compare DAC-before-transfer timing without changing any transistor or bias."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess,sys
HERE=Path(__file__).resolve().parent
cases=[]
for delay in [4,8,12]:
    for code in [4,6]:
        cases.append(('z_delay%d_c%d'%(delay,code),code,(2*code-7)*.8/7,['--int-delay','%ge-9'%delay,'--reset-each']))
for code in [1,2,3,5]:
    cases.append(('z_early_c%d'%code,code,(2*code-7)*.8/7,['--dac-advance','8e-9','--reset-each']))
cases += [('r5_delay8',6,.6,['--int-delay','8e-9'])]
def run(case):
    tag,code,u,extra=case
    cmd=[sys.executable,str(HERE/'debug_int1.py'),'--tag',tag,'--u','%.15g'%u,'--code',str(code),'--cycles','6']+extra
    with (HERE/(tag+'.log')).open('w') as f:rc=subprocess.call(cmd,stdout=f,stderr=subprocess.STDOUT)
    print(tag,rc,flush=True)
with ThreadPoolExecutor(max_workers=3) as pool:list(pool.map(run,cases))
