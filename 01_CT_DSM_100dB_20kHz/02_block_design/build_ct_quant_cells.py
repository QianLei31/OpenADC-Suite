#!/usr/bin/env python3
"""Convert the CT comparator (ct_quant_ng: StrongARM + NAND SR latch) to Spectre
with selected-bin SKY130 cards, and write the DAC unit driver (inverter between
the vp / vn reference rails). Output: spectre/ctq_cells.scs
  ctq_sa    (inp inn clk op on vdd vss)          StrongARM latch
  ctq_nand2 (a b y vdd vss)
  ctq_inv   (a y vdd vss)
  ctq_cmpq  (inp inn clk q qb vdd vss)           q = 1 when inp > inn at the clk rising edge;
            SA outputs buffered by 2 inverters before the SR latch (no hysteresis)
  ctq_dacdrv(in out vhi vlo vdd vss)             out = vhi when in low, vlo when in high
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_ct_hybrid as b  # noqa: E402
import ct_quant_ng as Q  # noqa: E402
import ota_ng as o  # noqa: E402

DRV = dict(Wp=20.0, Wn=4.0)


def text():
    full = Q.subckts(Q.DEFAULT_BUF)
    keep, on = [], False
    for l in full.split('\n'):
        if l.startswith('.subckt ') and l.split()[1] in ('sa_cmp', 'nand2', 'cinv', 'cmpq'):
            on = True
        if on:
            keep.append(l)
        if l.startswith('.ends ') and on:
            on = False
    m = o.mos
    keep += ['.subckt dacdrv in out vhi vlo vdd vss',
             m('XP', 'out', 'in', 'vhi', 'vdd', 'p', DRV['Wp'], 0.15, max(1, round(DRV['Wp'] / 4))),
             m('XN', 'out', 'in', 'vlo', 'vss', 'n', DRV['Wn'], 0.15, max(1, round(DRV['Wn'] / 4))),
             '.ends dacdrv']
    return '\n'.join(keep)


def main():
    b.RENAME.clear()
    b.RENAME.update({'sa_cmp': 'ctq_sa', 'nand2': 'ctq_nand2', 'cinv': 'ctq_inv', 'cmpq': 'ctq_cmpq', 'dacdrv': 'ctq_dacdrv'})
    block, names = b.convert(text())
    out = HERE / 'spectre' / 'ctq_cells.scs'
    out.write_text('// CT quantizer comparator + DAC unit driver (ct_quant_ng.DEFAULT, DRV %s)\n' % DRV + block,
                   encoding='ascii', newline='\n')
    print('wrote', out, 'cards', names)


if __name__ == '__main__':
    main()
