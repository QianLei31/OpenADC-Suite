#!/usr/bin/env python3
"""Split chopper-switch noise from input-pair noise for a chopped model.

Variants (isnoisy marking):
  minonly : ONLY MINP/MINN noisy; support devices, passives AND the
            tg/tgsmall switch devices all silent.
  swonly  : ONLY the tg/tgsmall switch devices noisy; everything in
            ota1_chop silent (including MINP/MINN).

Usage: build_switch_noise_ablation.py <model.scs>
Outputs <stem>_minonly.scs and <stem>_swonly.scs next to the source.
"""
from pathlib import Path
import sys


def mark_silent(line):
    return line if 'isnoisy=' in line else line + ' isnoisy=no'


def build(src):
    text = src.read_text()
    lines = text.splitlines()

    ota_s = next(i for i, l in enumerate(lines) if l.startswith('subckt ota1_chop '))
    ota_e = next(i for i, l in enumerate(lines) if l == 'ends ota1_chop')

    def in_switch_subckt(idx):
        # find enclosing subckt header
        j = idx
        while j >= 0 and not lines[j].startswith('subckt '):
            j -= 1
        return j >= 0 and lines[j].startswith(('subckt tg ', 'subckt tgsmall '))

    minonly = list(lines)
    swonly = list(lines)
    for i, l in enumerate(lines):
        name = l.split(None, 1)[0] if l.strip() else ''
        if in_switch_subckt(i) and name in ('MN', 'MP'):
            minonly[i] = mark_silent(l)  # switches silent in minonly
            # swonly: leave switches noisy
        elif ota_s < i < ota_e and name.startswith(('M', 'R', 'XCS', 'XCC')):
            is_input = name.startswith('MIN')
            if not is_input:
                minonly[i] = mark_silent(l)
            swonly[i] = mark_silent(l)  # everything in ota silent for swonly

    for tag, out in [('minonly', minonly), ('swonly', swonly)]:
        p = src.with_name('%s_%s.scs' % (src.stem, tag))
        p.write_text('\n'.join(out) + '\n')
        print('wrote', p)


if __name__ == '__main__':
    build(Path(sys.argv[1]))
