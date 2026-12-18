"""One command for the selected circuit's AC or noiseless hybrid checks."""
import argparse,sys,subprocess,json
import run_ota as r
p=argparse.ArgumentParser();p.add_argument('--mode',choices=['ac','hybrid'],default='ac');args=p.parse_args()
root=r.ROOT/'repaired';dut=root/'ota_stage1.spi'
r.CI=40e-12;r.CP=4e-12;r.CEFF=31.3e-12;r.BETA=40/148.5
if args.mode=='ac':
    print(json.dumps(r.ac_noise(dut=dut,out='repaired/rerun_ac',iref=10e-6),indent=2))
else:
    subprocess.run([sys.executable,str(r.ROOT/'test_hybrid_loop.py'),'--dut',str(dut),
                    '--iref','10','--n','4096','--bin','3','--maxstep','2e-9'],check=True)
