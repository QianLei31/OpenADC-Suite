#!/usr/bin/env python3
"""Extended per-cycle analysis of an int1_error_probe run (python3.6, Typhoon).

Reads <run>/psf (vip vin x1p x1n xdut.p1 xdut.p2 q1..q7; in the hybrid/additive
sdm3 the DAC units are q_k directly, no DWA). Per cycle n:
  u = differential input at p1 fall, s_k = unit states during p2, D = sum(2 s_k - 1),
  dx1 = x1[n+1] - x1[n].
Linear model dx1 ~ [u, D, 1]; the residual is then fitted jointly on physically
motivated terms: chopper parity c = (-1)^n and c*u, c*D; cubic terms of the
per-unit bottom-plate steps (u^3, u^2 D, u D^2, D^3), even terms (u^2, uD, D^2),
memory terms (D[n-1], unit transitions T = sum |s_k[n] - s_k[n-1]|, T*u).
Prints the rms each term explains (in the joint fit) and the remaining residual.
Usage: python3 int1_probe_ext.py <run dir> [<run dir> ...]"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, '$PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/scripts')
from psf_ascii import read_psf  # noqa: E402


def cycles(run):
    d = read_psf(next((Path(run) / 'psf').glob('tran*.tran')))
    t, p1, p2 = d['time'], d['xdut.p1'], d['xdut.p2']
    fall = np.flatnonzero((p1[:-1] > 0.9) & (p1[1:] <= 0.9))
    tf = t[fall] + (p1[fall] - 0.9) / (p1[fall] - p1[fall + 1]) * (t[fall + 1] - t[fall])
    tf = tf[tf > 1.2e-6]
    u = np.interp(tf, t, d['vip'] - d['vin'])
    ud = np.interp(tf + 1e-9, t, d['vip'] - d['vin']) - np.interp(tf - 1e-9, t, d['vip'] - d['vin'])
    dudt = ud / 2e-9
    x1 = np.interp(tf - 2e-9, t, d['x1p'] - d['x1n'])
    rise = t[np.flatnonzero((p2[:-1] <= 0.9) & (p2[1:] > 0.9))]
    S = []
    for x in tf:
        r = rise[rise > x]
        tm = r[0] + 40e-9 if len(r) else np.nan
        S.append([np.interp(tm, t, d['q%d' % k]) > 0.9 for k in range(1, 8)])
    S = np.array(S, float)
    return u[:-1], S[:-1], x1[1:] - x1[:-1], dudt[:-1]


def analyse(run):
    u, S, dx, g = cycles(run)
    D = (2 * S - 1).sum(1)
    v = D / 7 * 0.8                      # DAC value (V, differential)
    q = v - u                            # quantisation-error-like, weakly correlated with u
    n = np.arange(len(u))
    c = (-1.0) ** n
    Dp = np.r_[D[0], D[:-1]]
    T = np.r_[0, np.abs(np.diff(S, axis=0)).sum(1)]
    A = np.c_[u, D, np.ones_like(u), g]
    k, *_ = np.linalg.lstsq(A, dx, rcond=None)
    e = dx - A @ k
    feats = dict(c=c, cu=c * u, cq=c * q, u3=u ** 3, u2q=u ** 2 * q, uq2=u * q ** 2, q3=q ** 3,
                 u2=u ** 2, uq=u * q, q2=q ** 2, ug=u * g, u2g=u ** 2 * g, Dprev=Dp, T=T, Tu=T * u)
    names = list(feats)
    B = np.c_[[feats[x] - feats[x].mean() for x in names]].T
    cb, *_ = np.linalg.lstsq(B, e, rcond=None)
    r = e - B @ cb
    print('== %s: %d cycles, linear a_u %.6f b_D %.6f dudt %.3g s, residual %.2f uV rms -> after joint fit %.2f uV'
          % (Path(run).name, len(u), k[0], k[1], k[3], np.sqrt(np.mean(e ** 2)) * 1e6, np.sqrt(np.mean(r ** 2)) * 1e6))
    print('   ' + '  '.join('%s %.2f' % (x, np.sqrt(np.mean((cb[i] * B[:, i]) ** 2)) * 1e6) for i, x in enumerate(names)))
    # odd part in the loop: terms that survive differential symmetry and produce HD3
    print('   coef: ' + '  '.join('%s %.3g' % (x, cb[i]) for i, x in enumerate(names)))


if __name__ == '__main__':
    for r in sys.argv[1:]:
        try:
            analyse(r)
        except Exception as ex:  # noqa: BLE001
            print('== %s failed: %s' % (r, ex))
