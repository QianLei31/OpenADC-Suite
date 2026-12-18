#!/usr/bin/env python3
"""Per-cycle charge-transfer error of the first integrator (DT SDM), python3.6.

Short closed-loop transient (same testbench/sources/profile as the SNDR runs,
input 20 kHz, 300 cycles after reset). For every cycle n:
  u[n]  = differential input at the p1 falling edge (top-plate sampling),
  x1[n] = int1 differential output 2 ns before p1 falls (held by Ci),
  D[n]  = sum over the 7 DAC units of (2*s_k - 1) during p2 of cycle n.
dx1[n] = x1[n+1] - x1[n] is regressed on [u, D, 1, du/dt]; the residual e[n]
is then projected on u^2, u|u|, u^3, D^2, D*u, |D| to find the functional
form of the nonlinearity (u|u| or u^3 -> odd harmonics in the loop).
Usage: python3 int1_error_probe.py <netlist.scs> <tag> [fin_Hz] [cycles] [dac_signals: q|d]
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path('$PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre')
sys.path.insert(0, str(ROOT / 'scripts'))
from psf_ascii import read_psf  # noqa: E402

SPECTRE = '/eda/cadence/SPECTRE211/tools/bin/spectre'
TS = 1 / 5.12e6


def main():
    net, tag = Path(sys.argv[1]), sys.argv[2]
    fin = float(sys.argv[3]) if len(sys.argv) > 3 else 20e3
    cycles = int(sys.argv[4]) if len(sys.argv) > 4 else 300
    dsig = sys.argv[5] if len(sys.argv) > 5 else 'q'
    run = Path('/tmp/sim_work/chop_review/int1probe_' + tag)
    run.mkdir(parents=True, exist_ok=False)
    (run / 'models.scs').write_text(net.read_text())
    stop = 1.001e-6 + (cycles + 2) * TS
    units = ['q%d' % k for k in range(1, 8)] if dsig == 'q' else ['xdut.d%d' % k for k in range(1, 8)]
    tb = ['simulator lang=spectre', 'include "models.scs"',
          'simulatorOptions options reltol=0.0001 vabstol=1e-07 iabstol=1e-12 temp=27 tnom=27 gmin=1e-12 cmin=0',
          'vddsrc (vdd 0) vsource dc=1.8', 'vcmsrc (vcm 0) vsource dc=0.9', 'vpsrc (vp 0) vsource dc=1.3', 'vnsrc (vn 0) vsource dc=0.5',
          'vipsrc (vip 0) vsource type=sine dc=0.9 ampl=0.31773 freq=%g' % fin,
          'vinsrc (vin 0) vsource type=sine dc=0.9 ampl=0.31773 freq=%g sinephase=180' % fin,
          'iref1 (vdd iref1) isource dc=1.75e-05', 'iref2 (vdd iref2) isource dc=3e-06', 'iref3 (vdd iref3) isource dc=1.5e-06',
          'vclksrc (clk 0) vsource type=pulse val0=0 val1=1.8 delay=2n rise=500p fall=500p width=9.715625e-08 period=1.953125e-07',
          'vrstsrc (rst 0) vsource type=pwl wave=[0 1.8 1e-06 1.8 1.001e-06 0]',
          'xdut (vdd 0 vcm vp vn vip vin iref1 iref2 iref3 clk rst b2 b1 b0 q1 q2 q3 q4 q5 q6 q7 x1p x1n x2p x2n x3p x3n) sdm3',
          'tran tran stop=%.12g errpreset=moderate method=gear2only relref=sigglobal lteratio=3.5 maxstep=1e-09 maxiters=20' % stop,
          'save vip vin x1p x1n xdut.p1 xdut.p2 ' + ' '.join(units), 'saveOptions options save=selected', '']
    (run / 'input.scs').write_text('\n'.join(tb))
    rc = subprocess.call([SPECTRE, '-64', 'input.scs', '+aps', '+mt=2', '-format', 'psfascii', '-raw', 'psf', '+log', 'spectre.log'],
                         cwd=str(run), stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    assert rc == 0, 'spectre rc %d, see %s/spectre.log' % (rc, run)
    d = read_psf(next((run / 'psf').glob('tran*.tran')))
    t = d['time']
    p1, p2 = d['xdut.p1'], d['xdut.p2']
    fall = np.flatnonzero((p1[:-1] > 0.9) & (p1[1:] <= 0.9))
    tf = t[fall] + (p1[fall] - 0.9) / (p1[fall] - p1[fall + 1]) * (t[fall + 1] - t[fall])
    tf = tf[tf > 1.2e-6]
    u = np.interp(tf, t, d['vip'] - d['vin'])
    x1 = np.interp(tf - 2e-9, t, d['x1p'] - d['x1n'])
    # DAC units during p2 of the same cycle: p2 midpoint after each p1 fall
    rise = np.flatnonzero((p2[:-1] <= 0.9) & (p2[1:] > 0.9))
    tr = t[rise]
    D = []
    for x in tf:
        r = tr[tr > x]
        tm = r[0] + 40e-9 if len(r) else np.nan
        D.append(sum(2 * (np.interp(tm, t, d[k]) > 0.9) - 1 for k in units))
    D = np.array(D, float)
    dx = x1[1:] - x1[:-1]
    u0, D0 = u[:-1], D[:-1]
    w = 2 * np.pi * fin
    # du/dt at the sampling instant (analytic, differential amplitude 0.63546)
    dudt = 0.63546 * w * np.cos(w * tf[:-1])
    A = np.c_[u0, D0, np.ones_like(u0), dudt]
    c, *_ = np.linalg.lstsq(A, dx, rcond=None)
    e = dx - A @ c
    feats = {'u^2': u0 ** 2, 'u|u|': u0 * np.abs(u0), 'u^3': u0 ** 3, 'D^2': D0 ** 2, 'D*u': D0 * u0, '|D|': np.abs(D0),
             'u*dudt': u0 * dudt, 'dudt^3': dudt ** 3}
    out = dict(tag=tag, cycles=int(len(dx)), fin_Hz=fin, linear_fit=dict(zip(['a_u', 'b_D', 'offset', 'c_dudt'], map(float, c))),
               residual_rms_uV=float(np.sqrt(np.mean(e ** 2)) * 1e6), projections={})
    for k, f in feats.items():
        fz = f - f.mean()
        coef = float(fz @ e / (fz @ fz))
        out['projections'][k] = dict(coef=coef, explained_rms_uV=float(np.sqrt(np.mean((coef * fz) ** 2)) * 1e6),
                                     corr=float(np.corrcoef(fz, e)[0, 1]))
    # joint odd fit e ~ u^3 + u|u| + D*u + D^2 for the dominant terms
    B = np.c_[u0 ** 3, u0 * np.abs(u0), D0 * u0, D0 ** 2, np.ones_like(u0)]
    cb, *_ = np.linalg.lstsq(B, e, rcond=None)
    out['joint_fit'] = dict(zip(['u^3', 'u|u|', 'D*u', 'D^2', 'const'], map(float, cb)))
    out['joint_residual_rms_uV'] = float(np.sqrt(np.mean((e - B @ cb) ** 2)) * 1e6)
    np.savetxt(str(run / 'cycles.csv'), np.c_[tf[:-1], u0, D0, dx, e], delimiter=',', header='t,u,D,dx1,residual', comments='')
    (run / 'probe.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
