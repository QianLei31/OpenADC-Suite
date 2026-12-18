#!/usr/bin/env python3
"""Generate isnoisy ablation variants of sky130_sdm_tt_chop.scs.

Variants (inside ota1_chop only):
  inonly   : every device except MINP/MINN gets isnoisy=no -> input pair only
  noin     : only MINP/MINN get isnoisy=no                  -> all but input pair
  nosw     : chopper switch subckt devices (tg/tgsmall) isnoisy=no
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / 'sky130_sdm_tt_chop.scs'


def mark(line, noisy_yes):
    return line + ' ' if noisy_yes else line + ' isnoisy=no'


def build():
    import sys
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else SRC
    text = src.read_text()
    lines = text.splitlines()
    s = next(i for i, l in enumerate(lines) if l.startswith('subckt ota1_chop '))
    e = next(i for i, l in enumerate(lines) if l == 'ends ota1_chop')

    for variant in ['inonly', 'noin']:
        out = list(lines)
        for i in range(s + 1, e):
            l = lines[i]
            name = l.split(None, 1)[0]
            is_mos_or_r = name.startswith(('M', 'R', 'XCS', 'XCC'))
            if not is_mos_or_r:
                continue  # chopper XGI/XDO instances handled via subckt variant below
            is_input = name.startswith('MIN')
            noisy = is_input if variant == 'inonly' else not is_input
            out[i] = mark(l, noisy)
        (HERE / ('%s_%s.scs' % (src.stem, variant))).write_text('\n'.join(out) + '\n')
        print('wrote', variant)


if __name__ == '__main__':
    build()
