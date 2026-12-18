"""Native PDK wrapper versus shared BSIM deck, changed comparator geometry."""
import re,json
import numpy as np
import run_sdm as r
candidates=[]
for p in (r.ROOT/'results').glob('fast_loaded_quantizer_*/metrics.json'):
    m=json.loads(p.read_text())
    if m.get('corner')=='tt' and m.get('all_passed'):candidates.append(p.parent)
assert candidates,'Run the revised TT loaded-quantizer test first.'
source=candidates[-1];template=(source/'bench.spi').read_text()
template=re.sub(r'tran 500p [^\n]+','tran 500p 2.34375u 0 2n',template)
curves=[];folders=[]
for fast in [False,True]:
    r.DUT=r.ROOT/('sdm3_fast.spi' if fast else 'sdm3.spi')
    deck=template.replace((source/'dut_snapshot.spi').as_posix(),r.DUT.as_posix())
    f,_,secs=r.run('quantizer_model_equivalence',deck,timeout=600)
    curves.append(np.loadtxt(f/'loaded_quantizer.dat',skiprows=1));folders.append(str(f));print(fast,secs,flush=True)
T=1/r.CFG['fs_Hz'];at=np.arange(3)*4*T+3*T+120e-9
v=[np.array([np.interp(at,d[:,0],d[:,k]) for k in range(1,16)]).T for d in curves]
error=float(np.max(abs(v[0][:,1:3]-v[1][:,1:3])))
codes=[np.sum(a[:,4:11]>.9,axis=1) for a in v]
result={'max_sum_node_difference_V':error,'codes_equal':bool(np.array_equal(codes[0],codes[1])),
 'passed':error<1e-4 and bool(np.array_equal(codes[0],codes[1])),'test_folders':folders}
(r.ROOT/'results/quantizer_model_equivalence.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2));assert result['passed']
