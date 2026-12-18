#!/usr/bin/env python3
"""First-integrator bottom-plate settling probe (python3.6, Typhoon).

Short closed-loop run (same testbench as the SNDR runs, 4375 Hz, -2 dBFS) saving
the unit-4 bottom plates (bp4/bn4), the shared sampling nodes (samplep/samplen),
the top plates (sp/sn) and the clocks. Per cycle:
  p1 end (p1 falls through 0.9 V, top plate opens ~ then):
     e_boot = samplep - vip,  e_xsp = bp4 - samplep,  e_bp = bp4 - vip   (at t_p1 - 0.2 ns)
  p2 end (p2 falls through 0.9 V):
     e_dac = bp4 - vref(state), vref = the reference the node is driven to
  plus the top-plate voltage at both instants.
Differential errors (p - n) are fitted on [u, u|u|, u^3, 1] (u = vip - vin) and,
for p2, on [u, D4, u*D4, 1] with D4 = +-1 the state of unit 4.
Usage: python3 int1_settle_probe.py <netlist.scs> <tag> [cycles]"""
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


def edges(t, v, th=0.9, rising=False):
    i = np.flatnonzero((v[:-1] <= th) & (v[1:] > th)) if rising else np.flatnonzero((v[:-1] > th) & (v[1:] <= th))
    return t[i] + (th - v[i]) / (v[i + 1] - v[i]) * (t[i + 1] - t[i])


def fit(y, cols, names):
    c, *_ = np.linalg.lstsq(np.c_[cols], y, rcond=None)
    r = y - np.c_[cols] @ c
    return dict(coef=dict(zip(names, map(float, c))), rms_uV=float(np.sqrt(np.mean(y ** 2)) * 1e6),
                resid_uV=float(np.sqrt(np.mean(r ** 2)) * 1e6))


def main():
    net, tag = Path(sys.argv[1]), sys.argv[2]
    cycles = int(sys.argv[3]) if len(sys.argv) > 3 else 80
    run = Path('/tmp/sim_work/chop_review/int1settle_' + tag)
    run.mkdir(parents=True, exist_ok=False)
    (run / 'models.scs').write_text(net.read_text())
    stop = 1.001e-6 + (cycles + 1) * TS
    X = 'xdut.XI1.'
    nodes = ['vip', 'vin', 'xdut.p1', 'xdut.p1l', 'xdut.p2'] + [X + n for n in ('bp4', 'bn4', 'samplep', 'samplen', 'sp', 'sn')]
    tb = ['simulator lang=spectre', 'include "models.scs"',
          'simulatorOptions options reltol=1e-06 vabstol=1e-09 iabstol=1e-13 temp=27 tnom=27 gmin=1e-12 cmin=0',
          'vddsrc (vdd 0) vsource dc=1.8', 'vcmsrc (vcm 0) vsource dc=0.9', 'vpsrc (vp 0) vsource dc=1.3', 'vnsrc (vn 0) vsource dc=0.5',
          'vipsrc (vip 0) vsource type=sine dc=0.9 ampl=0.31773 freq=4375',
          'vinsrc (vin 0) vsource type=sine dc=0.9 ampl=0.31773 freq=4375 sinephase=180',
          'iref1 (vdd iref1) isource dc=1.75e-05', 'iref2 (vdd iref2) isource dc=3e-06', 'iref3 (vdd iref3) isource dc=1.5e-06',
          'vclksrc (clk 0) vsource type=pulse val0=0 val1=1.8 delay=2n rise=500p fall=500p width=9.715625e-08 period=1.953125e-07',
          'vrstsrc (rst 0) vsource type=pwl wave=[0 1.8 1e-06 1.8 1.001e-06 0]',
          'xdut (vdd 0 vcm vp vn vip vin iref1 iref2 iref3 clk rst b2 b1 b0 q1 q2 q3 q4 q5 q6 q7 x1p x1n x2p x2n x3p x3n) sdm3',
          'tran tran stop=%.12g errpreset=moderate method=gear2only relref=sigglobal maxstep=1e-10 maxiters=20' % stop,
          'save ' + ' '.join(nodes), 'saveOptions options save=selected', '']
    (run / 'input.scs').write_text('\n'.join(tb))
    rc = subprocess.call([SPECTRE, '-64', 'input.scs', '+aps', '+mt=2', '-format', 'psfascii', '-raw', 'psf', '+log', 'spectre.log'],
                         cwd=str(run), stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    assert rc == 0, 'spectre rc %d (%s)' % (rc, run)
    d = read_psf(next((run / 'psf').glob('tran*.tran')))
    t = d['time']
    g = lambda n, tt: np.interp(tt, t, d[n])  # noqa: E731
    p1f = edges(t, d['xdut.p1'])
    p1f = p1f[p1f > 1.3e-6]
    p2f = edges(t, d['xdut.p2'])
    rows = []
    for x in p1f:
        y = p2f[p2f > x]
        if not len(y):
            continue
        a, b = x - 0.2e-9, y[0] - 0.2e-9
        u = g('vip', a) - g('vin', a)
        bp, bn = g(X + 'bp4', b), g(X + 'bn4', b)
        rp = 1.3 if bp > 0.9 else 0.5
        rn = 1.3 if bn > 0.9 else 0.5
        rows.append([u, g(X + 'samplep', a) - g('vip', a), g(X + 'samplen', a) - g('vin', a),
                     g(X + 'bp4', a) - g(X + 'samplep', a), g(X + 'bn4', a) - g(X + 'samplen', a),
                     bp - rp, bn - rn, 1.0 if rp > 0.9 else -1.0, g(X + 'sp', a) - g(X + 'sn', a), g(X + 'sp', b) - g(X + 'sn', b),
                     g(X + 'sp', a) + g(X + 'sn', a)])
    r = np.array(rows)
    u, D4 = r[:, 0], r[:, 7]
    one = np.ones_like(u)
    odd = ([u, u * np.abs(u), u ** 3, one], ['u', 'u|u|', 'u^3', 'const'])
    out = dict(tag=tag, cycles=len(r),
               boot_diff=fit(r[:, 1] - r[:, 2], *odd),
               xsp_diff=fit(r[:, 3] - r[:, 4], *odd),
               bottom_total_diff=fit(r[:, 1] - r[:, 2] + r[:, 3] - r[:, 4], *odd),
               dac_end_p2_diff=fit(r[:, 5] - r[:, 6], [u, D4, u * D4, one], ['u', 'D4', 'u*D4', 'const']),
               dac_end_p2_p=fit(r[:, 5], [u, D4, u * D4, one], ['u', 'D4', 'u*D4', 'const']),
               top_diff_end_p1=fit(r[:, 8], *odd), top_diff_end_p2=fit(r[:, 9], *odd),
               top_cm_end_p1_mean_mV=float(np.mean(r[:, 10]) / 2 * 1e3))
    np.savetxt(str(run / 'cycles.csv'), r, delimiter=',',
               header='u,e_boot_p,e_boot_n,e_xsp_p,e_xsp_n,e_dac_p,e_dac_n,D4,top_diff_p1,top_diff_p2,top_sum_p1', comments='')
    (run / 'settle_probe.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
