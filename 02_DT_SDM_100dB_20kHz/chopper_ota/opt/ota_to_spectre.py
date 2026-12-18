#!/usr/bin/env python3
"""Convert the ngspice design OTA (ota_ng.subckts) into a Spectre block with
exact selected-bin model cards for every MOS geometry (make_bin_card.select_card
+ to_spectre, i.e. the project's compile_models/convert_models flow).

Output: one Spectre text containing
  - the model cards (deduplicated by content hash),
  - subckts <prefix>tgin / <prefix>tgd (chopper TGs),
  - subckt ota1_chop (same port list as the existing ota1_chop).
MIM caps use the existing sky130_fd_pr__cap_mim_m3_1 wrapper; resistors are
ideal `resistor` elements, as in the existing OTA netlists.
"""
from pathlib import Path
import json
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import make_bin_card as mbc  # noqa: E402
import ota_ng  # noqa: E402

UNITS = {'meg': 1e6, 'k': 1e3}


def num(s):
    m = re.fullmatch(r'([-+\d.eE]+)(meg|k)?', s, re.I)
    return float(m.group(1)) * UNITS.get((m.group(2) or '').lower(), 1)


def convert(params, prefix='d1b_'):
    text = ota_ng.subckts(params)
    cards = {}
    out = []
    for line in text.splitlines():
        t = line.split()
        if not t:
            continue
        if t[0] == '.subckt':
            name = t[1]
            if name in ('tgin', 'tgd'):
                name = prefix + name
            elif name == 'ota1c':
                name = 'ota1_chop'
            out.append('subckt %s (%s)' % (name, ' '.join(t[2:])))
        elif t[0] == '.ends':
            out.append('ends %s' % (prefix + t[1] if t[1] in ('tgin', 'tgd') else ('ota1_chop' if t[1] == 'ota1c' else t[1])))
        elif t[0].startswith('X') and len(t) > 5 and t[5].startswith('sky130_fd_pr__') and 'fet_01v8' in t[5]:
            kind = 'n' if 'nfet' in t[5] else 'p'
            kv = dict(x.split('=') for x in t[6:])
            geom = {k: float(kv[k]) for k in ['l', 'w', 'nf', 'ad', 'as', 'pd', 'ps']}
            mult = int(float(kv.get('mult', 1)))
            name, bin_name, bounds, model_text, delta, values = mbc.select_card(kind, geom)
            if name not in cards:
                cards[name] = mbc.to_spectre(model_text)[0]
            inst = mbc.instance_params(values, delta)
            if mult != 1:
                inst += ' m=%d' % mult
            out.append('M%s (%s) %s %s' % (t[0][1:], ' '.join(t[1:5]), name, inst))
        elif t[0].startswith('X') and len(t) > 3 and t[3] == 'sky130_fd_pr__cap_mim_m3_1':
            out.append('%s (%s %s) sky130_fd_pr__cap_mim_m3_1 %s' % (t[0], t[1], t[2], ' '.join(t[4:])))
        elif t[0].startswith('X'):
            sub = t[-1]
            if sub in ('tgin', 'tgd'):
                sub = prefix + sub
            out.append('%s (%s) %s' % (t[0], ' '.join(t[1:-1]), sub))
        elif t[0][0] == 'R':
            out.append('%s (%s %s) resistor r=%.12g' % (t[0], t[1], t[2], num(t[3])))
        else:
            raise ValueError('unhandled line: ' + line)
    return '\n'.join(list(cards.values()) + out) + '\n', sorted(cards)


def main():
    params = json.loads(Path(sys.argv[1]).read_text())
    dst = Path(sys.argv[2])
    block, names = convert(params)
    with open(dst, 'w', encoding='ascii', newline='\n') as f:
        f.write(block)
    print('wrote %s with %d model cards' % (dst, len(names)))


if __name__ == '__main__':
    main()
