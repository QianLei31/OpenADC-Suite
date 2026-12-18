"""Nominal pulsed-charge tests of the actual three SC integrator cells."""
import json
import numpy as np
import run_sdm as r
r.DUT=r.ROOT/'sdm3_fast.spi';T=1/r.CFG['fs_Hz']
# Common phase circuit, three separate integrators, realistic approximate loads.
deck=r.head()+f'''
VCLK clk 0 PULSE(0 1.8 2n 500p 500p {T/2-500e-12:.12g} {T:.12g})
VRST rst 0 PWL(0 1.8 500n 1.8 501n 0)
XR rst rstb vdd 0 invbuf
XPH vdd 0 clk rst p1 p1b ps psb pq pqb p2 p2b p1l p1lb phases
CQ pq 0 1p
'''
for stage,bias,load in [(1,35,3),(2,3,1),(3,1.5,.15)]:
    base=-.8/7 if stage==1 else 0
    # A one-clock +50mV pulse then -50mV pulse, sampled in phi1.
    points=[(0,base),(16*T,base),(16*T+1e-9,base+.05),
       (17*T,base+.05),(17*T+1e-9,base),(24*T,base),
       (24*T+1e-9,base-.05),(25*T,base-.05),(25*T+1e-9,base)]
    pwl=' '.join(f'{t:.12g} {v:.12g}' for t,v in points)
    deck+=f'VU{stage} u{stage} 0 PWL({pwl})\nEP{stage} ip{stage} vcm u{stage} 0 .5\nEN{stage} im{stage} vcm u{stage} 0 -.5\n'
    deck+=f'IREF{stage} vdd ref{stage} {bias}u\n'
    qp=' '.join('vdd 0' if k<=3 else '0 vdd' for k in range(1,8))
    if stage==1:ports=f'vdd 0 vcm vp vn ip1 im1 ref1 p1 p1b p1l p1lb p2 p2b rst rstb {qp} op1 on1'
    else:ports=f'vdd 0 vcm ip{stage} im{stage} ref{stage} p1 p1b p1l p1lb p2 p2b rst rstb op{stage} on{stage}'
    deck+=f'XI{stage} {ports} int{stage}\nCLP{stage} op{stage} 0 {load}p\nCLN{stage} on{stage} 0 {load}p\n'
deck+='.control\nset num_threads=1\nset wr_singlescale\nset wr_vecnames\nset numdgt=12\n'
deck+=f'tran 500p {32*T:.12g} 0 2n\n'
for j in range(1,4):deck+=f'let x{j}=v(op{j})-v(on{j})\n'
deck+='wrdata steps.dat v(u1) v(u2) v(u3) x1 x2 x3 v(p1) v(p2)\nquit\n.endc\n.end\n'
folder,_,secs=r.run('integrator_pulses',deck,timeout=900)
d=np.loadtxt(folder/'steps.dat',skiprows=1);t=d[:,0]
results=[]
for stage,coeff in enumerate(r.CFG['integrator_coefficients'],1):
    v=d[:,3+stage]
    before=np.interp(16*T+85e-9,t,v);after=np.interp(17*T+85e-9,t,v)
    after2=np.interp(18*T+85e-9,t,v)
    before_neg=np.interp(24*T+85e-9,t,v);after_neg=np.interp(25*T+85e-9,t,v)
    results.append({'stage':stage,'ideal_increment_V':.05*coeff,'positive_increment_V':float(after-before),
      'negative_increment_V':float(after_neg-before_neg),'positive_increment_ratio':float((after-before)/(.05*coeff)),
      'following_zero_input_cycle_drift_V':float(after2-after),'peak_state_V':float(max(abs(v)))})
result={'scope':'TT; actual MOS SC cells; independent input pulses; output loads 3/1/0.15pF approximate downstream loads, not full-loop data',
 'integrators':results,'elapsed_s':secs}
(folder/'metrics.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
