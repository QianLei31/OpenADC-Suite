#!/usr/bin/env python3
"""Standalone NRZ DAC inter-symbol-interference test (python3.6, Typhoon).

7 unit drivers (ctq_dacdrv, vp 1.3 V / vn 0.5 V) with 7*Rin unit resistors into
ideal virtual grounds (0.9 V sources, currents saved), retimed at n*Ts + 0.1*Ts by
  A: dff0 (DT cell; q = inv(qb), as in ct_full_core)
  B: ctq_cmpq used as a sense-amplifier flip-flop (StrongARM + SR latch, symmetric q/qb)
Unit states come from an ideal DWA driven by a sine-modulated random 3-bit code.
Per cycle the differential charge Q[n] (window n*Ts+0.1Ts .. +Ts) is regressed on
[D, 1, dD, T] with D = sum(2 s_k - 1), dD = D[n] - D[n-1] (pure delay, harmless),
T = number of units that toggled (ISI: charge error proportional to transitions).
The ISI term relative to one unit's charge per cycle is the figure of merit.
Usage: python3 dac_isi_tb.py <A|B> [cycles]"""
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, '$PROJECT_ROOT/CT_DSM_100dB_20kHz/virtuoso/scripts')
from psf_ascii import read_psf  # noqa: E402

SPECTRE = '/eda/cadence/SPECTRE211/tools/bin/spectre'
TS = 1 / 5.12e6
RU = 7 * 5100.0


def states(n, seed=3):
    rng = np.random.RandomState(seed)
    k = np.arange(n)
    code = np.clip(np.round(3.5 + 2.8 * np.sin(2 * np.pi * 7 * k / n) + rng.normal(0, 1.0, n)), 0, 7).astype(int)
    S, ptr = np.zeros((n, 7), int), 0
    for i, c in enumerate(code):
        for j in range(c):
            S[i, (ptr + j) % 7] = 1
        ptr = (ptr + c) % 7
    return S


def pwl(bits, t0, tr=100e-12):
    w = ['0 %g' % (1.8 * bits[0])]
    for i in range(1, len(bits)):
        if bits[i] != bits[i - 1]:
            t = t0 + i * TS
            w += ['%.12g %g' % (t - tr / 2, 1.8 * bits[i - 1]), '%.12g %g' % (t + tr / 2, 1.8 * bits[i])]
    return 'wave=[%s]' % ' '.join(w)


