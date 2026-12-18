#!/usr/bin/env python3
"""Transistor DWA + retiming timing test (python3.6, Typhoon).

The DT dwa7 (pointer register clocked by dclk) and the 7 retiming flip-flops
(ctq_cmpq sense-amp FF, or dff0) are both clocked at n*Ts + 0.1*Ts. Ideal
thermometer q1..q7 and binary b2 b1 b0 of a random code change at n*Ts + 0.5 ns
(as the comparators + encoder would). Checks per cycle:
  * r_k (after the edge) equals d_k sampled 50 ps before the dclk edge,
  * number of selected units = code,
  * hold margin: earliest time after the dclk edge at which any d_k moves.
Usage: python3 dwa_timing_tb.py <saff|dff0> [cycles]"""
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, '$PROJECT_ROOT/CT_DSM_100dB_20kHz/virtuoso/scripts')
from psf_ascii import read_psf  # noqa: E402

SPECTRE = '/eda/cadence/SPECTRE211/tools/bin/spectre'
TS = 1 / 5.12e6


def pwl(bits, t0, tr=100e-12):
    w = ['0 %g' % (1.8 * bits[0])]
    for i in range(1, len(bits)):
        if bits[i] != bits[i - 1]:
            t = t0 + i * TS
            w += ['%.12g %g' % (t - tr / 2, 1.8 * bits[i - 1]), '%.12g %g' % (t + tr / 2, 1.8 * bits[i])]
    return 'wave=[%s]' % ' '.join(w)


