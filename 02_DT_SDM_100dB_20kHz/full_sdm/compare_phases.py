import argparse,json
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('design',type=Path);args=p.parse_args();design=args.design.resolve()
old=np.loadtxt(ROOT/'results/fast_extended_320_20000Hz_klu_t4_c2be52c516/full.dat',skiprows=1,usecols=[0,17,19,20])
folder=next((design/'results').glob('fast_extended_320*'))
complete=(folder/'full.dat').exists()
new=np.loadtxt(folder/('full.dat' if complete else 'checkpoint.dat'),skiprows=1,usecols=[0,17,19,20] if complete else [0,26,25,10])
def measure(d):
    t=d[:,0];rise=[];fall=[]
    for j in [1,2,3]:
        rise.append(t[np.flatnonzero((d[:-1,j]<.9)&(d[1:,j]>=.9))+1])
        fall.append(t[np.flatnonzero((d[:-1,j]>=.9)&(d[1:,j]<.9))+1])
    width=[];window=[]
    for r in rise[2]:
        ends=fall[2][fall[2]>r];qs=rise[1][rise[1]<r]
        if r>3e-6 and len(ends) and len(qs):width.append((ends[0]-r)*1e9);window.append((r-qs[-1])*1e9)
    return {'mean_integration_high_ns':float(np.mean(width)),'mean_quantize_to_integrate_ns':float(np.mean(window)),
        'overlap':bool(np.any((d[:,1]>.9)&(d[:,3]>.9)))}
m={'before':measure(old),'after':measure(new),'complete_after_record':complete,'scope':'Full-circuit measured clock edges, TT.'}
(design/'phase_comparison.json').write_text(json.dumps(m,indent=2));print(json.dumps(m,indent=2))
