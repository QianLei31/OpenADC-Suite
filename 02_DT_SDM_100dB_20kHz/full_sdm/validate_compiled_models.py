import json
import numpy as np
import run_sdm as r

curves=[];ops=[]
for fast in [False,True]:
    r.DUT=r.ROOT/('sdm3_fast.spi' if fast else 'sdm3.spi')
    deck=r.head()+f'''
IREF vdd iref {r.CFG['IREF_uA'][0]}u
VINP vinp 0 DC .9 AC .5
VINN vinn 0 DC .9 AC -.5
XOTA 0 iref vdd vinn vinp vcm on op ota1
CLP op 0 17p
CLN on 0 17p
.control
set num_threads=1
set wr_singlescale
set wr_vecnames
set numdgt=15
op
wrdata op.dat v(op) v(on) v(iref) i(VDD)
ac dec 50 10 1G
let ad=v(op)-v(on)
let ar=real(ad)
let ai=imag(ad)
wrdata ac.dat ar ai
quit
.endc
.end
'''
    folder,_,secs=r.run('equivalence_ota',deck)
    curves.append(np.loadtxt(folder/'ac.dat',skiprows=1));ops.append(np.loadtxt(folder/'op.dat',skiprows=1))
    print('fast',fast,'seconds',secs,flush=True)
assert np.allclose(curves[0][:,0],curves[1][:,0])
g0=curves[0][:,1]+1j*curves[0][:,2];g1=curves[1][:,1]+1j*curves[1][:,2]
err=float(np.max(abs(g1-g0)/np.maximum(abs(g0),1e-20)))
operr=float(np.max(abs(ops[0]-ops[1])))
result={'maximum_relative_AC_error':err,'maximum_absolute_OP_difference':operr,
        'passed':err<1e-6 and operr<1e-6}
(r.ROOT/'results/model_equivalence.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2));assert result['passed']
