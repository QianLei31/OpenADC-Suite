"""Read an existing small run and export its last complete charge-transfer cycle."""
from pathlib import Path
import json
import sys
import numpy as np
from debug_int1 import HERE, read_psf, falling, CS, CI

for tag in sys.argv[1:]:
    out=HERE/'results'/tag
    st=json.loads((out/'status.json').read_text())
    run=Path(st['run'])
    d=read_psf(next((run/'psf').glob('tran*.tran')))
    t=d['time']
    tf=falling(t,d['p1'])
    te=falling(t,d['p2'])
    tf=tf[(tf>1.2e-6)&(tf<te[-1])][-1]
    end=te[te>tf][0]
    # Keep the native adaptive time grid: resampling can hide sub-ns peaks.
    tt=t[(t>=tf-5e-9)&(t<=end+4e-9)]
    v=lambda n:np.interp(tt,t,d[n])
    q=CS/7*sum(v('XI1.sp')-v('XI1.bp%d'%k)-v('XI1.sn')+v('XI1.bn%d'%k) for k in range(1,8))
    qc=CI*(v('XI1.ap')-v('on')-v('XI1.an')+v('op'))
    columns={'after_p1fall_ns':(tt-tf)*1e9,'p1_V':v('p1'),'p1l_V':v('p1l'),'reset_V':v('XI1.reset'),
             'p2_V':v('p2'),'pdac_V':v('pdac') if 'pdac' in d else v('p2'),
             'pint_V':v('pint') if 'pint' in d else v('p2'),
             'ap_minus_an_mV':(v('XI1.ap')-v('XI1.an'))*1e3,
             'input_cm_V':(v('XI1.ap')+v('XI1.an'))/2,'output_diff_V':v('op')-v('on'),
             'Qs_diff_fC':q*1e15,'Qci_diff_fC':qc*1e15,'top_diff_mV':(v('XI1.sp')-v('XI1.sn'))*1e3,
             'bp1_V':v('XI1.bp1'),'bn1_V':v('XI1.bn1'),'bp7_V':v('XI1.bp7'),'bn7_V':v('XI1.bn7')}
    np.savetxt(str(out/'cycle_trace.csv'),np.array(list(columns.values())).T,delimiter=',',header=','.join(columns),comments='')
    for ns in [-1,8,25,30,40,60,80,95,102]:
        i=int(np.argmin(np.abs(columns['after_p1fall_ns']-ns)))
        print(tag, 't=%5.1f ns'%columns['after_p1fall_ns'][i],
              'vd=%+.6f mV'%columns['ap_minus_an_mV'][i],
              'cm=%.5f V'%columns['input_cm_V'][i],
              'x=%+.6f V'%columns['output_diff_V'][i],
              'Qs=%+.4f fC'%columns['Qs_diff_fC'][i])
