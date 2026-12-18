#!/usr/bin/env python3
"""Full-transistor SDM with the chopped OTA1 actually chopping.

Input: a chopped-OTA model file from build_chop_model.py (full SKY130 Spectre
projection: PDK cards + complete transistor SDM, where `ota1` is the static
straight-through wrapper around `ota1_chop`).

Output: same file with three edits, nothing else touched:
  1. int1 gains ports chp chpb; its OTA instance XA uses ota1_chop directly.
  2. sdm3 gains a transistor-level chop divider: dff0 toggle flip-flop
     (d = its own qb) clocked by p2b rising, i.e. at the END of the
     integration phase p2, so the swap lands in the hold interval
     (p2 falls at ~8.7 ns, p1 rises at ~16.5 ns after clk rise in the
     transistor phase generator). q/qb drive chp/chpb through `buf` cells.
     dff0 reset is the global rst (q = 0 during reset).
  3. XI1 passes chp chpb.
Capacitors (incl. the 0.91445 Ci1 compensation), switches, comparators,
DWA, phase generator, OTA2/OTA3 are unchanged transistor/MIM circuits.

Usage: python build_full_chop.py <chop_model.scs> [<out.scs>]
"""
from pathlib import Path
import re
import sys


def replace_once(text, old, new):
    assert text.count(old) == 1, (old, text.count(old))
    return text.replace(old, new)


def main():
    src = Path(sys.argv[1])
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else src.with_name(src.stem + '_fullchop.scs')
    text = src.read_text().replace('\r\n', '\n')

    head = re.search(r'(?m)^subckt int1 \(([^)]*)\)$', text)
    assert head and head.group(1).endswith(' op on'), 'unexpected int1 port list'
    text = replace_once(text, head.group(0), 'subckt int1 (%s chp chpb)' % head.group(1))

    s = text.index('subckt int1 (')
    e = text.index('\nends int1', s)
    body = text[s:e]
    body_new = replace_once(body, '\nXA (vss iref vdd an ap vcm on op) ota1 \n',
                            '\nXA (vss iref vdd an ap vcm on op chp chpb) ota1_chop\n')
    text = text[:s] + body_new + text[e:]

    s = text.index('subckt sdm3 (')
    e = text.index('\nends sdm3', s)
    body = text[s:e]
    xi1 = re.search(r'(?m)^XI1 \((.*) x1p x1n\) int1 $', body)
    assert xi1, 'unexpected XI1 line'
    body = body.replace(xi1.group(0), 'XI1 (%s x1p x1n chp chpb) int1' % xi1.group(1))
    body += ('\n// Chop divider (fs/2): toggles on p2b rising = end of integration phase p2.'
             '\nXCHFF (chqb p2b p2 rst chq chqb vdd vss) dff0'
             '\nXCHBP (chq chp vdd vss) buf'
             '\nXCHBN (chqb chpb vdd vss) buf')
    text = text[:s] + body + text[e:]

    assert text.count('ota1_chop\n') >= 1 and 'XCHFF' in text
    with open(out, 'w', encoding='ascii', newline='\n') as f:
        f.write(text)
    print('wrote', out)


if __name__ == '__main__':
    main()
