#!/usr/bin/env python3
"""Build the Spectre CT hybrid testbench: transistor-level OTA1 (ota1_ct, SKY130
tt, exact selected-bin cards), everything else ideal.

Loop = model/ct_params (Hinf 1.5, ELD 0.1 Ts) with the component values of the
Virtuoso platform (virtuoso/parameters.json) except the summation, which is
ACTIVE here (user decision 2026-09-27): an ideal weighted sum
y = c1 x1 + c2 x2 + c3 x3 - eld*q_old drives the quantizer directly (gain 1),
and the summer input resistors (100k/c_i) load x1..x3 to an ideal 0.9 V
virtual ground, so OTA1 sees R2 || Rsum1 as in the real circuit.
  int1: Rin 6.8k, DAC 7 x 47.6k per side (ideal NRZ unit drivers), C1 57.44 pF
  int2: 20k / 38.77 pF, int3: 400k / 3.44 pF, ideal VCVS OTAs (gain 5e7)
  chopper: chp/chpb ideal complementary pulses, flip at 0.5 Ts, period 2 Ts
Writes spectre/ota1_ct.scs (cards + subckts) and spectre/ct_hybrid_core.scs.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, r'E:/analog_Design/sdm_100dB_20kHz/chopper_ota')
import make_bin_card as mbc  # noqa: E402
import ota1ct_ng as t  # noqa: E402

UNITS = {'meg': 1e6, 'k': 1e3}
RENAME = {'tgin': 'ct1_tgin', 'tgd': 'ct1_tgd', 'ota1c': 'ct1_stage1', 'ota1ct': 'ota1_ct'}
VP = json.loads(Path(r'E:/analog_Design/ct_dsm_100dB_20kHz/virtuoso/parameters.json').read_text())


def num(s):
    m = re.fullmatch(r'([-+\d.eE]+)(meg|k)?', s, re.I)
    return float(m.group(1)) * UNITS.get((m.group(2) or '').lower(), 1)


def convert(text):
    cards, out = {}, []
    for line in text.splitlines():
        tok = line.split()
        if not tok or tok[0].startswith('*'):
            continue
        if tok[0] == '.subckt':
            out.append('subckt %s (%s)' % (RENAME.get(tok[1], tok[1]), ' '.join(tok[2:])))
        elif tok[0] == '.ends':
            out.append('ends %s' % RENAME.get(tok[1], tok[1]))
        elif tok[0].startswith('X') and len(tok) > 5 and tok[5].startswith('sky130_fd_pr__') and 'fet_01v8' in tok[5]:
            kind = 'n' if 'nfet' in tok[5] else 'p'
            kv = dict(x.split('=') for x in tok[6:])
            geom = {k: float(kv[k]) for k in ['l', 'w', 'nf', 'ad', 'as', 'pd', 'ps']}
            name, _bin, _b, model_text, delta, values = mbc.select_card(kind, geom)
            if name not in cards:
                cards[name] = mbc.to_spectre(model_text)[0]
            inst = mbc.instance_params(values, delta)
            mult = int(float(kv.get('mult', 1)))
            if mult != 1:
                inst += ' m=%d' % mult
            out.append('M%s (%s) %s %s' % (tok[0][1:], ' '.join(tok[1:5]), name, inst))
        elif tok[0].startswith('X') and len(tok) > 3 and tok[3] == 'sky130_fd_pr__cap_mim_m3_1':
            out.append('%s (%s %s) sky130_fd_pr__cap_mim_m3_1 %s' % (tok[0], tok[1], tok[2], ' '.join(tok[4:])))
        elif tok[0].startswith('X'):
            out.append('%s (%s) %s' % (tok[0], ' '.join(tok[1:-1]), RENAME.get(tok[-1], tok[-1])))
        elif tok[0][0] == 'R':
            out.append('%s (%s %s) resistor r=%.12g' % (tok[0], tok[1], tok[2], num(tok[3])))
        else:
            raise ValueError('unhandled line: ' + line)
    return '\n'.join(list(cards.values()) + out) + '\n', sorted(cards)


def core(rin=None):
    c, k = VP['c'], VP['eld']
    R, C = list(VP['R']), list(VP['C'])
    if rin:   # scale int1: C1 = 1/(fs*k1*Rin), DAC unit = 7*Rin (Rdac_eq = Rin)
        C[0] = C[0] * R[0] / rin
        R[0] = rin
    rs = [100e3 / x for x in c]
    return '\n'.join([
        '// ---- CT loop core (see build_ct_hybrid.py docstring)',
        'subckt ota_model (cm im ip on op)',
        'EN (on cm im ip) vcvs gain=5e7',
        'EP (op cm ip im) vcvs gain=5e7',
        'ends ota_model',
        'subckt dac3_nrz (cm code dn dp fn fp)',
    ] + ['RU%dP (d%dp fp) resistor r=%.12g\nRU%dN (d%dn fn) resistor r=%.12g' % (i, i, 7 * R[0], i, i, 7 * R[0]) for i in range(7)] + [
        'DRIVER (code cm dp dn d0p d0n d1p d1n d2p d2n d3p d3n d4p d4n d5p d5n d6p d6n) dac_driver_va',
        'ends dac3_nrz',
        '// int1: transistor OTA1 (vinn=fbp, vinp=fbn, voutn=on, voutp=op)',
        'RIN1 (im fbp) resistor r=%.12g' % R[0],
        'RIP1 (ip fbn) resistor r=%.12g' % R[0],
        'CF1N (x1p fbp) capacitor c=%.12g' % C[0],
        'CF1P (x1n fbn) capacitor c=%.12g' % C[0],
        'RDC1N (x1p fbp) resistor r=1e9', 'RDC1P (x1n fbn) resistor r=1e9',  # DC path only (pole 2.8 Hz)
        'XOTA1 (0 iref1 vdda fbp fbn cm x1n x1p chp chpb) ota1_ct',
        'DAC (cm code dn dp fbn fbp) dac3_nrz',
        '// int2 / int3: ideal OTAs',
        'RIN2 (x1n a2n) resistor r=%.12g' % R[1], 'RIP2 (x1p a2p) resistor r=%.12g' % R[1],
        'CF2N (x2p a2n) capacitor c=%.12g' % C[1], 'CF2P (x2n a2p) capacitor c=%.12g' % C[1],
        'RDC2N (x2p a2n) resistor r=1e9', 'RDC2P (x2n a2p) resistor r=1e9',
        'OA2 (cm a2n a2p x2n x2p) ota_model',
        'RIN3 (x2n a3n) resistor r=%.12g' % R[2], 'RIP3 (x2p a3p) resistor r=%.12g' % R[2],
        'CF3N (x3p a3n) capacitor c=%.12g' % C[2], 'CF3P (x3n a3p) capacitor c=%.12g' % C[2],
        'RDC3N (x3p a3n) resistor r=1e9', 'RDC3P (x3n a3p) resistor r=1e9',
        'OA3 (cm a3n a3p x3n x3p) ota_model',
        '// active summation (ideal): input resistors load x1..x3 into a 0.9 V virtual ground',
    ] + ['RS%dP (x%dp vgsum) resistor r=%.12g\nRS%dN (x%dn vgsum) resistor r=%.12g' % (i + 1, i + 1, rs[i], i + 1, i + 1, rs[i]) for i in range(3)] + [
        'VGSUM (vgsum 0) vsource dc=0.9 type=dc',
        'ES1 (sp s1 x1p x1n) vcvs gain=%.15g' % c[0],
        'ES2 (s1 s2 x2p x2n) vcvs gain=%.15g' % c[1],
        'ES3 (s2 s3 x3p x3n) vcvs gain=%.15g' % c[2],
        'ES4 (s3 0 dn dp) vcvs gain=%.15g' % k,
        'Q (sp 0 code) quantizer_va gain=1',
        '// sources',
        'VCM (cm 0) vsource dc=0.9 type=dc',
        'VDDA (vdda 0) vsource dc=1.8 type=dc',
        'IREF1 (vdda iref1) isource dc=%.6g type=dc' % t.P12['iref'],
    ]) + '\n'


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--variant', default='', help='suffix: writes spectre/ota1_ct_<variant>.scs only')
    ap.add_argument('--s1', type=float, default=0.5)
    ap.add_argument('--tg', type=float, default=1.0)
    ap.add_argument('--rin', type=float, default=0, help='only write a loop core with this Rin (ohm)')
    ap.add_argument('--q', default='{}', help='JSON overrides for the stage-2/compensation dict (ota1ct_ng.BEST)')
    a = ap.parse_args()
    if a.rin:
        f = HERE / 'spectre' / ('ct_hybrid_core_rin%gk.scs' % (a.rin / 1e3))
        f.write_text(core(a.rin), encoding='ascii', newline='\n')
        print('wrote', f.name)
        return
    p1, q = t.stage1(a.s1, a.tg), dict(t.BEST, **json.loads(a.q))
    block, names = convert(t.subckts(p1, q))
    outdir = HERE / 'spectre'
    outdir.mkdir(exist_ok=True)
    tag = ('_' + a.variant) if a.variant else ''
    head = '// OTA1-CT%s: stage1(%g,%g), q=%s; %d selected-bin cards\n' % (tag, a.s1, a.tg, json.dumps(q), len(names))
    (outdir / ('ota1_ct%s.scs' % tag)).write_text(head + block, encoding='ascii', newline='\n')
    (outdir / ('ota1_ct%s_params.json' % tag)).write_text(json.dumps({'stage1': p1, 'stage2': q}, indent=1))
    if not a.variant:
        (outdir / 'ct_hybrid_core.scs').write_text(core(), encoding='ascii', newline='\n')
    print('wrote ota1_ct%s.scs, cards:' % tag, len(names))


if __name__ == '__main__':
    main()
