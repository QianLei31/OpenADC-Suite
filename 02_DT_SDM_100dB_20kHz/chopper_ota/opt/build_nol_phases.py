#!/usr/bin/env python3
"""Replace subckt `phases` with a low-power non-overlapping clock generator.

Same port list as the original (vdd vss clk rst p1 p1b ps psb pq pqb p2 p2b
p1l p1lb) so nothing else in the SDM changes.

Core: cross-coupled NOR pair
    phi1 = NOR(clkb | rst, p2 guard-delayed)   -> p1 rises only after p2 is off
    phi2 = NOR(clk  | rst, p1l)                -> phi2 rises only after p1l is off
Derived from phi2: ps = phi2, pq = phi2 + Dq, p2 = phi2 + Dp.
p1l = p1 through two invbufs (bottom-plate switches open after top plates).
Low-power delay cell dly_lp: R + 0.1 pF MIM + long-channel weak inverter
(L = 2 um, N 0.42 / P 1.0 um: small crowbar current on the slow RC ramp)
+ small inverter; the original cells used a minimum inverter and an invbuf.
Output buffers (buf + invbuf) are the original ones: they drive the switches.

Usage: python3 build_nol_phases.py <in.scs> <out.scs> <cards_dir> Rq Rp Rg Rl
       (ohm: pq rise delay, p2 rise delay [dly_lr], p2->p1 guard and
        p1l->phi2 guard [dly_lp, falling edge])
"""
import json
import re
import sys

CARD_N = 'shared_n_4d5f1512275409'
CARD_P = 'shared_p_e7aa0cb56d067c'


def main():
    src, dst, cards = sys.argv[1:4]
    rq, rp, rg, rl = (float(x) for x in sys.argv[4:8])
    text = open(src).read().replace('\r\n', '\n')
    existing = set(re.findall(r'(?m)^model (\S+) ', text))
    blk = []
    for c in (CARD_N, CARD_P):
        if c not in existing:
            card = open('%s/%s.scs' % (cards, c)).read().split('\n', 1)[1].rstrip('\n')
            blk.append(card)
    mn = json.load(open('%s/%s.json' % (cards, CARD_N)))['instance_parameters']
    mp = json.load(open('%s/%s.json' % (cards, CARD_P)))['instance_parameters']
    blk += [
        'subckt invweak (a y vdd vss)',
        'MN (y a vss vss) %s %s' % (CARD_N, mn),
        'MP (y a vdd vdd) %s %s' % (CARD_P, mp),
        'ends invweak',
        'subckt dly_lp (a y vdd vss)',
        'parameters rdel=100k',
        'RD (a rc) resistor r=rdel',
        'XCD_0 (rc vss) sky130_fd_pr__cap_mim_m3_1 w=6.92106781187 l=6.92106781187',
        'X1 (rc n vdd vss) invweak',
        'X2 (n y vdd vss) inv',
        'ends dly_lp',
        # long-rise / short-fall variant: the weak inverter trips at ~0.7 V, so an
        # RC fall is slow (~0.96 RC) and an RC rise fast (~0.48 RC); invert first.
        'subckt dly_lr (a y vdd vss)',
        'parameters rdel=100k',
        'X0 (a ab vdd vss) inv',
        'RD (ab rc) resistor r=rdel',
        'XCD_0 (rc vss) sky130_fd_pr__cap_mim_m3_1 w=6.92106781187 l=6.92106781187',
        'X1 (rc n vdd vss) invweak',
        'X2 (n m vdd vss) inv',
        'X3 (m y vdd vss) inv',
        'ends dly_lr',
        'subckt phases (vdd vss clk rst p1 p1b ps psb pq pqb p2 p2b p1l p1lb)',
        'XC (clk clkb vdd vss) inv',
        'XO1 (clkb rst c1 vdd vss) or2',
        'XO2 (clk rst c2 vdd vss) or2',
        'XN1 (c1 g2 f1 vdd vss) nor2',
        'XN2 (c2 g1 f2 vdd vss) nor2',
        'XDL (p1l g1 vdd vss) dly_lp rdel=%g' % rl,
        'XB1 (f1 p1 vdd vss) buf',
        'XI1 (p1 p1b vdd vss) invbuf',
        'XL1 (p1 nlate vdd vss) invbuf',
        'XL2 (nlate p1l vdd vss) invbuf',
        'XL3 (p1l p1lb vdd vss) invbuf',
        'XBs (f2 ps vdd vss) buf',
        'XIs (ps psb vdd vss) invbuf',
        'XDQ (f2 dq vdd vss) dly_lr rdel=%g' % rq,
        'XBq (dq pq vdd vss) buf',
        'XIq (pq pqb vdd vss) invbuf',
        'XDP (f2 dp vdd vss) dly_lr rdel=%g' % rp,
        'XB2 (dp p2 vdd vss) buf',
        'XI2 (p2 p2b vdd vss) invbuf',
        'XDG (p2 g2 vdd vss) dly_lp rdel=%g' % rg,
        'ends phases',
    ]
    s = text.index('subckt phases (')
    e = text.index('\nends phases', s) + len('\nends phases')
    text = text[:s] + '\n'.join(blk) + text[e:]
    assert text.count('subckt phases (') == 1
    with open(dst, 'w', newline='\n') as f:
        f.write(text)
    print('wrote %s  Rq=%g Rp=%g Rg=%g Rl=%g' % (dst, rq, rp, rg, rl))


if __name__ == '__main__':
    main()
