#!/usr/bin/env python3
"""CT platform with ALL loop amplifiers at transistor level (SKY130 tt):
OTA1-CT v2 (chopped), OTA2, OTA3 and the active-summer OTA (chopper switches
held static). Quantizer, NRZ DAC (+ELD source) remain ideal VA.

Summer (fully differential inverting summing amplifier, gain 1 to the quantizer):
  x_j,n -> Rs_j -> vinn(S), x_j,p -> Rs_j -> vinp(S), Rs_j = Rf/c_j, Rf = 100k
  ELD:  dp -> Reld -> vinn(S), dn -> Reld -> vinp(S), Reld = Rf/eld  (dp-dn = q[n-1] at n*Ts)
  Rf from voutp(S) to vinn(S) and voutn(S) to vinp(S)
  => y = V(ysp)-V(ysn) = c1 x1 + c2 x2 + c3 x3 - eld*q[n-1]
Writes spectre/ota_all.scs and spectre/ct_hybrid2_core_rin<k>.scs.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_ct_hybrid as b  # noqa: E402  (convert, VP, card selection)
import ota1ct_ng as t  # noqa: E402
import ota_lp_ng as L  # noqa: E402

BLOCKS = {  # name: (prefix, final subckt name, stage1 params, stage2 dict)
    'ota1': ('ct1_', 'ota1_ct', t.stage1(0.5, 1.0), t.BEST),
    'ota2': ('ct2_', 'ota2_ct') + L.lp(s1=0.1, i2_scale=0.33, Cc=3e-12, cc1scale=10, rz1=30e3),
    'ota3': ('ct3_', 'ota3_ct') + L.lp(s1=0.1, i2_scale=0.33, Cc=6e-12, cc1scale=10, rz1=100e3),
    'otas': ('cts_', 'otas_ct') + L.lp(s1=0.1, i2_scale=0.66, Cc=1e-12, cc1scale=10, Rz=3000.0, rz1=30e3),
}
# rz1 (2026-09-28): stage-1 CMFB zero resistor 3k -> 30k/100k; with 3k the CM loop of the
# low-power OTAs rang at ~1 MHz (summer: growing at ff -40C 1.98V), see sweep_lp_cm.py


def build_otas():
    cards, subs, params = {}, [], {}
    for nm, (pre, final, p1, q) in BLOCKS.items():
        b.RENAME.clear()
        b.RENAME.update({'tgin': pre + 'tgin', 'tgd': pre + 'tgd', 'ota1c': pre + 'stage1', 'ota1ct': final})
        block, names = b.convert(t.subckts(p1, q))
        lines = block.split('\n')
        # split cards (start with 'model ' and continue with '\\') from subckt text
        i, body = 0, []
        while i < len(lines):
            if lines[i].startswith('model '):
                j = i
                while lines[j].rstrip().endswith('\\'):
                    j += 1
                name = lines[i].split()[1]
                cards.setdefault(name, '\n'.join(lines[i:j + 1]))
                i = j + 1
            else:
                body.append(lines[i])
                i += 1
        subs.append('// ---- %s (%s)\n' % (final, nm) + '\n'.join(body))
        params[nm] = {'stage1': p1, 'stage2': q}
    return '\n'.join(list(cards.values())) + '\n' + '\n'.join(subs) + '\n', params


def core(rin):
    c, k = b.VP['c'], b.VP['eld']
    R, C = list(b.VP['R']), list(b.VP['C'])
    C[0] = C[0] * R[0] / rin
    R[0] = rin
    Rf = 100e3
    rs = [Rf / x for x in c]
    s = [
        '// ---- CT loop, all amplifiers transistor-level (build_ct_hybrid2.py)',
        'subckt dac3_nrz (cm code dn dp fn fp)',
    ] + ['RU%dP (d%dp fp) resistor r=%.12g\nRU%dN (d%dn fn) resistor r=%.12g' % (i, i, 7 * R[0], i, i, 7 * R[0]) for i in range(7)] + [
        'DRIVER (code cm dp dn d0p d0n d1p d1n d2p d2n d3p d3n d4p d4n d5p d5n d6p d6n) dac_driver_va',
        'ends dac3_nrz',
        '// int1',
        'RIN1 (im fbp) resistor r=%.12g' % R[0], 'RIP1 (ip fbn) resistor r=%.12g' % R[0],
        'CF1N (x1p fbp) capacitor c=%.12g' % C[0], 'CF1P (x1n fbn) capacitor c=%.12g' % C[0],
        'RDC1N (x1p fbp) resistor r=1e9', 'RDC1P (x1n fbn) resistor r=1e9',
        'XOTA1 (0 iref1 vdda fbp fbn cm x1n x1p chp chpb) ota1_ct',
        'DAC (cm code dn dp fbn fbp) dac3_nrz',
        '// int2 (transistor OTA2, chopper static)',
        'RIN2 (x1n a2n) resistor r=%.12g' % R[1], 'RIP2 (x1p a2p) resistor r=%.12g' % R[1],
        'CF2N (x2p a2n) capacitor c=%.12g' % C[1], 'CF2P (x2n a2p) capacitor c=%.12g' % C[1],
        'RDC2N (x2p a2n) resistor r=1e9', 'RDC2P (x2n a2p) resistor r=1e9',
        'XOTA2 (0 iref2 vdda a2n a2p cm x2n x2p vdda 0) ota2_ct',
        '// int3 (transistor OTA3, chopper static)',
        'RIN3 (x2n a3n) resistor r=%.12g' % R[2], 'RIP3 (x2p a3p) resistor r=%.12g' % R[2],
        'CF3N (x3p a3n) capacitor c=%.12g' % C[2], 'CF3P (x3n a3p) capacitor c=%.12g' % C[2],
        'RDC3N (x3p a3n) resistor r=1e9', 'RDC3P (x3n a3p) resistor r=1e9',
        'XOTA3 (0 iref3 vdda a3n a3p cm x3n x3p vdda 0) ota3_ct',
        '// active summer: inverting FD summing amplifier, y = c1 x1 + c2 x2 + c3 x3 - eld q[n-1]',
    ] + ['RS%dN (x%dn sgn) resistor r=%.12g\nRS%dP (x%dp sgp) resistor r=%.12g' % (j + 1, j + 1, rs[j], j + 1, j + 1, rs[j]) for j in range(3)] + [
        'RELN (dp sgn) resistor r=%.12g' % (Rf / k), 'RELP (dn sgp) resistor r=%.12g' % (Rf / k),
        'RFSP (ysp sgn) resistor r=%.12g' % Rf, 'RFSN (ysn sgp) resistor r=%.12g' % Rf,
        'XOTAS (0 irefs vdda sgn sgp cm ysn ysp vdda 0) otas_ct',
        'CQP (ysp 0) capacitor c=0.3p', 'CQN (ysn 0) capacitor c=0.3p',
        'Q (ysp ysn code) quantizer_va gain=1',
        'VCM (cm 0) vsource dc=0.9 type=dc',
        'VDDA (vdda 0) vsource dc=1.8 type=dc',
    ] + ['IREF%s (vdda iref%s) isource dc=%.6g type=dc' % (x, x, t.P12['iref']) for x in ('1', '2', '3', 's')]
    return '\n'.join(s) + '\n'


def main():
    rin = float(sys.argv[1]) if len(sys.argv) > 1 else 5100.0
    text, params = build_otas()
    out = HERE / 'spectre'
    (out / 'ota_all.scs').write_text('// OTA1-CT v2 + OTA2 + OTA3 + summer OTA (SKY130 tt, selected-bin cards)\n' + text,
                                     encoding='ascii', newline='\n')
    (out / 'ota_all_params.json').write_text(json.dumps(params, indent=1))
    (out / ('ct_hybrid2_core_rin%gk.scs' % (rin / 1e3))).write_text(core(rin), encoding='ascii', newline='\n')
    print('wrote ota_all.scs (%d chars) and ct_hybrid2_core_rin%gk.scs' % (len(text), rin / 1e3))


if __name__ == '__main__':
    main()
