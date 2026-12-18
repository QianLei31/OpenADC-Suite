#!/usr/bin/env python3
"""CT 3-bit quantizer design harness (ngspice, SKY130 tt).

Full-scale input y = ysp - ysn (active summer, gain 1), CM 0.9 V, thresholds
T_k = (2k-8)*Vunit, Vunit = 0.8/7 (k = 1..7) -> 0, +/-0.229, +/-0.457, +/-0.686 V.
Threshold generation: on each side a 4-tap resistor ladder centred on the summer
output, driven by a matched current source (top) / sink (bottom):
   t3 = y + 1.5 dV, t2 = y + 0.5 dV, t1 = y - 0.5 dV, t0 = y - 1.5 dV,  dV = 2*Vunit
   (R between outer and inner taps, R/2 from each inner tap to the summer output)
Comparator k compares a p-side tap with an n-side tap: decision y >= (i-j)*dV.
At the decision point both comparator inputs sit at ~0.9 V, so the StrongARM
needs no linear range.
Comparator: StrongARM latch + NAND SR latch, clocked at n*Ts.
"""
import math
import sys

import numpy as np

sys.path.insert(0, r'E:/analog_Design/sdm_100dB_20kHz/chopper_ota/opt')
import ota_ng as o  # noqa: E402

VUNIT = 0.8 / 7
DV = 2 * VUNIT
# comparator k: (p-side tap, n-side tap) with (ip - jn) * dV = T_k, taps index 0..3 = -1.5..+1.5 dV
TAPS = {1: (0, 3), 2: (0, 2), 3: (0, 1), 4: (1, 1), 5: (2, 1), 6: (3, 1), 7: (3, 0)}
OFFS = [-1.5, -0.5, 0.5, 1.5]


def thresholds():
    return {k: (OFFS[i] - OFFS[j]) * -1 * DV for k, (i, j) in TAPS.items()}


DEFAULT = dict(Win=8.0, Lin=0.5, Wtail=4.0, Wln=2.0, Wlp=4.0, Wpre=2.0, Wsr=1.0, Iladder=5e-6)
DEFAULT_BUF = dict(DEFAULT, sr_buf=True)   # 2026-09-28: inverter buffers before the SR latch (no hysteresis)