def main():
    var = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 400
    S = states(n)
    run = Path('/tmp/sim_work/CT_DSM_100dB_20kHz/review_ct/dac_isi_%s' % var)
    run.mkdir(parents=True, exist_ok=True)
    hdr = ['simulator lang=spectre', 'global 0']
    body = [(HERE / 'sky130_tt_params_mim.scs').read_text(), (HERE / 'ct_full_cells_buf.scs').read_text()]
    s = ['VDDA (vdda 0) vsource dc=1.8', 'VREFP (vp 0) vsource dc=1.3', 'VREFN (vn 0) vsource dc=0.5',
         'VFBP (fbp 0) vsource dc=0.9', 'VFBN (fbn 0) vsource dc=0.9',
         'VDCLK (dclk 0) vsource type=pulse val0=0 val1=1.8 delay=%.12g rise=100p fall=100p width=%.12g period=%.12g' % (1.1 * TS - 50e-12, TS / 2 - 100e-12, TS),
         'VDCLKB (dclkb 0) vsource type=pulse val0=1.8 val1=0 delay=%.12g rise=100p fall=100p width=%.12g period=%.12g' % (1.1 * TS - 50e-12, TS / 2 - 100e-12, TS),
         'VRST (rstq 0) vsource dc=0']
    for k in range(7):
        b = S[:, k]
        s += ['VD%d (d%d 0) vsource type=pwl %s' % (k + 1, k + 1, pwl(b, 0.95 * TS)),
              'VDB%d (db%d 0) vsource type=pwl %s' % (k + 1, k + 1, pwl(1 - b, 0.95 * TS))]
        if var == 'A':
            s.append('XRT%d (d%d dclk dclkb rstq r%d rb%d vdda 0) dff0' % (k + 1, k + 1, k + 1, k + 1))
        else:
            s.append('XRT%d (d%d db%d dclk r%d rb%d vdda 0) ctq_cmpq' % (k + 1, k + 1, k + 1, k + 1, k + 1))
        s += ['XDRP%d (rb%d u%dp vp vn vdda 0) ctq_dacdrv' % (k + 1, k + 1, k + 1),
              'XDRN%d (r%d u%dn vp vn vdda 0) ctq_dacdrv' % (k + 1, k + 1, k + 1),
              'RU%dP (u%dp fbp) resistor r=%g' % (k + 1, k + 1, RU), 'RU%dN (u%dn fbn) resistor r=%g' % (k + 1, k + 1, RU)]
    stop = (n + 1.2) * TS
    s += ['simulatorOptions options reltol=1e-6 vabstol=1e-9 iabstol=1e-14 gmin=1e-15 temp=27 tnom=27',
          'tran tran stop=%.12g maxstep=20p errpreset=conservative method=gear2only' % stop,
          'save VFBP:p VFBN:p r1 rb1 u1p u1n dclk', 'saveOptions options save=selected', '']
    (run / 'input.scs').write_text('\n'.join(hdr + body + s))
    rc = subprocess.call([SPECTRE, '-64', 'input.scs', '+aps', '+mt=4', '-format', 'psfascii', '-raw', 'psf', '+log', 'spectre.log'],
                         cwd=str(run), stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    assert rc == 0, 'spectre rc %d (%s)' % (rc, run)
    d = read_psf(run / 'psf' / 'tran.tran.tran')
    t = d['time']
    # current into the virtual grounds = current out of the sources' p terminal (sign: flows 0.9 V node -> ground)
    ip, im = -d['VFBP:p'], -d['VFBN:p']
    Q = []
    for i in range(1, n):
        a, b = i * TS + 0.1 * TS, (i + 1) * TS + 0.1 * TS
        m = (t >= a) & (t <= b)
        Q.append(np.trapz(ip[m] - im[m], t[m]))
    Q = np.array(Q)
    # window j = [(j+1.1) Ts, (j+2.1) Ts) holds the output latched at the dclk edge (j+1.1) Ts = bit j
    Sd = S[0:n - 1]
    Sp = np.r_[S[:1], S[0:n - 2]]
    D = (2 * Sd - 1).sum(1).astype(float)
    Dprev = (2 * Sp - 1).sum(1).astype(float)
    T = np.abs(Sd - Sp).sum(1).astype(float)
    A = np.c_[D, np.ones_like(D), D - Dprev, T]
    c, *_ = np.linalg.lstsq(A[2:], Q[2:], rcond=None)
    r = Q[2:] - A[2:] @ c
    qunit = c[0]
    print('%s: %d cycles | charge per unit step %.4e C (ideal %.4e) | delay term %.3e C/unit (%.2f ps)'
          ' | ISI term %.3e C/transition = %.2f ppm of a unit (%.2f ps) | residual %.3e C rms (%.2f ppm)'
          % (var, n, qunit, 2 * 0.4 / RU * TS, c[2], c[2] / (0.8 / RU) * 1e12, c[3], c[3] / qunit * 1e6,
             c[3] / (0.8 / RU) * 1e12, np.sqrt(np.mean(r ** 2)), np.sqrt(np.mean(r ** 2)) / qunit * 1e6))
    # edge timing of unit 1: q/qb skew and rise/fall asymmetry after dclk
    tc = t[np.flatnonzero((d['dclk'][:-1] < 0.9) & (d['dclk'][1:] >= 0.9))]

    def lag(sig, rising):
        v = d[sig]
        idx = np.flatnonzero((v[:-1] < 0.9) & (v[1:] >= 0.9)) if rising else np.flatnonzero((v[:-1] >= 0.9) & (v[1:] < 0.9))
        te = t[idx]
        out = []
        for x in te:
            p = tc[tc <= x]
            if len(p) and x - p[-1] < 5e-9:
                out.append(x - p[-1])
        return np.mean(out) * 1e12 if out else float('nan')
    print('   unit-1 delays after dclk (ps): r rise %.1f fall %.1f | rb rise %.1f fall %.1f | u1p rise(vp) %.1f fall %.1f | u1n rise %.1f fall %.1f'
          % (lag('r1', True), lag('r1', False), lag('rb1', True), lag('rb1', False),
             lag('u1p', True), lag('u1p', False), lag('u1n', True), lag('u1n', False)))


if __name__ == '__main__':
    main()
