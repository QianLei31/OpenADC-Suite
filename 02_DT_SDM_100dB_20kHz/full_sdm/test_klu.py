"""Compare KLU against the saved Sparse run without changing circuit/tolerances."""
import json
import numpy as np
import run_sdm as r
r.DUT=r.ROOT/'sdm3_fast.spi'
old=r.ROOT/'results/fast_full_tt_32_b4ec9d4d27'
deck=(old/'bench.spi').read_text().replace((old/'dut_snapshot.spi').as_posix(),r.DUT.as_posix())
deck=deck.replace('.options reltol=', '.options klu reltol=')
deck=deck.replace('quit\n','rusage all\nquit\n')
folder,log,secs=r.run('klu_equivalence_32',deck,timeout=1800)
a=np.loadtxt(old/'full.dat',skiprows=1);b=np.loadtxt(folder/'full.dat',skiprows=1)
times=np.loadtxt(old/'samples.csv',delimiter=',')[:,0]
sa=np.array([np.interp(times,a[:,0],a[:,j]) for j in range(1,22)]).T
sb=np.array([np.interp(times,b[:,0],b[:,j]) for j in range(1,22)]).T
qa=np.sum(sa[:,6:13]>.9,axis=1);qb=np.sum(sb[:,6:13]>.9,axis=1)
result={'seconds':secs,'decoded_codes_equal':bool(np.array_equal(qa,qb)),
 'max_state_difference_V':float(np.max(abs(sa[:,:3]-sb[:,:3]))),
 'max_CM_difference_V':float(np.max(abs(sa[:,3:6]-sb[:,3:6]))),
 'result_folder':str(folder),'old_seconds':json.loads((old/'run_metadata.json').read_text())['elapsed_s']}
(folder/'metrics.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
