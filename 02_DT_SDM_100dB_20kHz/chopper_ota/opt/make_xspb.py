#!/usr/bin/env python3
"""Replace the int1 bottom-plate sampling TGs XSP1..7 / XSN1..7 by bootstrapped NMOS
switches (python3.6, Typhoon). Same NMOS as the tg (16/0.15, nf 2, its selected-bin
card); the gates of the 7 switches of one side are driven by one bootstrap_cell (the int1
input bootstrap cell) that tracks samplep / samplen and is clocked by p1lb, like XBS.
Pure-switch result (swpure chainb_ref): tracking HD3 -161.8 dBc vs -103.9 dBc with the tg.
Usage: python3 make_xspb.py <in.scs> <out.scs>"""
import re
import sys
from pathlib import Path


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    text = src.read_text()
    mn = re.search(r'^subckt tg \(a b en enb vdd vss\)\nMN \(a en b vss\) (.*)$', text, re.M).group(1)
    # the int1 subckt that holds the XSP instances
    blk = None
    for m in re.finditer(r'^subckt (\S+) \(.*?^ends \1\s*$', text, re.M | re.S):
        if re.search(r'^XSP1 \(bp1 samplep p1l p1lb vdd vss\) tg', m.group(0), re.M):
            blk = m
            break
    assert blk, 'int1 block with XSP1 not found'
    body = blk.group(0)
    n = 0
    for side, node, g in (('P', 'samplep', 'gbxp'), ('N', 'samplen', 'gbxn')):
        pat = r'^XS%s(\d) \(b%s(\d) %s p1l p1lb vdd vss\) tg\s*$' % (side, side.lower(), node)
        body, k = re.subn(pat, lambda m: 'MSX%s%s (b%s%s %s %s vss) %s' % (side, m.group(1), side.lower(), m.group(2), g, node, mn), body, flags=re.M)
        assert k == 7, (side, k)
        n += k
    # one bootstrap cell per side, inserted before the first bootstrapped switch
    i = body.index('MSXP1 ')
    body = body[:i] + ('// bootstrapped XSP: one bootstrap_cell per side drives the 7 NMOS gates\n'
                       'XBCXP (vdd vss p1lb samplep gbxp) bootstrap_cell\nXBCXN (vdd vss p1lb samplen gbxn) bootstrap_cell\n') + body[i:]
    out = text[:blk.start()] + body + text[blk.end():]
    dst.write_text(out)
    print('%s: block %s, %d switches replaced -> %s' % (src.name, blk.group(1), n, dst.name))


if __name__ == '__main__':
    main()
