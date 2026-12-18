"""Actual transistor first SC integrator in a closed 3-bit CIFF loop.

Remaining two integrators, summation, quantizer and DAC are explicit ideal
behavioral testbench fixtures. No intrinsic transient noise is implied.
"""
from pathlib import Path
import argparse,json
import numpy as np
from scipy.io import loadmat
import run_ota as r

parser=argparse.ArgumentParser();parser.add_argument('--dut',default='ideal')
parser.add_argument('--iref',type=float,default=15);parser.add_argument('--n',type=int,default=4096)
parser.add_argument('--bin',type=int,default=3);parser.add_argument('--maxstep',type=float,default=1e-9)
parser.add_argument('--warmup',type=int,default=512)
parser.add_argument('--cp-pf',type=float,default=4)
parser.add_argument('--corner',default='tt');parser.add_argument('--supply',type=float,default=1.8)
parser.add_argument('--temperature',type=int,default=27)
args=parser.parse_args()
cfg=loadmat(r.ROOT.parent/'matlab/results/lowpower/lowpower_model.mat',squeeze_me=True,struct_as_record=False)['r']
M=cfg.ABCD;a=M[3,:3];c2=M[1,0];c3=M[2,1]
r.CI=40e-12;r.CP=args.cp_pf*1e-12
r.CEFF=r.CL+r.CI*(r.CS+r.CP)/(r.CI+r.CS+r.CP);r.BETA=r.CI/(r.CI+r.CS+r.CP)
fs=5.12e6;ts=1/fs;N=args.n;warm=args.warmup;clock_start=2e-6;fin=args.bin*fs/N
# Read the HELD decision after phi1 closes (85.4 ns), before phi2 (95 ns).
# Sampling while transparent can record a code different from the DAC code.
sample_start=clock_start+warm*ts+93e-9;stop=sample_start+(N-1)*ts
tag='ideal' if args.dut=='ideal' else Path(args.dut).stem
head=r.preamble(dut=r.DUT if args.dut=='ideal' else args.dut,iref=args.iref*1e-6,
                corner=args.corner,supply=args.supply,temp=args.temperature)
if args.dut=='ideal':
    head='\n'.join(l for l in head.splitlines() if not l.startswith('IREF'))+'\n'
    ota='EOP outp vocm vinp vinn 100000\nEON outn vocm vinp vinn -100000'
