import json
import numpy as np
import run_ota as r

def switched(dut=r.DUT,out='results',corner='tt',supply=1.8,temp=27,iref=50e-6,step=.384,smooth=False,resistive_bias=False):
    ts=1/5.12e6; start=1e-6; duration=start+40*ts
    # Sampled error alternates +/-0.324 Vdiff. This tests the amplifier and
    # SC phases without implying a complete sigma-delta feedback loop.
    inp=step/(r.CS/r.CI)
    points=[(0,inp)]
    for n in range(1,41):
        t=start+n*ts-20e-9
        points.extend([(t,inp*(-1)**(n-1)),(t+1e-9,inp*(-1)**n)])
    pwl=' '.join(f'{t:.12g} {v:.12g}' for t,v in points)
    deck=r.preamble(corner,supply,temp,dut,iref)+f'''
VERR err vss PWL({pwl})
EIP srcp vocm err vss -0.5
EIN srcn vocm err vss 0.5
VPH1 ph1 vss PULSE(0 1.8 {start:.12g} 200p 200p 85n {ts:.12g})
VPH2 ph2 vss PULSE(0 1.8 {start+95e-9:.12g} 200p 200p 85n {ts:.12g})
.model swphase SW(Ron=10 Roff=1e12 Vt=0.9 Vh=0.05)
CSP sp bp {{cs}}
CSN sn bn {{cs}}
SSP bp srcp ph1 vss swphase
SSN bn srcn ph1 vss swphase
SRP sp vocm ph1 vss swphase
SRN sn vocm ph1 vss swphase
STP sp vinp ph2 vss swphase
STN sn vinn ph2 vss swphase
SDP bp vocm ph2 vss swphase
SDN bn vocm ph2 vss swphase
CFP outn vinp {{ci}}
CFN outp vinn {{ci}}
CPP vinp vss {{cp}}
CPN vinn vss {{cp}}
LBP vocm vinp 1G
LBN vocm vinn 1G
XOTA vss iref vdd vinn vinp vocm outn outp ota_stage1
CLP outp vss {{cl}}
CLN outn vss {{cl}}
.control
set noaskquit
set wr_singlescale
set wr_vecnames
set numdgt=12
tran 200p {duration:.12g} 0 300p
let diff=v(outp)-v(outn)
let cm=(v(outp)+v(outn))/2
let virtual_diff=v(vinp)-v(vinn)
let power_w=-(v(vdd)-v(vss))*i(vdd)
wrdata switched.dat diff cm virtual_diff v(ph1) v(ph2) power_w
quit
.endc
.end
'''
    if resistive_bias:
        deck=deck.replace('LBP vocm vinp 1G','RBP vocm vinp 100G noisy=0').replace('LBN vocm vinn 1G','RBN vocm vinn 100G noisy=0')
    if smooth:
        # Passive smooth conductance, same 10 ohm / 1e12 ohm asymptotes.
        # Avoid an instantaneous conductance discontinuity at clock threshold.
        import re
        deck=re.sub(r'^S(\w+) (\S+) (\S+) (ph[12]) vss swphase$',
                    lambda m:f'B{m[1]} {m[2]} {m[3]} I=V({m[2]},{m[3]})*(1e-12+0.05*(1+tanh((V({m[4]})-0.9)/0.08)))',
                    deck,flags=re.M)
    folder,log,seconds=r.run_deck(f'sc_{corner}_{supply:.2f}_{temp:+d}',deck,out,timeout=45)
    data=np.loadtxt(folder/'switched.dat',skiprows=1)
    sampleTimes=start+np.arange(40)*ts+179e-9
    values=np.interp(sampleTimes,data[:,0],data[:,1]);cms=np.interp(sampleTimes,data[:,0],data[:,2])
    last=values[-20:];high=last[::2];low=last[1::2]
    power_sel=(data[:,0]>=start+20*ts)&(data[:,0]<=start+40*ts)
    average_power=np.trapz(data[power_sel,6],data[power_sel,0])/(data[power_sel,0][-1]-data[power_sel,0][0])
    result={'corner':corner,'supply_V':supply,'temperature_C':temp,'iref_uA':iref*1e6,'ideal_switch_Ron_ohm':10,
      'resistive_bias_fixture':resistive_bias,'active_average_power_mW':float(average_power*1e3),
      'smooth_switch':smooth,'commanded_increment_V':step,'high_mean_V':float(high.mean()),'low_mean_V':float(low.mean()),
      'sampled_swing_V':float(high.mean()-low.mean()),
      'swing_error_percent':float((high.mean()-low.mean()-step)/step*100),
      'sampled_cm_max_error_mV':float(np.max(abs(cms-.9))*1e3),
      'peak_diff_V':float(np.max(abs(data[:,1]))),'seconds':seconds}
    (folder/'metrics.json').write_text(json.dumps(result,indent=2));return result

if __name__=='__main__':
    for tag in ['fastcas_current4','selected_c10']:
        print(tag,flush=True)
        try:print(json.dumps(switched(r.ROOT/'candidates'/f'{tag}.spi','explore/'+tag)),flush=True)
        except Exception as e:print(str(e),flush=True)
