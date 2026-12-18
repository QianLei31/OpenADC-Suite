#!/usr/bin/env python3
"""Comparator memory (hysteresis) test: after a decision q=0 (input -25 mV), the
input steps to +v; find the smallest v that flips q at the next clock edge
(bisection), and the same for the opposite direction. Compares the default
cmpq (StrongARM outputs drive the NAND SR latch directly) with variants.
ngspice, SKY130. Usage: python cmp_hyst.py [corner temp vdd]"""
import sys

import numpy as np

import ct_quant_ng as Q
import ota_ng as o

BASE_LIB = o.LIB


def variant_subckts(p, kind):
    s = Q.subckts(p)
    m = o.mos
    if kind == 'buf':   # two inverters per side between the StrongARM and the SR latch
        inv = ['.subckt cinv a y vdd vss', m('XN', 'y', 'a', 'vss', 'vss', 'n', 1.0, 0.15, 1),
               m('XP', 'y', 'a', 'vdd', 'vdd', 'p', 2.0, 0.15, 1), '.ends cinv']
        s = s.replace('XS1 on qb q vdd vss nand2\nXS2 op q qb vdd vss nand2',
                      'XB1 on onb vdd vss cinv\nXB2 onb onbb vdd vss cinv\nXB3 op opb vdd vss cinv\nXB4 opb opbb vdd vss cinv\n'
                      'XS1 onbb qb q vdd vss nand2\nXS2 opbb q qb vdd vss nand2')
        s = '\n'.join(inv) + '\n' + s
    elif kind == 'inv1':   # one inverter per side + NOR SR latch (active-high set/reset)
        nor = ['.subckt cinv a y vdd vss', m('XN', 'y', 'a', 'vss', 'vss', 'n', 1.0, 0.15, 1),
               m('XP', 'y', 'a', 'vdd', 'vdd', 'p', 2.0, 0.15, 1), '.ends cinv',
               '.subckt nor2 a b y vdd vss', m('XN1', 'y', 'a', 'vss', 'vss', 'n', 1.0, 0.15, 1),
               m('XN2', 'y', 'b', 'vss', 'vss', 'n', 1.0, 0.15, 1), m('XP1', 'y', 'a', 'n1', 'vdd', 'p', 4.0, 0.15, 1),
               m('XP2', 'n1', 'b', 'vdd', 'vdd', 'p', 4.0, 0.15, 1), '.ends nor2']
        # on falls when inp > inn -> onb rises -> set q=1:  q = NOR(opb, qb), qb = NOR(onb, q)
        s = s.replace('XS1 on qb q vdd vss nand2\nXS2 op q qb vdd vss nand2',
                      'XB1 on onb vdd vss cinv\nXB3 op opb vdd vss cinv\n'
                      'XS1 opb qb q vdd vss nor2\nXS2 onb q qb vdd vss nor2')
        s = '\n'.join(nor) + '\n' + s
    assert kind == 'base' or 'XB1' in s, kind
    return s


def flips(p, kind, v, prev, head_extra, vdd=1.8):
    """prev = 0: first decision at -25 mV then +v; prev = 1: first +25 mV then -v.
    Returns True if q changes at the second edge."""
    cm = 0.9
    a0 = -25e-3 if prev == 0 else 25e-3
    a1 = v if prev == 0 else -v
    deck = ('* hyst\n%s\n%s\nVDD vdd 0 %g\n%s' % (o.LIB, variant_subckts(p, kind), vdd, head_extra) +
            'VIP inp 0 pwl(0 %g 60n %g 60.1n %g)\nVIN inn 0 pwl(0 %g 60n %g 60.1n %g)\n'
            % (cm + a0 / 2, cm + a0 / 2, cm + a1 / 2, cm - a0 / 2, cm - a0 / 2, cm - a1 / 2) +
            'VCLK clk 0 pulse(0 1.8 10n 100p 100p 40n 100n)\nXC inp inn clk q qb vdd 0 cmpq\n'
            '.control\nset wr_singlescale\noption reltol=1e-5\ntran 2p 160n 0 2p\nwrdata d.dat v(q)\n.endc\n.end\n')
    out, f = o._run(deck)
    a = np.array([[float(x) for x in l.split()] for l in f['d.dat'].splitlines() if l.strip()])
    t, q = a[:, 0], a[:, 1]
    q1 = np.interp(100e-9, t, q) > 0.9
    q2 = np.interp(150e-9, t, q) > 0.9
    assert q1 == bool(prev), 'first decision wrong'
    return q2 != q1


def threshold(p, kind, prev, head_extra='', lo=0.0, hi=20e-3, n=10, vdd=1.8):
    if not flips(p, kind, hi, prev, head_extra, vdd):
        return float('inf')
    for _ in range(n):
        mid = (lo + hi) / 2
        if flips(p, kind, mid, prev, head_extra, vdd):
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


if __name__ == '__main__':
    corner, temp, vdd = (sys.argv[1], float(sys.argv[2]), float(sys.argv[3])) if len(sys.argv) > 3 else ('tt', 27, 1.8)
    o.LIB = BASE_LIB.replace(' tt', ' ' + corner)
    extra = '.option temp=%g\n' % temp
    for kind in ('base', 'buf', 'inv1'):
        up = threshold(Q.DEFAULT, kind, 0, extra, vdd=vdd)
        dn = threshold(Q.DEFAULT, kind, 1, extra, vdd=vdd)
        print('%s %gC %gV  %-5s  after q=0 needs > +%.2f mV to flip, after q=1 needs < -%.2f mV  (hysteresis %.2f mV)'
              % (corner, temp, vdd, kind, up * 1e3, dn * 1e3, (up + dn) * 1e3), flush=True)