else:ota='XOTA vss iref vdd vinn vinp vocm outn outp ota_stage1'
deck=head+f'''
VU u vss SIN(0 0.4 {fin:.12g})
EIP srcp vocm u vss -0.5
EIN srcn vocm u vss 0.5
EDP dacp vocm qhold vss -0.5
EDN dacn vocm qhold vss 0.5
VPH1 ph1 vss PULSE(0 1.8 {clock_start:.12g} 200p 200p 85n {ts:.12g})
VPH2 ph2 vss PULSE(0 1.8 {clock_start+95e-9:.12g} 200p 200p 85n {ts:.12g})
VPHQ phq vss PULSE(0 1.8 {clock_start+88e-9:.12g} 200p 200p 3n {ts:.12g})
.model swphase SW(Ron=10 Roff=1e12 Vt=0.9 Vh=0.05)
CSP sp bp {{cs}}
CSN sn bn {{cs}}
SSP bp srcp ph1 vss swphase
SSN bn srcn ph1 vss swphase
SRP sp vocm ph1 vss swphase
SRN sn vocm ph1 vss swphase
STP sp vinp ph2 vss swphase
STN sn vinn ph2 vss swphase
SDP bp dacp ph2 vss swphase
SDN bn dacn ph2 vss swphase
CFP outn vinp {{ci}}
CFN outp vinn {{ci}}
CPP vinp vss {{cp}}
CPN vinn vss {{cp}}
RBP vocm vinp 100G noisy=0
RBN vocm vinn 100G noisy=0
{ota}
CLP outp vss {{cl}}
CLN outn vss {{cl}}
* Ideal delayed states two and three, updated only in phi2.
BH1 bh1 vss V=V(outp,outn)
SH1 h1 bh1 ph1 vss swphase
CH1 h1 vss 1p
RH1 h1 vss 1T noisy=0
BH2 bh2 vss V=V(x2)
SH2 h2 bh2 ph1 vss swphase
CH2 h2 vss 1p
RH2 h2 vss 1T noisy=0
BH3 bh3 vss V=V(x3)
SH3 h3 bh3 ph1 vss swphase
CH3 h3 vss 1p
RH3 h3 vss 1T noisy=0
CX2 x2 vss 1p
RX2 x2 vss 1T noisy=0
CX3 x3 vss 1p
RX3 x3 vss 1T noisy=0
BI2 x2 vss I=-1p*{c2:.14g}*V(h1)*V(ph2)/1.8/85.2n
BI3 x3 vss I=-1p*{c3:.14g}*V(h2)*V(ph2)/1.8/85.2n
BSUM sum vss V=V(u)+{a[0]:.14g}*V(h1)+{a[1]:.14g}*V(h2)+{a[2]:.14g}*V(h3)
BQ qraw vss V=min(0.8,max(-0.8,(2*floor(V(sum)/(1.6/7))+1)*(0.8/7)))
SQ qhold qraw ph1 vss swphase
CQ qhold vss 1p
RQ qhold vss 1T noisy=0
.save v(qhold) v(outp) v(outn) v(x2) v(x3) v(sum) v(vdd) v(vss) i(VDD)
.control
set noaskquit
set wr_singlescale
set wr_vecnames
set numdgt=12
set num_threads=1
tran {ts:.12g} {stop:.12g} {sample_start:.12g} {args.maxstep:.12g}
let first=v(outp)-v(outn)
let power_w=-(v(vdd)-v(vss))*i(vdd)
meas tran avg_power AVG power_w
linearize v(qhold) first v(x2) v(x3) v(sum)
wrdata sampled.dat v(qhold) first v(x2) v(x3) v(sum)
quit
.endc
.end
'''
# Sample the direct input along with states, then evaluate/hold the quantizer
# in the nonoverlap interval. This removes a transparent-latch timing race.
deck=deck.replace('BSUM sum vss V=V(u)+',
    'BHU bhu vss V=V(u)\nSHU hu bhu ph1 vss swphase\nCHU hu vss 1p\nRHU hu vss 1T noisy=0\nBSUM sum vss V=V(hu)+')
deck=deck.replace('SQ qhold qraw ph1 vss swphase','SQ qhold qraw phq vss swphase')
point=f'{args.corner}_{args.supply:g}_{args.temperature:+d}_dt{args.maxstep:g}'
folder,log,secs=r.run_deck(f'{tag}_cp{args.cp_pf:g}_samplefirst_nt1_n{N}_{point}',deck,out='repair/hybrid',timeout=480)
data=np.loadtxt(folder/'sampled.dat',skiprows=1)
if len(data)<N-1:raise RuntimeError(f'Only {len(data)} samples, expected {N}')
# Respect actual generated count: truncate one extra point; do not pad data.
if len(data)!=N:raise RuntimeError(f'Expected exactly {N} samples, got {len(data)}')
q=data[:,1];w=.5-.5*np.cos(2*np.pi*np.arange(N)/N)
P=abs(np.fft.rfft(q*w))**2/(N*np.sum(w*w));P[1:-1]*=2
signal_bins=np.arange(args.bin-1,args.bin+2);band=np.arange(1,N//256+1)
nd_bins=np.setdiff1d(band,signal_bins)
sndr=10*np.log10(P[signal_bins].sum()/P[nd_bins].sum())
nearest=np.round((q+0.8)/(1.6/7))*(1.6/7)-0.8
result={'first_stage':tag,'N':N,'input_Hz':fin,'input_peak_V':.4,'Cp_pF_per_side':args.cp_pf,'SNDR_dB':float(sndr),
    'corner':args.corner,'supply_V':args.supply,'temperature_C':args.temperature,'maximum_timestep_s':args.maxstep,
    'state_peaks_V':np.max(abs(data[:,2:5]),axis=0).tolist(),
    'quantizer_input_peak_V':float(max(abs(data[:,5]))),
    'output_code_max_error_V':float(max(abs(q-nearest))),
    'average_first_OTA_power_mW':r.scalar(log,'avg_power')*1e3,'seconds':secs,
    'scope':'deterministic hybrid: transistor first OTA, ideal switches/other integrators/quantizer/DAC; excludes intrinsic noise'}
(folder/'metrics.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
