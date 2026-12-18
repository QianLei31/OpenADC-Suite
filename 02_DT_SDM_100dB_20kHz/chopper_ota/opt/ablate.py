#!/usr/bin/env python3
"""Module-ablation variants of a full-transistor SDM netlist (Spectre).

Each option replaces ONE block class by an ideal element; everything else,
including capacitors and timing, is unchanged.
  samplers1 : int1 bootstrapped input samplers (subckt boot_switch)
  tg1       : every tg/tgsmall instance inside subckt int1
  cmp       : comparator cores (subckt cmp4) -> clocked ideal decision (VA)
  otas23    : OTA2, OTA3 -> high-gain VCVS with ideal CM (as in ideal_variants)
  sc23      : tg/tgsmall in int2, int3, csum + boot_switch2/3
Ideal switches use the smooth-conductance VA sw_ideal (1 ohm / 1e8 ohm, 1 ns
ramp), not `relay` (whole-circuit relay replacement failed smoke earlier).

Usage: python3 ablate.py <in.scs> <out.scs> <option>
"""
import re
import sys

ROOT = '$PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre'
VA_SW = ROOT + '/ideal_full/va/sw_ideal.va'
VA_CMP = ROOT + '/ideal_variants/ideal_cmp_core_v1.va'

TG_IDEAL = '''subckt tg_ideal_abl (a b en enb vdd vss)
XS (a b en) sw_ideal
ends tg_ideal_abl'''
BOOT_IDEAL = '''subckt {name} (vdd vss enb vin vout)
// ideal sampler: on when enb is low (control = vdd - enb)
EINV (ctl 0 vdd enb) vcvs gain=1
XS (vin vout ctl) sw_ideal
ends {name}'''
OTA_IDEAL = '''subckt {name} (vss iref vdd vinn vinp vocm voutn voutp)
EP (dp vocm vinp vinn) vcvs gain=5e4
EN (dn vocm vinn vinp) vcvs gain=5e4
RP (dp voutp) resistor r=1000
RN (dn voutn) resistor r=1000
CP (voutp vocm) capacitor c=53e-9
CN (voutn vocm) capacitor c=53e-9
RBIAS (iref vss) resistor r=20000
ends {name}'''
CMP_IDEAL = '''subckt cmp4 (clk sp sn rp rn op on vdd vss)
XIDEAL (clk sp sn rp rn op on vdd vss) ideal_cmp_core_v1
ends cmp4'''


def block(text, name):
    m = re.search(r'(?ms)^subckt ' + re.escape(name) + r' \(.*?^ends ' + re.escape(name) + r'\s*$', text)
    assert m, name
    return m


def replace_block(text, name, new):
    m = block(text, name)
    return text[:m.start()] + new + text[m.end():]


def tg_to_ideal(text, name):
    m = block(text, name)
    body, n = re.subn(r'(?m)^(X\S+ \([^)]*\)) (tg|tgsmall)\s*$', r'\1 tg_ideal_abl', m.group(0))
    assert n > 0, name
    return text[:m.start()] + body + text[m.end():], n


def include(text, path):
    line = 'ahdl_include "%s"' % path
    if line not in text:
        text = text.replace('simulator lang=spectre\n', 'simulator lang=spectre\n' + line + '\n', 1)
    return text


def main():
    src, dst, opt = sys.argv[1:4]
    text = open(src).read().replace('\r\n', '\n')
    notes = []
    if opt in ('samplers1', 'tg1', 'sc23'):
        text = include(text, VA_SW)
    if opt == 'samplers1':
        text = replace_block(text, 'boot_switch', BOOT_IDEAL.format(name='boot_switch'))
        notes.append('boot_switch (int1 samplers)')
    elif opt == 'tg1':
        text, n = tg_to_ideal(text, 'int1')
        text += '\n' + TG_IDEAL + '\n'
        notes.append('int1: %d TG' % n)
    elif opt == 'cmp':
        text = include(text, VA_CMP)
        text = replace_block(text, 'cmp4', CMP_IDEAL)
        notes.append('cmp4 cores')
    elif opt == 'otas23':
        for nm in ('ota2', 'ota3'):
            text = replace_block(text, nm, OTA_IDEAL.format(name=nm))
        notes.append('ota2, ota3')
    elif opt == 'sc23':
        for nm in ('int2', 'int3', 'csum'):
            text, n = tg_to_ideal(text, nm)
            notes.append('%s: %d TG' % (nm, n))
        for nm in ('boot_switch2', 'boot_switch3'):
            text = replace_block(text, nm, BOOT_IDEAL.format(name=nm))
            notes.append(nm)
        text += '\n' + TG_IDEAL + '\n'
    else:
        raise SystemExit('unknown option ' + opt)
    with open(dst, 'w', newline='\n') as f:
        f.write(text)
    print('wrote %s: ideal %s' % (dst, '; '.join(notes)))


if __name__ == '__main__':
    main()