def subckts(p):
    m = o.mos
    L = ['.subckt sa_cmp inp inn clk op on vdd vss',
         m('XT', 'tail', 'clk', 'vss', 'vss', 'n', p['Wtail'], 0.15, max(1, round(p['Wtail'] / 2))),
         m('XIP', 'dx', 'inp', 'tail', 'vss', 'n', p['Win'], p['Lin'], max(1, round(p['Win'] / 4))),
         m('XIN', 'dy', 'inn', 'tail', 'vss', 'n', p['Win'], p['Lin'], max(1, round(p['Win'] / 4))),
         m('XNL1', 'on', 'op', 'dx', 'vss', 'n', p['Wln'], 0.15, 1),
         m('XNL2', 'op', 'on', 'dy', 'vss', 'n', p['Wln'], 0.15, 1),
         m('XPL1', 'on', 'op', 'vdd', 'vdd', 'p', p['Wlp'], 0.15, 1),
         m('XPL2', 'op', 'on', 'vdd', 'vdd', 'p', p['Wlp'], 0.15, 1),
         m('XPC1', 'on', 'clk', 'vdd', 'vdd', 'p', p['Wpre'], 0.15, 1),
         m('XPC2', 'op', 'clk', 'vdd', 'vdd', 'p', p['Wpre'], 0.15, 1),
         m('XPC3', 'dx', 'clk', 'vdd', 'vdd', 'p', p['Wpre'], 0.15, 1),
         m('XPC4', 'dy', 'clk', 'vdd', 'vdd', 'p', p['Wpre'], 0.15, 1),
         '.ends sa_cmp',
         '.subckt nand2 a b y vdd vss',
         m('XN1', 'y', 'a', 'n1', 'vss', 'n', p['Wsr'], 0.15, 1), m('XN2', 'n1', 'b', 'vss', 'vss', 'n', p['Wsr'], 0.15, 1),
         m('XP1', 'y', 'a', 'vdd', 'vdd', 'p', 2 * p['Wsr'], 0.15, 1), m('XP2', 'y', 'b', 'vdd', 'vdd', 'p', 2 * p['Wsr'], 0.15, 1),
         '.ends nand2',
         # op/on precharge high; the side whose input is higher pulls its OUTPUT node low:
         # inp > inn -> on falls (XIP discharges dx -> on). q = 1 when inp > inn.
         '.subckt cinv a y vdd vss',
         m('XN', 'y', 'a', 'vss', 'vss', 'n', 1.0, 0.15, 1), m('XP', 'y', 'a', 'vdd', 'vdd', 'p', 2.0, 0.15, 1),
         '.ends cinv',
         '.subckt cmpq inp inn clk q qb vdd vss',
         'XSA inp inn clk op on vdd vss sa_cmp']
    if p.get('sr_buf'):
        # two inverters per side isolate op/on from the NAND inputs, whose load depends on
        # the latch state (without them: 8.3 mV hysteresis at tt, cmp_hyst.py)
        L += ['XB1 on onb vdd vss cinv', 'XB2 onb onbb vdd vss cinv', 'XB3 op opb vdd vss cinv', 'XB4 opb opbb vdd vss cinv',
              'XS1 onbb qb q vdd vss nand2', 'XS2 opbb q qb vdd vss nand2']
    else:
        L += ['XS1 on qb q vdd vss nand2', 'XS2 op q qb vdd vss nand2']
    L += ['.ends cmpq',
         # quantizer: per-comparator level shift (equal R on both inputs of every comparator,
         # so the clock kickback is common-mode for each comparator), currents I_k = |T_k|/2/R
         '.subckt ctquant ysp ysn clk q1 q2 q3 q4 q5 q6 q7 vdd vss']
    R = p.get('Rls', 150e3)
    for k, T in sorted(thresholds().items()):
        I = abs(T) / 2 / R
        # comparator k decides ysp - ysn >= T:  a = ysp - T/2 (input +),  b = ysn + T/2 (input -)
        L.append('RA%d ysp a%d %g' % (k, k, R))
        L.append('RB%d ysn b%d %g' % (k, k, R))
        if I > 0:
            if T > 0:   # pull a below ysp (sink at a), push b above ysn (source into b)
                L += ['IA%d a%d vss %g' % (k, k, I), 'IB%d vdd b%d %g' % (k, k, I)]
            else:
                L += ['IA%d vdd a%d %g' % (k, k, I), 'IB%d b%d vss %g' % (k, k, I)]
        L.append('XC%d a%d b%d clk q%d qb%d vdd vss cmpq' % (k, k, k, k, k))
    L.append('.ends ctquant')
    return '\n'.join(L)


def head(p):
    return '* ct quantizer\n%s\n%s\nVDD vdd 0 1.8\n' % (o.LIB, subckts(p))


