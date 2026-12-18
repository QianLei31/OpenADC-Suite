"""Six-cycle syntax/behavior smoke test of the exported first-stage candidate."""
import argparse,json,shutil,subprocess,time
from pathlib import Path
from debug_int1 import HERE,SCRATCH,SPECTRE,make_testbench,analyse

source=HERE/'results/v3c_tg4_32/status.json'
a=argparse.Namespace(**json.loads(source.read_text())['args'])
for k,v in dict(tag='export_tg4_smoke',cycles=6,u=.6,code=6,replay=None,real_chop=False,
                chop=False,phase_profile=None,int_scale=1).items():setattr(a,k,v)
run=SCRATCH/a.tag;out=HERE/'results'/a.tag
run.mkdir(parents=True,exist_ok=False);out.mkdir(parents=True,exist_ok=False)
tb=make_testbench(a).replace(' op on chp chpb pdac pint pintb pboost pboostb) int1_full',' op on chp chpb) int1_full')
tb=tb.replace('include "models.scs"','include "models.scs"\nahdl_include "$PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/ideal_full/va/phase_gen.va"')
(run/'input.scs').write_text(tb)
shutil.copyfile(str(HERE/'int1_tg4_candidate.scs'),str(run/'models.scs'))
start=time.time()
with (run/'console.log').open('w') as f:
    rc=subprocess.call([SPECTRE,'-64','input.scs','+aps','+mt=2','-format','psfascii','-raw','psf','+log','spectre.log'],cwd=str(run),stdout=f,stderr=subprocess.STDOUT,timeout=90)
assert rc==0, 'Exported candidate failed; see '+str(run/'spectre.log')
_,summary=analyse(run,a)
state=dict(status='analysed',args=vars(a),run=str(run),elapsed_s=time.time()-start,summary=summary,
           scope='Exported candidate has four real TG cells at XIP/XIN; int_scale argument=1 because scaling is embedded in the exported file.')
(out/'status.json').write_text(json.dumps(state,indent=2))
for n in ['input.scs','models.scs','spectre.log','measurements.json','cycles.csv']:shutil.copyfile(str(run/n),str(out/n))
print(json.dumps(state,indent=2))
