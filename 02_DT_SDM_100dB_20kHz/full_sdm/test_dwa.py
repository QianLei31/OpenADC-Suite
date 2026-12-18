import json
import numpy as np
import run_sdm as r
r.DUT=r.ROOT/'sdm3_fast.spi'
T=1/r.CFG['fs_Hz']; codes=[0,1,7,2,4,3,6,5,1,1,1,7,0,4,6,2]
def src(name,values):
    pts=[(0,0)]
    for i,value in enumerate(values):pts.extend([(i*T+55e-9,pts[-1][1]),(i*T+56e-9,1.8*value)])
    return f'V{name} {name} 0 PWL('+ ' '.join(f'{t:.12g} {v:g}' for t,v in pts)+')\n'
deck=r.head()+f'VCLK clk 0 PULSE(0 1.8 20n 500p 500p {T/2-500e-12:.12g} {T:.12g})\nXIB clk clkb vdd 0 inv\nVRST rst 0 PWL(0 1.8 10n 1.8 11n 0)\n'
for i in range(3):deck+=src(f'b{i}',[(k>>i)&1 for k in codes])
for j in range(1,8):deck+=src(f'q{j}',[int(k>=j) for k in codes])
out=' '.join(f'd{j} db{j}' for j in range(1,8))
q=' '.join(f'q{j}' for j in range(1,8))
deck+=f'XD vdd 0 clk clkb rst b2 b1 b0 {q} {out} dwa7\n'
vectors=' '.join(f'v(d{j}) v(db{j})' for j in range(1,8))
deck+=f'.control\nset num_threads=1\nset wr_singlescale\nset wr_vecnames\nset numdgt=12\ntran 500p {len(codes)*T:.12g} 0 2n\nwrdata dwa.dat v(xd.p0) v(xd.p1) v(xd.p2) {vectors}\nquit\n.endc\n.end\n'
folder,_,secs=r.run('dwa',deck)
d=np.loadtxt(folder/'dwa.dat',skiprows=1);ptr=0;checks=[]
for i,code in enumerate(codes):
    if i:ptr=(ptr+codes[i-1])%7
    v=np.array([np.interp(i*T+140e-9,d[:,0],d[:,j]) for j in range(1,d.shape[1])])
    actualptr=int(sum((v[:3]>.9)*[1,2,4]));active=v[3::2]>.9
    expected=np.roll(np.arange(7)<code,ptr)
    ok=bool(actualptr==ptr and np.array_equal(active,expected) and np.all(active!=(v[4::2]>.9)))
    checks.append({'code':code,'expected_pointer':ptr,'actual_pointer':actualptr,'units':active.astype(int).tolist(),'passed':ok})
result={'all_passed':all(c['passed'] for c in checks),'seconds':secs,'checks':checks}
(folder/'metrics.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2));assert result['all_passed']
