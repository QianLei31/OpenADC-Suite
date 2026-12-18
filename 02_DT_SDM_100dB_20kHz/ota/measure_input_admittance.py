import json
import numpy as np
import run_ota as r

deck=r.preamble()+'''
VDIFF vid vss DC 0 AC 1
EIP vinp vocm vid vss 0.5
EIN vinn vocm vid vss -0.5
VOP outp vss 0.8999640957072
VON outn vss 0.8999640957072
XOTA vss iref vdd vinn vinp vocm outn outp ota_stage1
.control
set noaskquit
set wr_singlescale
set wr_vecnames
set numdgt=12
ac dec 80 100 1G
let yin_real=real(-i(EIP))
let yin_imag=imag(-i(EIP))
wrdata input_admittance.dat yin_real yin_imag
quit
.endc
.end
'''
folder,_,_=r.run_deck('input_admittance',deck,out='results/sampled_noise')
a=np.loadtxt(folder/'input_admittance.dat',skiprows=1)
c=2*a[:,2]/(2*np.pi*a[:,0])
summary={'definition':'per-side differential effective input C, outputs AC clamped; no extracted layout',
    'input_C_pF_per_side_at100kHz':float(np.interp(1e5,a[:,0],c)*1e12),
    'input_C_pF_per_side_at1MHz':float(np.interp(1e6,a[:,0],c)*1e12),
    'input_C_pF_per_side_at10MHz':float(np.interp(1e7,a[:,0],c)*1e12)}
(folder.parent/'input_capacitance.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2))
