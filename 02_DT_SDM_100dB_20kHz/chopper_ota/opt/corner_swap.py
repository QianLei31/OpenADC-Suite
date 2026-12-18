#!/usr/bin/env python3
"""Make a process-corner copy of a Spectre netlist built on the TT projection.

The SKY130 corner projections (models/sky130_sdm_<corner>.scs) differ from TT
only in the top-level `parameters` lines (sw_vth0, tox, cd, junction cj ...);
all model cards are identical. This swaps those lines in the target by name.
Optionally sets the chop clock generator supply (XCHOP ... vdd=) for VDD corners.

Usage: python3 corner_swap.py <corner_models.scs> <in.scs> <out.scs> [chop_vdd]
"""
import re
import sys


def main():
    corner_file, src, dst = sys.argv[1:4]
    chop_vdd = sys.argv[4] if len(sys.argv) > 4 else None
    corner = {m.group(1): m.group(0) for m in
              re.finditer(r'(?m)^parameters (\S+)=\(.*\)$', open(corner_file).read().replace('\r\n', '\n'))}
    text = open(src).read().replace('\r\n', '\n')
    n = 0

    def swap(m):
        nonlocal n
        if m.group(1) in corner:
            n += 1
            return corner[m.group(1)]
        return m.group(0)
    text = re.sub(r'(?m)^parameters (\S+)=\(.*\)$', swap, text)
    assert n == len(corner), (n, len(corner))
    if chop_vdd:
        text, k = re.subn(r'(?m)^(XCHOP \(clk chp chpb\) chop_gen\S*.*?)$', r'\1 vdd=%s' % chop_vdd, text)
        assert k == 1, k
    with open(dst, 'w', newline='\n') as f:
        f.write(text)
    print('wrote %s (%d corner parameters%s)' % (dst, n, ', chop vdd=%s' % chop_vdd if chop_vdd else ''))


if __name__ == '__main__':
    main()
