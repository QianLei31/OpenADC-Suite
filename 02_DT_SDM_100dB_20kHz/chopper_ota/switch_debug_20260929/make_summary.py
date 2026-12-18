"""Summarise small-module experiments without converting their errors to SNDR."""
import csv,json
from pathlib import Path

HERE=Path(__file__).resolve().parent
data=json.loads((HERE/'small_results.json').read_text(encoding='utf-8-sig'))
rows=[]
for tag,item in sorted(data.items()):
    st=item.get('status.json',{});a=st.get('args',{});q=st.get('summary',{})
    coef=q.get('held_linear_fit_coefficients',[None])
    rows.append(dict(tag=tag,status=st.get('status'),cycles=a.get('cycles'),ota=a.get('ota'),
        reset_each=a.get('reset_each',False),replay=a.get('replay'),phase_profile=a.get('phase_profile'),
        real_chop=a.get('real_chop',False),int_scale=a.get('int_scale',1),int_series_ohm=a.get('int_series',0),
        dac_advance_ns=a.get('dac_advance',0)*1e9,int_delay_ns=a.get('int_delay',0)*1e9,
        staged_extra_delay_ns=a.get('boost_delay',0)*1e9,reltol=a.get('reltol'),maxstep_ps=a.get('maxstep',0)*1e12,
        elapsed_s=st.get('elapsed_s'),end_p2_error_uV=q.get('increment_error_uV'),
        held_residual_rms_uV=q.get('held_residual_rms_uV'),held_residual_peak_uV=q.get('held_residual_peak_uV'),
        held_step_gain=coef[0],run=st.get('run')))
with (HERE/'run_summary.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
summary=dict(records=len(rows),statuses={s:sum(r['status']==s for r in rows) for s in sorted(set(r['status'] for r in rows))},
             max_cycles=max(r['cycles'] for r in rows),max_stop_us=max(1.05+r['cycles']/5.12 for r in rows),
             largest_wall_s=max(r.get('elapsed_s') or 0 for r in rows),
             note='All transient circuits instantiate only int1 plus test sources/clock support. Residuals are first-stage output errors, not in-band noise or ADC SNDR.')
(HERE/'experiment_summary.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2))
for r in rows:
    if r['tag'].startswith(('v3c_','export')):
        print(r['tag'],r['status'],'RMS_uV',r['held_residual_rms_uV'],'gain',r['held_step_gain'])
