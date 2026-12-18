import json
import numpy as np
import run_ota as r

rows=[]
for corner,supply,temp in [('tt',1.8,27),('ss',1.62,125),('ff',1.98,-40)]:
    deck=r.preamble(corner,supply,temp)+f'''
VDIFF vid vss 0
EIP vinp vocm vid vss 0.5
EIN vinn vocm vid vss -0.5
XOTA vss iref vdd vinn vinp vocm outn outp ota_stage1
CLP outp vss {r.CEFF:.12g}
CLN outn vss {r.CEFF:.12g}
.control
set noaskquit
set wr_singlescale
set wr_vecnames
set numdgt=12
dc VDIFF -1m 1m 0.2u
let diff=v(outp)-v(outn)
let cm=(v(outp)+v(outn))/2
wrdata range.dat diff cm
quit
.endc
.end
'''
    folder,log,_=r.run_deck(f'range_{corner}_{supply:.2f}_{temp:+d}',deck,timeout=45)
    a=np.loadtxt(folder/'range.dat',skiprows=1);u,y,cm=a[:,0],a[:,1],a[:,2]
    gain=np.gradient(y,u);sel=abs(y)<=.45
    result={'corner':corner,'supply_V':supply,'temperature_C':temp,
        'requested_output_diff_range_V':[-.45,.45],
        'min_local_gain_dB_in_range':float(20*np.log10(np.min(gain[sel]))),
        'max_cm_error_in_range_mV':float(np.max(abs(cm[sel]-.9))*1e3),
        'range_covered':bool(np.min(y)<-.45 and np.max(y)>.45),
        'input_diff_for_pos0p45_mV':float(np.interp(.45,y,u)*1e3)}
    rows.append(result);print(json.dumps(result),flush=True)
    (folder/'metrics.json').write_text(json.dumps(result,indent=2))
(r.ROOT/'results/output_range.json').write_text(json.dumps(rows,indent=2))
