#!/usr/bin/env python3
"""In-loop DAC probe analysis v2 (python3.6, Typhoon). Usage: python3 dreal_probe_analyse2.py <run dir>
Uses the driver output voltages only (u_kp, u_kn), not the virtual ground, so the
finite-GBW virtual-ground ripple of the loop does not enter:
  A[n]  = sum_k int (u_kp - u_kn) dt   differential DAC volt-seconds of cycle n
  C[n]  = sum_k int (u_kp + u_kn - 1.8) dt   common-mode volt-seconds
Regressed on [D, 1, dD, T]; T = unit transitions (DWA: T = 7 - |D[n] + D[n-1]|/2).
Also: virtual-ground CM / DM volt-seconds vs T (CM -> DM conversion check)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, '$PROJECT_ROOT/CT_DSM_100dB_20kHz/virtuoso/scripts')
from psf_ascii import read_psf  # noqa: E402

TS = 1 / 5.12e6


def main():
    d = read_psf(Path(sys.argv[1]) / 'psf' / 'tran.tran.tran')
    t = d['time']
    rows = []
    for n in range(6, int(t[-1] / TS) - 2):
        a, b = n * TS + 0.1 * TS - 1e-9, (n + 1) * TS + 0.1 * TS - 1e-9
        # uniform 10 ps grid: trapz on the raw adaptive grid with a hard mask misplaces the
        # window edges (steps up to 1 ns) and produced a spurious 4000 ppm residual
        g = np.arange(a, b, 10e-12)
        f = lambda nm: np.interp(g, t, d[nm])  # noqa: E731
        A = sum(np.trapz(f('u%dp' % k) - f('u%dn' % k), g) for k in range(1, 8))
        C = sum(np.trapz(f('u%dp' % k) + f('u%dn' % k) - 1.8, g) for k in range(1, 8))
        s = np.array([np.interp(a + 0.5 * TS, t, d['r%d' % k]) > 0.9 for k in range(1, 8)], int)
        vd = np.trapz(f('fbp') - f('fbn'), g)
        vc = np.trapz(f('fbp') + f('fbn') - 1.8, g)
        rows.append((A, C, s, vd, vc))
    A = np.array([r[0] for r in rows]); C = np.array([r[1] for r in rows]); S = np.array([r[2] for r in rows])
    VD = np.array([r[3] for r in rows]); VC = np.array([r[4] for r in rows])
    D = (2 * S - 1).sum(1).astype(float)
    Sp = np.r_[S[:1], S[:-1]]
    T = np.abs(S - Sp).sum(1).astype(float)
    dD = D - (2 * Sp - 1).sum(1)
    k = slice(1, None)
    unit = 0.8 * TS
    Dp = (2 * Sp - 1).sum(1).astype(float)
    X = np.c_[D, np.ones_like(D), dD, T]
    c, *_ = np.linalg.lstsq(X[k], A[k], rcond=None)
    r = A[k] - X[k] @ c
    print('%s: %d cycles, D range %d..%d, corr(T,D) %.2f corr(T,|D|) %.2f'
          % (Path(sys.argv[1]).name, len(A) - 1, D.min(), D.max(), np.corrcoef(T, D)[0, 1], np.corrcoef(T, np.abs(D))[0, 1]))
    print('  driver DM area: per D %.5e (ideal %.5e, %+.3f%%) | dD %.1f ps | ISI %.3f ppm of unit (%.3f ps) | resid %.3f ppm rms'
          % (c[0], unit, (c[0] / unit - 1) * 100, c[2] / 0.8 * 1e12, c[3] / unit * 1e6, c[3] / 0.8 * 1e12,
             np.sqrt(np.mean(r ** 2)) / unit * 1e6))
    cc, *_ = np.linalg.lstsq(np.c_[T, np.ones_like(T), D][k], C[k], rcond=None)
    print('  driver CM area per transition %.3e V s (%.0f ps at -0.8 V) | per D %.3e' % (cc[0], -cc[0] / 0.8 * 1e12, cc[2]))
    cv, *_ = np.linalg.lstsq(X[k], VD[k], rcond=None)
    print('  VG DM area: per D %.3e, dD %.3e, T %.3e V s' % (cv[0], cv[2], cv[3]))
    cm, *_ = np.linalg.lstsq(np.c_[T, np.ones_like(T), D][k], VC[k], rcond=None)
    print('  VG CM area per transition %.3e V s, per D %.3e' % (cm[0], cm[2]))


if __name__ == '__main__':
    main()