def threshold_test(p, span=1.0, ramp_s=400e-6, rsrc=1000.0, csrc=0.3e-12):
    """Slow differential ramp -span..+span (up) then back (down); clock 5.12 MHz.
    Summer output modelled as ideal source + rsrc + csrc per side.
    Returns the measured switching thresholds (up/down) of each comparator."""
    ts = 1 / 5.12e6
    deck = head(p) + ('VYP yps 0 pwl(0 %g %g %g %g %g)\nVYN yns 0 pwl(0 %g %g %g %g %g)\n'
                      % (0.9 - span / 2, ramp_s, 0.9 + span / 2, 2 * ramp_s, 0.9 - span / 2,
                         0.9 + span / 2, ramp_s, 0.9 - span / 2, 2 * ramp_s, 0.9 + span / 2) +
                      'RSP yps ysp %g\nRSN yns ysn %g\nCSP ysp 0 %g\nCSN ysn 0 %g\n' % (rsrc, rsrc, csrc, csrc) +
                      'VCLK clk 0 pulse(0 1.8 %g 100p 100p %g %g)\n' % (ts / 2, ts / 2 - 100e-12, ts) +
                      'XQ ysp ysn clk q1 q2 q3 q4 q5 q6 q7 vdd 0 ctquant\n'
                      '.control\nset wr_singlescale\noption reltol=1e-4\ntran 0.5n %g 0 0.5n\n'
                      'let yd=v(ysp)-v(ysn)\nwrdata th.dat yd v(q1) v(q2) v(q3) v(q4) v(q5) v(q6) v(q7) v(clk)\n.endc\n.end\n' % (2 * ramp_s))
    out, f = o._run(deck)
    if 'th.dat' not in f:
        raise RuntimeError(out[-2000:])
    a = np.array([[float(x) for x in l.split()] for l in f['th.dat'].splitlines() if l.strip()])
    t, yd, q, clk = a[:, 0], a[:, 1], a[:, 2:9], a[:, 9]
    # sample outputs just before each clock rising edge (decision of the previous edge)
    rise = np.flatnonzero((clk[:-1] < 0.9) & (clk[1:] >= 0.9))
    tr = t[rise]
    ydec = np.interp(tr, t, yd)                       # input at the decision instant
    qs = np.array([np.interp(tr + ts * 0.9, t, q[:, k]) > 0.9 for k in range(7)]).T   # latched result later in the cycle
    res = {}
    for k in range(7):
        up = (tr < ramp_s)
        dn = ~up
        def edge(sel):
            yy, qq = ydec[sel], qs[sel, k]
            i = np.flatnonzero(qq[1:] != qq[:-1])
            return float(np.mean([(yy[x] + yy[x + 1]) / 2 for x in i])) if len(i) else float('nan')
        res[k + 1] = (edge(up), edge(dn))
    return res


def delay_test(p, overdrive=1e-3, cm=0.9):
    """Single comparator: clock at 10 ns, input +overdrive: time from clk 0.9 V to q 0.9 V."""
    deck = head(p) + ('VIP inp 0 %g\nVIN inn 0 %g\nVCLK clk 0 pulse(0 1.8 10n 100p 100p 40n 100n)\n'
                      'XC inp inn clk q qb vdd 0 cmpq\n'
                      '.control\nset wr_singlescale\noption reltol=1e-5\ntran 5p 60n 0 5p\nwrdata d.dat v(q) v(clk) v(xc.op) v(xc.on)\n.endc\n.end\n'
                      % (cm + overdrive / 2, cm - overdrive / 2))
    out, f = o._run(deck)
    a = np.array([[float(x) for x in l.split()] for l in f['d.dat'].splitlines() if l.strip()])
    t, clk, op, on = a[:, 0], a[:, 2], a[:, 3], a[:, 4]
    tc = t[np.flatnonzero((clk[:-1] < 0.9) & (clk[1:] >= 0.9))[0]]
    lo = np.minimum(op, on)
    i = np.flatnonzero((t[:-1] > tc) & (lo[:-1] >= 0.9) & (lo[1:] < 0.9))
    return (t[i[0]] - tc) * 1e9 if len(i) else float('nan')

if __name__ == '__main__':
    p = DEFAULT
    th = thresholds()
    print('ideal thresholds:', {k: round(v, 4) for k, v in th.items()})
    for od in (50e-3, 5e-3, 0.5e-3):
        print('decision delay at %.1f mV overdrive: %.2f ns' % (od * 1e3, delay_test(p, od)))
    r = threshold_test(p)
    for k, (u, d) in r.items():
        print('cmp %d: ideal %+.4f V, measured up %+.4f down %+.4f (error %+.2f / %+.2f mV)' % (k, th[k], u, d, (u - th[k]) * 1e3, (d - th[k]) * 1e3))