def main():
    var = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 120
    neg = len(sys.argv) > 3 and sys.argv[3] == 'neg'   # DWA pointer on the falling edge of dclk
    rng = np.random.RandomState(7)
    code = rng.randint(0, 8, n)
    code[:4] = 4
    run = Path('/tmp/sim_work/CT_DSM_100dB_20kHz/review_ct/dwa_timing_%s%s' % (var, '_neg' if neg else ''))
    run.mkdir(parents=True, exist_ok=True)
    s = ['simulator lang=spectre', 'global 0', (HERE / 'sky130_tt_params_mim.scs').read_text(), (HERE / 'ct_full_cells.scs').read_text(),
         'VDDA (vdda 0) vsource dc=1.8',
         'VDCLK (dclk 0) vsource type=pulse val0=0 val1=1.8 delay=%.12g rise=100p fall=100p width=%.12g period=%.12g' % (1.1 * TS - 50e-12, TS / 2 - 100e-12, TS),
         'VDCLKB (dclkb 0) vsource type=pulse val0=1.8 val1=0 delay=%.12g rise=100p fall=100p width=%.12g period=%.12g' % (1.1 * TS - 50e-12, TS / 2 - 100e-12, TS),
         'VRSTQ (rstq 0) vsource type=pwl wave=[0 1.8 0.5u 1.8 0.5001u 0]']
    for k in range(1, 8):
        s.append('VQ%d (q%d 0) vsource type=pwl %s' % (k, k, pwl((code >= k).astype(int), 0.5e-9)))
    for j, nm in enumerate(['b2', 'b1', 'b0']):
        s.append('V%s (%s 0) vsource type=pwl %s' % (nm.upper(), nm, pwl((code >> (2 - j)) & 1, 0.5e-9)))
    s.append('XDWA (vdda 0 %s rstq b2 b1 b0 q1 q2 q3 q4 q5 q6 q7 d1 db1 d2 db2 d3 db3 d4 db4 d5 db5 d6 db6 d7 db7) dwa7' % ('dclkb dclk' if neg else 'dclk dclkb'))
    for k in range(1, 8):
        if var == 'saff':
            s.append('XRT%d (d%d db%d dclk r%d rb%d vdda 0) ctq_cmpq' % (k, k, k, k, k))
        elif var == 'saffsym':
            s += ['XSIP%d (db%d sip%d vdda 0) inv' % (k, k, k), 'XSIN%d (d%d sin%d vdda 0) inv' % (k, k, k),
                  'XRT%d (sip%d sin%d dclk r%d rb%d vdda 0) ctq_cmpq' % (k, k, k, k, k)]
        else:
            s.append('XRT%d (d%d dclk dclkb rstq r%d rb%d vdda 0) dff0' % (k, k, k, k))
        s.append('CLP%d (rb%d 0) capacitor c=20f' % (k, k))
        s.append('CLN%d (r%d 0) capacitor c=20f' % (k, k))
    s += ['simulatorOptions options reltol=1e-4 vabstol=1e-6 temp=27 tnom=27',
          'tran tran stop=%.12g maxstep=50p errpreset=moderate' % ((n + 1.5) * TS),
          'save dclk ' + ' '.join('d%d db%d r%d rb%d' % (k, k, k, k) for k in range(1, 8)), 'saveOptions options save=selected', '']
    (run / 'input.scs').write_text('\n'.join(s))
    rc = subprocess.call([SPECTRE, '-64', 'input.scs', '+aps', '+mt=2', '-format', 'psfascii', '-raw', 'psf', '+log', 'spectre.log'],
                         cwd=str(run), stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    assert rc == 0, 'spectre rc %d (%s)' % (rc, run)
    d = read_psf(run / 'psf' / 'tran.tran.tran')
    t, clk = d['time'], d['dclk']
    edges = t[np.flatnonzero((clk[:-1] < 0.9) & (clk[1:] >= 0.9))]
    edges = edges[edges > 0.6e-6]
    bad, cnt_bad, holds, setups = 0, 0, [], []
    for te in edges:
        dv = np.array([np.interp(te - 50e-12, t, d['d%d' % k]) > 0.9 for k in range(1, 8)])
        rv = np.array([np.interp(te + 5e-9, t, d['r%d' % k]) > 0.9 for k in range(1, 8)])
        i = int(round((te - 1.1 * TS) / TS)) + 1   # code index latched at this edge (codes change at n*Ts + 0.5 ns)
        bad += int(np.any(dv != rv))
        cnt_bad += int(rv.sum() != code[i]) if 0 <= i < n else 0
        # hold: first d_k movement after the edge; setup: last d_k movement before the edge
        w = (t > te) & (t < te + 20e-9)
        wb = (t > te - 0.1 * TS + 0.2e-9) & (t < te)
        for k in range(1, 8):
            v = d['d%d' % k]
            x = np.flatnonzero(np.abs(np.diff((v[w] > 0.9).astype(int))) > 0)
            if len(x):
                holds.append(t[w][x[0]] - te)
            x = np.flatnonzero(np.abs(np.diff((v[wb] > 0.9).astype(int))) > 0)
            if len(x):
                setups.append(te - t[wb][x[-1]])
    # retimer output edge delays after dclk, per direction, and their spread
    dl = {'r_rise': [], 'r_fall': [], 'rb_rise': [], 'rb_fall': []}
    for te in edges:
        w = (t > te) & (t < te + 3e-9)
        for k in range(1, 8):
            for nm in ('r', 'rb'):
                v = d['%s%d' % (nm, k)][w]
                tt = t[w]
                up = np.flatnonzero((v[:-1] < 0.9) & (v[1:] >= 0.9))
                dn = np.flatnonzero((v[:-1] >= 0.9) & (v[1:] < 0.9))
                if len(up):
                    i = up[0]; dl[nm + '_rise'].append(tt[i] + (0.9 - v[i]) / (v[i + 1] - v[i]) * (tt[i + 1] - tt[i]) - te)
                if len(dn):
                    i = dn[0]; dl[nm + '_fall'].append(tt[i] + (0.9 - v[i]) / (v[i + 1] - v[i]) * (tt[i + 1] - tt[i]) - te)
    print('   edge delay ps (mean / std / pp): ' + ' | '.join('%s %.1f/%.2f/%.2f' % (x, np.mean(v) * 1e12, np.std(v) * 1e12, np.ptp(v) * 1e12)
                                                    for x, v in dl.items() if v))
    print('%s: %d edges | r != d(before edge): %d | selected count != code: %d | earliest d move after edge %.0f ps | latest d move before edge %.2f ns before'
          % (var + ('_neg' if neg else ''), len(edges), bad, cnt_bad, min(holds) * 1e12 if holds else float('nan'), min(setups) * 1e9 if setups else float('nan')))


if __name__ == '__main__':
    main()
