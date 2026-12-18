#!/usr/bin/env python3
"""Set the first-integrator feedback capacitor Ci1 in the full-transistor
netlist (subckt int1: XCI1P_* on->ap, XCI1N_* op->an), using the same MIM
unit rule as full_sdm/build_sdm.py cap():
  count = ceil(C/0.8pF), side = sqrt(C/count/2fF) - 0.15 um.
Nothing else is changed.

Usage: python3 set_ci1.py <in.scs> <out.scs> <Ci_pF>
"""
import math
import re
import sys


def units(name, p, n, value):
    count = max(1, math.ceil(value / .8e-12 - 1e-9))
    side = math.sqrt(value / count / 2e-15) - .15
    return ['X%s_%d (%s %s) sky130_fd_pr__cap_mim_m3_1 w=%.12g l=%.12g' % (name, i, p, n, side, side)
            for i in range(count)], count, side


def main():
    src, dst, ci_pf = sys.argv[1], sys.argv[2], float(sys.argv[3])
    text = open(src).read().replace('\r\n', '\n')
    s = text.index('subckt int1 (')
    e = text.index('\nends int1', s)
    lines = text[s:e].split('\n')
    old = [l for l in lines if re.match(r'^XCI1[PN]_\d+ ', l)]
    body = [l for l in lines if not re.match(r'^XCI1[PN]_\d+ ', l)]
    newp, count, side = units('CI1P', 'on', 'ap', ci_pf * 1e-12)
    newn, _, _ = units('CI1N', 'op', 'an', ci_pf * 1e-12)
    # insert right after the OTA instance line (XA ...)
    ia = next(i for i, l in enumerate(body) if l.startswith('XA '))
    body = body[:ia + 1] + newp + newn + body[ia + 1:]
    text = text[:s] + '\n'.join(body) + text[e:]
    with open(dst, 'w', newline='\n') as f:
        f.write(text)
    print('replaced %d old Ci1 unit lines with %d x 2 units, side %.6g um (%.4g pF per side)'
          % (len(old), count, side, count * 2e-15 * (side + .15) ** 2 * 1e12))


if __name__ == '__main__':
    main()
