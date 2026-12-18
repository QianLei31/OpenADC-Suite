#!/usr/bin/env python3
"""First-integrator node timing / settling probe (python3.6).
Short run (same testbench as the SNDR runs, 4375 Hz, N cycles) saving int1
internal nodes. Reports per cycle, at the top-plate switch opening (reset falls
through 0.9 V):
  * bottom-plate tracking error  V(bp1)-V(vip), V(bn1)-V(vin), and its
    dependence on the input (worst case, fit vs u),
  * edge order: p1 fall, reset fall, p1l fall (ns) -> is the top plate opened
    before the bottom plate?
Usage: python3 int1_node_probe.py <netlist.scs> <tag> [cycles]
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


def edges(t, v, th=0.9, rising=False):
    i = np.flatnonzero((v[:-1] <= th) & (v[1:] > th)) if rising else np.flatnonzero((v[:-1] > th) & (v[1:] <= th))
    return t[i] + (th - v[i]) / (v[i + 1] - v[i]) * (t[i + 1] - t[i])


def main():
    net, tag = Path(sys.argv[1]), sys.argv[2]
    cycles = int(sys.argv[3]) if len(sys.argv) > 3 else 120
    run = Path('/tmp/sim_work/chop_review/int1node_' + tag)
    run.mkdir(parents=True, exist_ok=False)
    (run / 'models.scs').write_text(net.read_text())
    stop = 1.001e-6 + (cycles + 1) * TS
    nodes = ['vip', 'vin', 'xdut.p1', 'xdut.p1l', 'xdut.p2', 'xdut.XI1.reset', 'xdut.XI1.bp1', 'xdut.XI1.bn1',
             'xdut.XI1.bp4', 'xdut.XI1.bn4', 'xdut.XI1.samplep', 'xdut.XI1.samplen', 'xdut.XI1.sp', 'xdut.XI1.sn']
    tb = ['simulator lang=spectre', 'include "models.scs"',
          'simulatorOptions options reltol=0.0001 vabstol=1e-07 iabstol=1e-12 temp=27 tnom=27 gmin=1e-12 cmin=0',
          'vddsrc (vdd 0) vsource dc=1.8', 'vcmsrc (vcm 0) vsource dc=0.9', 'vpsrc (vp 0) vsource dc=1.3', 'vnsrc (vn 0) vsource dc=0.5',
          'vipsrc (vip 0) vsource type=sine dc=0.9 ampl=0.31773 freq=4375',
          'vinsrc (vin 0) vsource type=sine dc=0.9 ampl=0.31773 freq=4375 sinephase=180',
          'iref1 (vdd iref1) isource dc=1.75e-05', 'iref2 (vdd iref2) isource dc=3e-06', 'iref3 (vdd iref3) isource dc=1.5e-06',
          'vclksrc (clk 0) vsource type=pulse val0=0 val1=1.8 delay=2n rise=500p fall=500p width=9.715625e-08 period=1.953125e-07',
          'vrstsrc (rst 0) vsource type=pwl wave=[0 1.8 1e-06 1.8 1.001e-06 0]',
          'xdut (vdd 0 vcm vp vn vip vin iref1 iref2 iref3 clk rst b2 b1 b0 q1 q2 q3 q4 q5 q6 q7 x1p x1n x2p x2n x3p x3n) sdm3',
          'tran tran stop=%.12g errpreset=moderate method=gear2only relref=sigglobal lteratio=3.5 maxstep=1e-10 maxiters=20' % stop,
          'save ' + ' '.join(nodes), 'saveOptions options save=selected', '']
    (run / 'input.scs').write_text('\n'.join(tb))
    rc = subprocess.call([SPECTRE, '-64', 'input.scs', '+aps', '+mt=2', '-format', 'psfascii', '-raw', 'psf', '+log', 'spectre.log'],
                         cwd=str(run), stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    assert rc == 0, 'spectre rc %d (%s)' % (rc, run)
    d = read_psf(next((run / 'psf').glob('tran*.tran')))
    t = d['time']
    has_reset = 'xdut.XI1.reset' in d
    p1f = edges(t, d['xdut.p1'])
    p1f = p1f[p1f > 1.3e-6]
    rows = []
    for x in p1f:
        w = (t > x - 5e-9) & (t < x + 5e-9)
        tt = t[w]
        p1lf = edges(tt, d['xdut.p1l'][w])
        rsf = edges(tt, d['xdut.XI1.reset'][w]) if has_reset else np.array([np.nan])
        # top-plate switch: real TG (NMOS only near vcm) turns off ~ when reset < vcm + Vth ~ 1.4 V
        rs14 = edges(tt, d['xdut.XI1.reset'][w], th=1.4) if has_reset else np.array([np.nan])
        topt = rsf[0] if len(rsf) else x
        u = float(np.interp(topt, t, d['vip'] - d['vin']))
        ep = float(np.interp(topt, t, d['xdut.XI1.bp1'] - d['vip']))
        en = float(np.interp(topt, t, d['xdut.XI1.bn1'] - d['vin']))
        ep4 = float(np.interp(topt, t, d['xdut.XI1.bp4'] - d['vip']))
        # bottom-plate voltage change between top-plate opening and p1l fall + 3 ns (should be ~0 effect)
        rows.append([x, (p1lf[0] - x) * 1e9 if len(p1lf) else np.nan, (rsf[0] - x) * 1e9 if len(rsf) else np.nan,
                     (rs14[0] - x) * 1e9 if len(rs14) else np.nan, u, ep, en, ep4])
    r = np.array(rows)
    out = dict(tag=tag, cycles=len(r),
               edge_after_p1_fall_ns=dict(p1l_mean=float(np.nanmean(r[:, 1])), reset_0p9_mean=float(np.nanmean(r[:, 2])),
                                          reset_1p4_mean=float(np.nanmean(r[:, 3]))),
               bottom_plate_error_at_top_open_uV=dict(
                   p_side_rms=float(np.sqrt(np.mean(r[:, 5] ** 2)) * 1e6), n_side_rms=float(np.sqrt(np.mean(r[:, 6] ** 2)) * 1e6),
                   diff_rms=float(np.sqrt(np.mean((r[:, 5] - r[:, 6]) ** 2)) * 1e6), p_side_max=float(np.max(np.abs(r[:, 5])) * 1e6),
                   unit4_p_rms=float(np.sqrt(np.mean(r[:, 7] ** 2)) * 1e6)))
    # dependence of the differential bottom-plate error on u (odd part -> HD3)
    ed = r[:, 5] - r[:, 6]
    B = np.c_[r[:, 4], r[:, 4] ** 3, np.abs(r[:, 4]), np.ones(len(r))]
    c, *_ = np.linalg.lstsq(B, ed, rcond=None)
    out['diff_error_fit'] = dict(zip(['u', 'u^3', '|u|', 'const'], map(float, c)))
    np.savetxt(str(run / 'cycles.csv'), r, delimiter=',', header='t_p1fall,p1l_ns,reset_ns,reset14_ns,u,err_p,err_n,err_p_unit4', comments='')
    (run / 'node_probe.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
