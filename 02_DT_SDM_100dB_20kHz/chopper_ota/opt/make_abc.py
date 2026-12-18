#!/usr/bin/env python3
"""E1-platform variants for the phi2 charge-transfer study (python3.6, Typhoon).
  xip<N> : XIP/XIN = N parallel original TGs (xip4 = candidate from switch_debug_20260929)
  dac<N> : every DAC TG (XVP/XVN/XNP/XNN 1..7) = N parallel original TGs
  rdac1k : a linear 1 kOhm resistor between each unit bottom plate and its two DAC TGs,
           so the phi2 current is set by a linear resistor (cf. G9: linear 1k switches)
Works on the first integrator subckt, int1_full (E1 platform) or int1 (full-transistor netlist).
Usage: python3 make_abc.py <in.scs> <out.scs> xip4|dac2|rdac1k [...]"""
import re
import sys
from pathlib import Path


def tgn(name, n):
    return 'subckt %s (a b en enb vdd vss)\n' % name + '\n'.join(
        'X%d (a b en enb vdd vss) tg' % i for i in range(n)) + '\nends %s' % name


def main():
    src, dst, mods = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
    text = src.read_text()
    # E1 netlists carry both int1 (behavioural) and int1_full (real); prefer int1_full
    m = (re.search(r'^subckt (int1_full) \(.*?^ends \1\s*$', text, re.M | re.S)
         or re.search(r'^subckt (int1) \(.*?^ends \1\s*$', text, re.M | re.S))
    body = m.group(0)
    extra = []
    for mod in mods:
        k = re.fullmatch(r'xip(\d+)', mod)
        if k:
            name = 'tg4_transfer' if k.group(1) == '4' else 'tg%s_transfer' % k.group(1)
            body, n = re.subn(r'^(XI[PN] \([^)]*\)) tg\s*$', r'\1 ' + name, body, flags=re.M)
            assert n == 2, n
            extra.append(tgn(name, int(k.group(1))))
            continue
        k = re.fullmatch(r'dac(\d+)', mod)
        if k:
            name = 'tg%s_dac' % k.group(1)
            body, n = re.subn(r'^(X[VN][PN][1-7] \([^)]*\)) tg\s*$', r'\1 ' + name, body, flags=re.M)
            assert n == 28, n
            extra.append(tgn(name, int(k.group(1))))
            continue
        assert mod == 'rdac1k', mod
        end = 'ends %s' % m.group(1)
        for side, dp, dn in (('p', 'XVP', 'XVN'), ('n', 'XNP', 'XNN')):
            for k in range(1, 8):
                for inst in (dp, dn):
                    body, n = re.subn(r'^(%s%d) \(b%s%d ' % (inst, k, side, k), r'\1 (b%sd%d ' % (side, k), body, flags=re.M)
                    assert n == 1, (inst, k)
                body = body.replace(end, 'RD%s%d (b%s%d b%sd%d) resistor r=1k\n%s' % (side.upper(), k, side, k, side, k, end))
    text = text[:m.start()] + body + text[m.end():]
    if extra:
        k = text.index('subckt sdm3 ')
        text = text[:k] + '\n'.join(extra) + '\n' + text[k:]
    dst.write_text(text)
    print('%s -> %s (%s, in %s)' % (src.name, dst.name, ','.join(mods), m.group(1)))


if __name__ == '__main__':
    main()
