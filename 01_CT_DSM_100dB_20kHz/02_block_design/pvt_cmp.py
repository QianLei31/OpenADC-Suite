#!/usr/bin/env python3
"""PVT sweep of the CT quantizer comparator (ct_quant_ng.DEFAULT): decision delay at
50 / 5 / 0.5 / 0.05 mV overdrive and, for the 7-comparator quantizer with its
level shift, the measured thresholds (slow ramp up/down). ngspice, SKY130 corners."""
import sys

import numpy as np

import ct_quant_ng as Q
import ota_ng as o

BASE_LIB, BASE_HEAD = o.LIB, Q.head
CORNERS = [('tt', 27, 1.8), ('ss', 27, 1.8), ('ff', 27, 1.8), ('sf', 27, 1.8), ('fs', 27, 1.8),
           ('tt', -40, 1.8), ('tt', 125, 1.8), ('tt', 27, 1.62), ('tt', 27, 1.98), ('ss', 125, 1.62), ('ff', -40, 1.98)]


def patch(corner, temp, vdd):
    o.LIB = BASE_LIB.replace(' tt', ' ' + corner)
    Q.head = lambda p: BASE_HEAD(p).replace('VDD vdd 0 1.8', 'VDD vdd 0 %g\n.option temp=%g' % (vdd, temp))


def restore():
    o.LIB, Q.head = BASE_LIB, BASE_HEAD


def q_delay(p, overdrive, cm=0.9):
    """Decision delay to the latched output: first clock edge (10 ns) with -25 mV input
    sets q = 0, the input then steps to +overdrive and the second edge (110 ns) must
    flip q. Returns (t[q = 0.9 V rising] - t[clk = 0.9 V]) in ns."""
    deck = Q.head(p) + ('VIP inp 0 pwl(0 %g 60n %g 60.1n %g)\nVIN inn 0 pwl(0 %g 60n %g 60.1n %g)\n'
                        'VCLK clk 0 pulse(0 1.8 10n 100p 100p 40n 100n)\nXC inp inn clk q qb vdd 0 cmpq\n'
                        '.control\nset wr_singlescale\noption reltol=1e-5\ntran 2p 160n 0 2p\nwrdata d.dat v(q) v(clk)\n.endc\n.end\n'
                        % (cm - 12.5e-3, cm - 12.5e-3, cm + overdrive / 2, cm + 12.5e-3, cm + 12.5e-3, cm - overdrive / 2))
    out, f = o._run(deck)
    a = np.array([[float(x) for x in l.split()] for l in f['d.dat'].splitlines() if l.strip()])
    t, q, clk = a[:, 0], a[:, 1], a[:, 2]
    if np.interp(100e-9, t, q) > 0.9:
        return float('nan')          # first decision did not reset q
    tc = t[np.flatnonzero((t[:-1] > 100e-9) & (clk[:-1] < 0.9) & (clk[1:] >= 0.9))[0]]
    i = np.flatnonzero((t[:-1] > tc) & (q[:-1] < 0.9) & (q[1:] >= 0.9))
    return (t[i[0]] - tc) * 1e9 if len(i) else float('inf')


if __name__ == '__main__':
    full = '--thresholds' in sys.argv
    only = [a for a in sys.argv[1:] if not a.startswith('--')]
    corners = [c for c in CORNERS if not only or '%s_%d_%g' % c in only]
    th = Q.thresholds()
    print('%-16s | clk->q delay ns at 50 / 5 / 0.5 / 0.05 / 0.001 mV%s' % ('case', ' | threshold error up/down mV (cmp 1..7)' if full else ''))
    for c, tmp, v in corners:
        case = '%s %dC %.2fV' % (c, tmp, v)
        patch(c, tmp, v)
        try:
            dl = [q_delay(Q.DEFAULT, od) for od in (50e-3, 5e-3, 0.5e-3, 0.05e-3, 1e-6)]
            line = '%-16s | %s' % (case, ' '.join('%5.2f' % x for x in dl))
            if full:
                r = Q.threshold_test(Q.DEFAULT)
                line += ' | ' + ' '.join('%+.1f/%+.1f' % ((u - th[k]) * 1e3, (d - th[k]) * 1e3) for k, (u, d) in r.items())
            print(line, flush=True)
        except Exception as e:  # noqa: BLE001
            print('%-16s failed: %s' % (case, str(e)[:200]), flush=True)
        finally:
            restore()
