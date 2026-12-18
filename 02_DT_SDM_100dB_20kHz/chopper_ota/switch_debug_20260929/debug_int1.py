"""Small first-integrator charge-transfer experiments; never runs a full DSM.

Uses a frozen copy of the existing SKY130 first integrator, explicit input/DAC
stimuli and the existing ideal phase generator. All variants receive identical
stimuli. Reports charge and settling errors, not ADC SNDR.
Python 3.6 / Spectre 21.1 on Typhoon.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
PROJECT = Path('$PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre')
SCRATCH = Path('/tmp/sim_work/dt_switch_debug_20260929')
SPECTRE = '/eda/cadence/SPECTRE211/tools/bin/spectre'
sys.path.insert(0, str(PROJECT / 'scripts'))
from psf_ascii import read_psf

TS = 1 / 5.12e6
CS, CI = 20e-12, 40e-12


def replace_group(body, names):
    pat = r'^((?:%s)\d* \([^)]*\)) tg\s*$' % '|'.join(names)
    body, n = re.subn(pat, r'\1 linear_switch', body, flags=re.M)
    assert n > 0
    return body


def make_model(a):
    source = (HERE / 'baseline_E1.scs').read_text()
    text = source[:source.index('subckt sdm3 ')]
    match = re.search(r'^subckt int1_full \(.*?^ends int1_full\s*$', text, re.M | re.S)
    body = match.group(0)
    body = body.replace(' op on chp chpb)', ' op on chp chpb pdac pint pintb pboost pboostb)')
    body = re.sub(r'^(XD[PN]\d+ \()p2 ', r'\1pdac ', body, flags=re.M)
    body = re.sub(r'^(XI[PN] \([^\n]+) p2 p2b ',r'\1 pint pintb ',body,flags=re.M)
    if a.reset_each:
        # Test fixture only: reset Ci during sampling to remove accumulated
        # output-state differences when characterising one charge transfer.
        body = body.replace('XRP (on ap rst rstb ', 'XRP (on ap reset resetb ')
        body = body.replace('XRN (op an rst rstb ', 'XRN (op an reset resetb ')
    if a.int_scale != 1:
        body,n = re.subn(r'^(XI[PN] \([^)]*\)) tg\s*$',r'\1 tg_integrate',body,flags=re.M)
        assert n == 2
        if a.boost_delay:
            body = re.sub(r'^(XI[PN] \([^\n]+) pint pintb vdd vss\) tg_integrate',
                          r'\1 pint pintb pboost pboostb vdd vss) tg_integrate',body,flags=re.M)
    if a.int_series:
        body = body.replace('XIP (sp ap ', 'XIP (sp aip ')
        body = body.replace('XIN (sn an ', 'XIN (sn ain ')
        body = body.replace('ends int1_full',
                            'RIP (aip ap) resistor r=%g\nRIN (ain an) resistor r=%g\nends int1_full'%(a.int_series,a.int_series))
    groups = {'sample': ['XSP', 'XSN'], 'dac': ['XVP', 'XVN', 'XNP', 'XNN'],
              'integrate': ['XIP', 'XIN'], 'clamp': ['XTP', 'XTN']}
    for group in a.ideal:
        body = replace_group(body, groups[group])
    if a.ideal_boot:
        body = re.sub(r'\) boot_switch\s*$', ') linear_boot', body, flags=re.M)
    if a.ota == 'ideal':
        body, n = re.subn(r'^XA \([^\n]+\) ota1_chop\s*$',
                         'EP (op vcm ap an) vcvs gain=5e4\nEN (on vcm an ap) vcvs gain=5e4\nRBIAS (iref vss) resistor r=10k', body, flags=re.M)
        assert n == 1
    elif a.ota == 'boost':
        # Diagnostic differential gm boost. Original MOS input capacitances,
        # CMFB and all transistor devices remain connected.
        body = body.replace('ends int1_full', 'GBOOST (on op ap an) vccs gm=0.03\nends int1_full')
    elif a.ota == 'linear':
        body = body.replace(') ota1_chop', ') ota_linear')
    text = text[:match.start()] + body + text[match.end():]
    text += '\nsubckt linear_switch (a b en enb vdd vss)\nXS (a b en) sw_ideal ron=%g\nends linear_switch\n' % a.ron
    text += 'subckt linear_boot (vdd vss enb vin vout)\nEINV (ctl 0 vdd enb) vcvs gain=1\nXS (vin vout ctl) sw_ideal ron=10\nends linear_boot\n'
    if a.int_scale != 1:
        # Parallel complete, correctly binned TG cells: real conductance and
        # all junction/overlap capacitances scale together.
        text += 'subckt tg_integrate (a b en enb %svdd vss)\n'%('late lateb ' if a.boost_delay else '')
        text += 'XP0 (a b en enb vdd vss) tg\n'
        text += '\n'.join('XP%d (a b %s vdd vss) tg'%(i,'late lateb' if a.boost_delay else 'en enb') for i in range(1,a.int_scale))
        text += '\nends tg_integrate\n'
    if a.ota == 'linear':
        p=json.loads((HERE/'linear_ota.json').read_text())
        text += ('subckt ota_linear (vss iref vdd vinn vinp vocm voutn voutp chp chpb)\n'
                 'ES (sense vss vinp vinn) vcvs gain=1\nRG (sense lag) resistor r=1000\n'
                 'CG (lag vss) capacitor c=%.12g\n'
                 'GP (vocm voutp lag vss) vccs gm=%.12g\nGN (voutn vocm lag vss) vccs gm=%.12g\n'
                 'VSHIFT (outcm vocm) vsource dc=-5m\n'
                 'RP (voutp outcm) resistor r=%.12g\nRN (voutn outcm) resistor r=%.12g\n'
                 'CP (voutp outcm) capacitor c=%.12g\nCN (voutn outcm) capacitor c=%.12g\n'
                 'CIP (vinp vocm) capacitor c=%.12g\nCIN (vinn vocm) capacitor c=%.12g\n'
                 'RBIAS (iref vss) resistor r=10k\nends ota_linear\n') % (
                 1/(2*np.pi*p['fp2_Hz']*1000),p['gm_S']/2,p['gm_S']/2,p['ro_ohm'],p['ro_ohm'],p['cout_F'],p['cout_F'],p['cin_per_input_F'],p['cin_per_input_F'])
    if a.real_chop:text += '\n'+(HERE/'chop_cells.scs').read_text()
    return text, hashlib.sha256(source.encode()).hexdigest()


def make_testbench(a):
    stop = 1.05e-6 + a.cycles * TS
    lines = ['simulator lang=spectre', 'include "models.scs"',
             'VDD (vdd 0) vsource dc=1.8', 'VCM (vcm 0) vsource dc=0.9',
             'VP (vp 0) vsource dc=1.3', 'VN (vn 0) vsource dc=0.5',
             'VIP (vip 0) vsource dc=%.12g' % (0.9 + a.u/2),
             'VIN (vin 0) vsource dc=%.12g' % (0.9 - a.u/2),
             'IREF (vdd iref) isource dc=17.5u',
             'VCLK (clk 0) vsource type=pulse val0=0 val1=1.8 delay=2n rise=500p fall=500p width=9.715625e-8 period=%.12g' % TS,
             # Release after the previous p2 start, before the next p1 start:
             # the first active operation must sample before integrating.
             'VRST (rst 0) vsource type=pwl wave=[0 1.8 940n 1.8 941n 0]',
             'XPH (clk rst p1 p1l p2 ps pq prs) phase_gen d_late=%.12g' % a.late]
    if a.dac_advance:
        lines += ['XPDAC (clk rst pd1 pd1l pdac pds pdq pdrs) phase_gen d_phase=%.12g d_late=%.12g' % (18e-9-a.dac_advance,a.late)]
    else:
        lines += ['EDAC (pdac 0 p2 0) vcvs gain=1']
    if a.int_delay:
        lines += ['XPINT (clk rst pi1 pi1l pint pis piq pirs) phase_gen d_phase=%.12g d_late=%.12g' % (18e-9+a.int_delay,a.late)]
    else:
        lines += ['EINT (pint 0 p2 0) vcvs gain=1']
    lines += ['EINTB (pintb 0 vdd pint) vcvs gain=1']
    if a.boost_delay:
        lines += ['XPBOOST (clk rst pb1 pb1l pboost pbs pbq pbrs) phase_gen d_phase=%.12g d_late=%.12g'%(18e-9+a.int_delay+a.boost_delay,a.late)]
    else:
        lines += ['EBOOST (pboost 0 pint 0) vcvs gain=1']
    lines += ['EBOOSTB (pboostb 0 vdd pboost) vcvs gain=1']
    if a.phase_profile:
        profile=json.loads((HERE/a.phase_profile).read_text())
        lines=[l for l in lines if not l.startswith(('XPH ','XPDAC ','XPINT ','XPBOOST ','EDAC ','EINT ','EBOOST '))]
        clocks={k:dict(profile[k]) for k in ['p1','p1l','p2']}
        for k,shift in [('pdac',-a.dac_advance),('pint',a.int_delay),('pboost',a.int_delay+a.boost_delay)]:
            clocks[k]=dict(profile['p2']);clocks[k]['rise_s']+=shift
        for k,c in clocks.items():
            edges=[]
            for n in range(5,6+a.cycles):
                tr=n*TS+c['rise_s']
                tf=n*TS+c['fall_s']+(TS if c['fall_s']<c['rise_s'] else 0)
                edges.extend([(tr-c['rise_ramp_s']/2,0),(tr+c['rise_ramp_s']/2,1.8),
                              (tf-c['fall_ramp_s']/2,1.8),(tf+c['fall_ramp_s']/2,0)])
            wave='0 0 '+' '.join('%.12g %g'%z for z in sorted(edges))
            lines += ['VPH_%s (%s 0) vsource type=pwl wave=[%s]'%(k,k,wave)]
    for p in ['p1', 'p1l', 'p2', 'rst']:
        lines += ['EINV_%s (%sb 0 vdd %s) vcvs gain=1' % (p, p, p)]
    for k in range(1, 8):
        lines += ['VQ%d (q%d 0) vsource dc=%g' % (k, k, 1.8 if k <= a.code else 0),
                  'EQ%d (qb%d 0 vdd q%d) vcvs gain=1' % (k, k, k)]
    if a.replay:
        rec=json.loads((HERE/a.replay).read_text())
        assert len(rec['codes'])==a.cycles
        phase=(rec['phase_shift_s']*rec['fin_Hz']*360)%360
        lines=[l for l in lines if not l.startswith(('VIP ','VIN ','VQ'))]
        lines += ['VIP (vip 0) vsource type=sine dc=0.9 ampl=%.12g freq=%.12g sinephase=%.12g'%(rec['amplitude_V']/2,rec['fin_Hz'],phase),
                  'VIN (vin 0) vsource type=sine dc=0.9 ampl=%.12g freq=%.12g sinephase=%.12g'%(rec['amplitude_V']/2,rec['fin_Hz'],phase+180)]
        for k in range(1,8):
            bits=[1.8 if c>=k else 0 for c in rec['codes']]
            wave=['0 %g'%bits[0]]
            for j in range(1,len(bits)):
                if bits[j]!=bits[j-1]:
                    edge=(5+j)*TS+108.15625e-9
                    wave.extend(['%.12g %g'%(edge-125e-12,bits[j-1]),'%.12g %g'%(edge+125e-12,bits[j])])
            lines.append('VQ%d (q%d 0) vsource type=pwl wave=[%s]'%(k,k,' '.join(wave)))
    if a.real_chop:
        lines += ['XCHFF (chqb p2b p2 rst chq chqb vdd 0) dff0',
                  'XCHBP (chq chp vdd 0) buf','XCHBN (chqb chpb vdd 0) buf']
    elif a.chop:
        # Toggle between phases: after p2 ends and before p1 begins.
        lines += ['VCHP (chp 0) vsource type=pulse val0=1.8 val1=0 delay=%.12g rise=250p fall=250p width=%.12g period=%.12g' % (TS+12e-9, TS-250e-12, 2*TS),
                  'ECHPB (chpb 0 vdd chp) vcvs gain=1']
    else:
        lines += ['VCHP (chp 0) vsource dc=1.8', 'VCHPB (chpb 0) vsource dc=0']
    qq = ' '.join('q%d qb%d' % (k,k) for k in range(1,8))
    lines += ['XI1 (vdd 0 vcm vp vn vip vin iref p1 p1b p1l p1lb p2 p2b rst rstb %s op on chp chpb pdac pint pintb pboost pboostb) int1_full' % qq,
              'simulatorOptions options reltol=%g vabstol=%g iabstol=1e-14 temp=27 tnom=27 gmin=1e-12 cmin=0' % (a.reltol,a.reltol*1e-3),
              'tran tran stop=%.12g errpreset=moderate method=gear2only relref=sigglobal maxstep=%.12g maxiters=50' % (stop,a.maxstep)]
    nodes = ['vip','vin','op','on','p1','p1l','p2','pdac','pint','pboost','rst','chp']
    nodes += ['XI1.'+n for n in ['sp','sn','ap','an','samplep','samplen','reset','resetb']]
    nodes += ['XI1.b%s%d' % (side,k) for side in ['p','n'] for k in range(1,8)]
    nodes += ['XI1.e1','XI1.eb1','XI1.e7','XI1.eb7']
    if a.int_series:nodes += ['XI1.aip','XI1.ain']
    lines += ['save '+ ' '.join(nodes), 'saveOptions options save=selected']
    return '\n'.join(lines)+'\n'


def falling(t, v):
    k = np.flatnonzero((v[:-1] > .9) & (v[1:] <= .9))
    return t[k]+(.9-v[k])/(v[k+1]-v[k])*(t[k+1]-t[k])


def analyse(run, a):
    d = read_psf(next((run/'psf').glob('tran*.tran')))
    t = d['time']
    v = lambda n, tt: np.interp(tt, t, d[n])
    p1f, p2f = falling(t,d['p1']), falling(t,d['p2'])
    rows=[]
    rec=json.loads((HERE/a.replay).read_text()) if a.replay else None
    for n,tf in enumerate(p1f[p1f>1.2e-6]):
        end=p2f[p2f>tf]
        if not len(end): continue
        te=end[0]-1e-9
        tb=tf-1e-9
        th=tf+a.late+3e-9
        def qsample(tt):
            dp=sum(v('XI1.sp',tt)-v('XI1.bp%d'%k,tt) for k in range(1,8))
            dn=sum(v('XI1.sn',tt)-v('XI1.bn%d'%k,tt) for k in range(1,8))
            return CS/7*(dp-dn)
        def qci(tt):
            return CI*(v('XI1.ap',tt)-v('on',tt)-v('XI1.an',tt)+v('op',tt))
        xs=v('op',tb)-v('on',tb)
        xe=v('op',te)-v('on',te)
        u=v('vip',tb)-v('vin',tb)
        code=rec['codes'][int(np.floor(tf/TS))-5] if rec else a.code
        vdac=(2*code-7)*.8/7
        want=CS/CI*(u-vdac)
        m=(t>th)&(t<te)
        iv=d['XI1.ap'][m]-d['XI1.an'][m]
        cm=(d['XI1.ap'][m]+d['XI1.an'][m])/2
        row=dict(cycle=n,t_p1_s=tf,u_V=u,code=code,dac_V=vdac,x_before_V=xs,x_after_V=xe,dx_V=xe-xs,ideal_dx_V=want,
                 increment_error_uV=(xe-xs-want)*1e6,
                 sample_error_uV=(qsample(tb)/CS-u)*1e6,
                 hold_charge_change_fC=(qsample(th)-qsample(tb))*1e15,
                 virtual_peak_mV=float(np.max(np.abs(iv))*1e3),
                 input_CM_min_V=float(cm.min()), input_CM_max_V=float(cm.max()),
                 virtual_end_uV=(v('XI1.ap',te)-v('XI1.an',te))*1e6,
                 charge_balance_fC=(qci(te)-qci(tb)+qsample(te)-qsample(tb))*1e15,
                 output_CM_end_V=(v('op',te)+v('on',te))/2,
                 samplep_minus_vin_uV=(v('XI1.samplep',tb)-v('vin',tb))*1e6)
        later=p1f[p1f>tf+TS/2]
        if len(later) and not a.reset_each:
            # The DSM observes the HELD state after p2 opens and the OTA has
            # recovered during p1. End-of-p2 voltage is a different metric.
            tn=later[0]-1e-9
            held=v('op',tn)-v('on',tn)
            row.update(held_next_V=held,held_dx_V=held-xs,
                       held_increment_error_uV=(held-xs-want)*1e6)
        rows.append(row)
    assert rows, 'No completed active cycles'
    # Retain all cycles: drift with output state is itself useful evidence.
    stimulus='frozen third-order codes and the original sinusoid' if rec else 'DC input and constant thermometer DAC'
    out=dict(testbench='Isolated transistor first integrator; '+stimulus+'; ideal clocks/references; no device noise; downstream stages absent and no added output capacitors; no full DSM or SNDR.',
             args=vars(a),CS_F=CS,CI_F=CI,cycles=rows)
    (run/'measurements.json').write_text(json.dumps(out,indent=2))
    columns=list(rows[0])
    np.savetxt(str(run/'cycles.csv'),[[r.get(k,np.nan) for k in columns] for r in rows],delimiter=',',header=','.join(columns),comments='')
    tail=rows[-min(4,len(rows)):]
    summary={k:float(np.mean([r[k] for r in tail])) for k in ['increment_error_uV','sample_error_uV','hold_charge_change_fC','virtual_peak_mV','virtual_end_uV','charge_balance_fC','output_CM_end_V']}
    summary['output_peak_V']=float(max(abs(r['x_after_V']) for r in rows))
    if rec:
        rr=rows[8:]
        xx=np.array([[r['u_V']-r['dac_V'],r['u_V'],r['x_before_V'],1] for r in rr])
        yy=np.array([r['dx_V'] for r in rr])
        coef=np.linalg.lstsq(xx,yy,rcond=None)[0]
        err=yy-xx@coef
        summary['replay_linear_fit_coefficients']=coef.tolist()
        summary['replay_residual_rms_uV']=float(np.sqrt(np.mean(err**2))*1e6)
        summary['replay_residual_peak_uV']=float(np.max(abs(err))*1e6)
        summary['replay_fitted_cycles']=len(rr)
        rr=[r for r in rows[8:] if 'held_dx_V' in r]
        xx=np.array([[r['u_V']-r['dac_V'],r['u_V'],r['x_before_V'],1] for r in rr])
        yy=np.array([r['held_dx_V'] for r in rr])
        coef=np.linalg.lstsq(xx,yy,rcond=None)[0]
        err=yy-xx@coef
        summary['held_linear_fit_coefficients']=coef.tolist()
        summary['held_residual_rms_uV']=float(np.sqrt(np.mean(err**2))*1e6)
        summary['held_residual_peak_uV']=float(np.max(abs(err))*1e6)
        summary['held_fitted_cycles']=len(rr)
    return out,summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--tag',required=True)
    p.add_argument('--u',type=float,default=.6)
    p.add_argument('--code',type=int,default=6)
    p.add_argument('--cycles',type=int,default=16)
    p.add_argument('--ota',choices=['real','ideal','boost','linear'],default='real')
    p.add_argument('--ideal',nargs='*',choices=['sample','dac','integrate','clamp'],default=[])
    p.add_argument('--ideal-boot',action='store_true')
    p.add_argument('--ron',type=float,default=200)
    p.add_argument('--reltol',type=float,default=1e-5)
    p.add_argument('--maxstep',type=float,default=.2e-9)
    p.add_argument('--late',type=float,default=4.7e-9)
    p.add_argument('--dac-advance',type=float,default=0)
    p.add_argument('--int-delay',type=float,default=0)
    p.add_argument('--chop',action='store_true')
    p.add_argument('--reset-each',action='store_true')
    p.add_argument('--int-scale',type=int,choices=[1,2,4],default=1)
    p.add_argument('--int-series',type=float,default=0)
    p.add_argument('--boost-delay',type=float,default=0,help='Delay extra parallel TGs, keeping one original TG at the original edge')
    p.add_argument('--phase-profile',help='Measured main-clock edge/slew JSON; complementary clocks still ideal')
    p.add_argument('--real-chop',action='store_true',help='Use the existing transistor divider and buffers loaded by OTA1')
    p.add_argument('--replay',help='Relative JSON file containing a short frozen third-order code sequence')
    p.add_argument('--timeout',type=float,default=240)
    p.add_argument('--analyse-only',action='store_true')
    a=p.parse_args()
    assert 4<=a.cycles<=128 and 0<=a.code<=7 and abs(a.u)<=.65
    assert 0<=a.dac_advance<=12e-9
    assert 0<=a.int_delay<=12e-9
    assert 0<=a.int_series<=1000
    assert 0<=a.boost_delay<=8e-9 and (not a.boost_delay or a.int_scale>1)
    assert re.fullmatch(r'[a-zA-Z0-9_-]+',a.tag)
    run=SCRATCH/a.tag
    out=HERE/'results'/a.tag
    if not a.analyse_only:
        run.mkdir(parents=True,exist_ok=False)
        out.mkdir(parents=True,exist_ok=False)
        model,sha=make_model(a)
        (run/'models.scs').write_text(model)
        (run/'input.scs').write_text(make_testbench(a))
        state=dict(status='running',args=vars(a),run=str(run),baseline_sha256=sha,
                   harness_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                   started_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))
        t0=time.time()
        with (run/'console.log').open('w') as f:
            proc=subprocess.Popen([SPECTRE,'-64','input.scs','+aps','+mt=2','-format','psfascii','-raw','psf','+log','spectre.log'],cwd=str(run),stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
            state['spectre_pid']=proc.pid
            (out/'status.json').write_text(json.dumps(state,indent=2))
            try:
                rc=proc.wait(timeout=a.timeout)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGTERM)
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired: os.killpg(proc.pid,signal.SIGKILL); proc.wait()
                rc=-999
        state.update(returncode=rc,elapsed_s=time.time()-t0,status='complete' if rc==0 else 'timeout' if rc==-999 else 'failed')
        for name in ['input.scs','spectre.log','models.scs']:
            if (run/name).exists(): shutil.copyfile(str(run/name),str(out/name))
        (out/'status.json').write_text(json.dumps(state,indent=2))
        if rc:
            print(json.dumps(state,indent=2)); return
    else:
        state=json.loads((out/'status.json').read_text())
        a=argparse.Namespace(**state['args'])
        # Older records predate these analysis-only options.
        if not hasattr(a,'replay'):a.replay=None
        if not hasattr(a,'reset_each'):a.reset_each=False
    measurements,summary=analyse(run,a)
    state.update(status='analysed',summary=summary,analysis_revision='phase_end_and_held_v2')
    (out/'status.json').write_text(json.dumps(state,indent=2))
    for name in ['measurements.json','cycles.csv']:
        shutil.copyfile(str(run/name),str(out/name))
    print(json.dumps(state,indent=2))


if __name__=='__main__': main()
