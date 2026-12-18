#!/usr/bin/env python3
"""Split variants of the full-transistor CT netlist (python3.6, Typhoon) to locate
the HD2 of the full loop:
  qreal : transistor quantizer (level shift + 7 comparators + encoder) -> code ->
          ideal thermometer NRZ DAC + ideal ELD source (dac3_nrz, as in ct_hybrid2_core)
  dreal : ideal sampled quantizer (qtherm_va: thermometer + binary at 1.8 V, n*Ts) ->
          transistor DWA, retiming flip-flops, unit drivers, unit and ELD resistors
The four OTAs, integrator reset TGs and the rest are identical to ct_full_core.
Usage: python3 build_ct_split.py <ct_full_core.scs>  (writes next to it)"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
QTHERM = r'''`include "constants.vams"
`include "disciplines.vams"
// Ideal sampled 3-bit quantizer with logic outputs for the transistor DWA:
// thermometer q1..q7 (q_k = [y > (2k-8) vref/7]) and binary b2 b1 b0 of the count,
// sampled at n/fs, 1.8 V levels, edges tr.
module qtherm_va(sp, sn, q1, q2, q3, q4, q5, q6, q7, b2, b1, b0);
inout sp, sn, q1, q2, q3, q4, q5, q6, q7, b2, b1, b0;
electrical sp, sn, q1, q2, q3, q4, q5, q6, q7, b2, b1, b0;
parameter real fs = 5.12e6, vref = 0.8, vdd = 1.8, tr = 50p;
integer c, t1, t2, t3, t4, t5, t6, t7;
real y;
analog begin
  @(initial_step) begin c = 4; t1 = 1; t2 = 1; t3 = 1; t4 = 1; t5 = 0; t6 = 0; t7 = 0; end
  @(timer(1/fs, 1/fs)) begin
    y = V(sp, sn);
    t1 = (y > -6*vref/7); t2 = (y > -4*vref/7); t3 = (y > -2*vref/7); t4 = (y > 0);
    t5 = (y > 2*vref/7); t6 = (y > 4*vref/7); t7 = (y > 6*vref/7);
    c = t1 + t2 + t3 + t4 + t5 + t6 + t7;
  end
  V(q1) <+ vdd*transition(t1, 0, tr, tr); V(q2) <+ vdd*transition(t2, 0, tr, tr);
  V(q3) <+ vdd*transition(t3, 0, tr, tr); V(q4) <+ vdd*transition(t4, 0, tr, tr);
  V(q5) <+ vdd*transition(t5, 0, tr, tr); V(q6) <+ vdd*transition(t6, 0, tr, tr);
  V(q7) <+ vdd*transition(t7, 0, tr, tr);
  V(b2) <+ vdd*transition(c/4, 0, tr, tr); V(b1) <+ vdd*transition((c/2)%2, 0, tr, tr);
  V(b0) <+ vdd*transition(c%2, 0, tr, tr);
end
endmodule
'''


def main():
    src = Path(sys.argv[1])
    lines = src.read_text().split('\n')
    R0 = float(re.search(r'^RIN1 \(im fbp\) resistor r=(\S+)', src.read_text(), re.M).group(1))
    Rf, eld = 100e3, None
    rel = re.search(r'^REL1P \(u1p sgn\) resistor r=(\S+)', src.read_text(), re.M)
    eld = 7 * Rf / float(rel.group(1))
    dac_lines = ['// ideal thermometer NRZ DAC + ideal ELD (as in ct_hybrid2_core)',
                 'subckt dac3_nrz (cm code dn dp fn fp)'] + \
        ['RU%dP (d%dp fp) resistor r=%.12g\nRU%dN (d%dn fn) resistor r=%.12g' % (i, i, 7 * R0, i, i, 7 * R0) for i in range(7)] + \
        ['DRIVER (code cm dp dn d0p d0n d1p d1n d2p d2n d3p d3n d4p d4n d5p d5n d6p d6n) dac_driver_va', 'ends dac3_nrz',
         'DAC (cm code dn dp fbn fbp) dac3_nrz',
         'RELN (dp sgn) resistor r=%.12g' % (Rf / eld), 'RELP (dn sgp) resistor r=%.12g' % (Rf / eld)]
    dac_real = re.compile(r'^(XDWA|XRT\d|XDRP\d|XDRN\d|RU\dP|RU\dN|REL\dP|REL\dN) ')
    q_real = re.compile(r'^(RQA\d|RQB\d|IQA\d|IQB\d|XQC\d|XE\d+) ')
    # qreal: drop the transistor DAC path, add the ideal DAC (code from the transistor encoder)
    qr = [l for l in lines if not dac_real.match(l)]
    k = next(i for i, l in enumerate(qr) if l.startswith('// code for the SNDR runner'))
    qr = qr[:k] + dac_lines + qr[k:]
    (src.parent / src.name.replace('.scs', '_qreal.scs')).write_text('\n'.join(qr))
    # dreal: drop the transistor quantizer, add the ideal logic-level quantizer
    dr = [l for l in lines if not q_real.match(l)]
    k = next(i for i, l in enumerate(dr) if l.startswith('// DWA (DT dwa7)'))
    va = src.parent.resolve() / 'qtherm_va.va'
    va.write_text(QTHERM)
    dr = dr[:k] + ['ahdl_include "%s"' % va,
                   'QIDEAL (ysp ysn q1 q2 q3 q4 q5 q6 q7 b2 b1 b0) qtherm_va'] + dr[k:]
    (src.parent / src.name.replace('.scs', '_dreal.scs')).write_text('\n'.join(dr))
    print('R0 %.1f eld %.6f | qreal removed %d lines, dreal removed %d lines'
          % (R0, eld, len(lines) - len(qr) + len(dac_lines), len(lines) - len(dr) + 2))


if __name__ == '__main__':
    main()
