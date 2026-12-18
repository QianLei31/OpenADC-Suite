#!/usr/bin/env python3
"""Analyse the in-loop DAC probe (dreal_probe: ideal quantizer + transistor DWA /
sense-amp FF / drivers in the closed loop; python3.6, Typhoon).
Per cycle (window [n Ts + 0.1 Ts - 1 ns, (n+1) Ts + 0.1 Ts - 1 ns)):
  Q  = sum_k int (u_kp - fbp)/R - (u_kn - fbn)/R dt      differential DAC charge
  Qc = sum_k int (u_kp - fbp)/R + (u_kn - fbn)/R dt      common-mode DAC charge
regressed on [D, 1, dD, T] (D = sum(2 r_k - 1), T = unit transitions): the T term
is the in-loop ISI. Also the virtual-ground glitch (fbp - fbn and CM) around the
DAC edge vs T."""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, '$PROJECT_ROOT/CT_DSM_100dB_20kHz/virtuoso/scripts')
from psf_ascii import read_psf  # noqa: E402

TS = 1 / 5.12e6
R = 7 * 5100.0


def main():
    d = read_psf(Path('/tmp/sim_work/CT_DSM_100dB_20kHz/review_ct/dreal_probe/psf/tran.tran.tran'))
    t = d['time']
    n0, n1 = 6, int(t[-1] / TS) - 2
    rows = []
    for n in range(n0, n1):
        a, b = n * TS + 0.1 * TS - 1e-9, (n + 1) * TS + 0.1 * TS - 1e-9
        m = (t >= a) & (t <= b)
        tt = t[m]
        qp = sum(np.trapz((d['u%dp' % k][m] - d['fbp'][m]) / R, tt) for k in range(1, 8))
        qn = sum(np.trapz((d['u%dn' % k][m] - d['fbn'][m]) / R, tt) for k in range(1, 8))
        s = np.array([np.interp(a + 0.5 * TS, t, d['r%d' % k]) > 0.9 for k in range(1, 8)], int)
        # VG glitch in the first 5 ns after the DAC edge
        w = (t >= a) & (t <= a + 6e-9)
        vgd = d['fbp'][w] - d['fbn'][w]
        vgc = (d['fbp'][w] + d['fbn'][w]) / 2
        rows.append([qp - qn, qp + qn, s, np.ptp(vgd), np.ptp(vgc)])
    Q = np.array([r[0] for r in rows])
    Qc = np.array([r[1] for r in rows])
    S = np.array([r[2] for r in rows])
    D = (2 * S - 1).sum(1).astype(float)
    Sp = np.r_[S[:1], S[:-1]]
    T = np.abs(S - Sp).sum(1).astype(float)
    dD = D - (2 * Sp - 1).sum(1)
    A = np.c_[D, np.ones_like(D), dD, T]
    k = slice(1, None)
    c, *_ = np.linalg.lstsq(A[k], Q[k], rcond=None)
    r = Q[k] - A[k] @ c
    qu = c[0]
    print('cycles %d | unit charge %.4e C | dD %.3e (%.1f ps) | ISI T-term %.3e C = %.2f ppm of a unit (%.2f ps) | residual %.2f ppm rms'
          % (len(Q) - 1, qu, c[2], c[2] / (0.8 / R) * 1e12, c[3], c[3] / qu * 1e6, c[3] / (0.8 / R) * 1e12, np.sqrt(np.mean(r ** 2)) / abs(qu) * 1e6))
    cc, *_ = np.linalg.lstsq(np.c_[T, np.ones_like(T), D][k], Qc[k], rcond=None)
    print('CM charge per transition %.3e C (%.1f ppm of a unit), per D %.3e C' % (cc[0], cc[0] / qu * 1e6, cc[2]))
    vgd = np.array([r[3] for r in rows]); vgc = np.array([r[4] for r in rows])
    print('VG glitch pp (first 6 ns): diff mean %.1f uV (corr with T %.2f) | CM mean %.1f uV (corr with T %.2f)'
          % (vgd.mean() * 1e6, np.corrcoef(vgd, T)[0, 1], vgc.mean() * 1e6, np.corrcoef(vgc, T)[0, 1]))


if __name__ == '__main__':
    main()
