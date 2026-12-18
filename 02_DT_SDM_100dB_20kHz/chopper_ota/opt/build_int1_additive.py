#!/usr/bin/env python3
"""Additive DT experiments: start from the P12 hybrid (only OTA1 transistor-level,
122.9 dB at -2 dBFS) and put back the REAL first integrator from the
full-transistor netlist (switches, bootstrapped samplers, enable gates, MIM caps),
driven by the hybrid's ideal clock phases and ideal quantizer/DWA codes.
Complementary phases/codes come from ideal inverters (vcvs: vdd - x).

Variants:
  E1  real int1 (everything)
  E2  E1, bootstrapped input samplers -> ideal (sw_ideal 1 ohm)
  E3  E1, the 28 DAC TGs (XVP/XVN/XNP/XNN) -> ideal
  E4  E1, the sampling / top-plate / integration / reset TGs -> ideal
Usage (python3.6 on Typhoon): python3 build_int1_additive.py <hybrid.scs> <full.scs> <outdir>
"""
import re
import sys

BOOT_IDEAL = '''subckt boot_switch (vdd vss enb vin vout)
EINV (ctl 0 vdd enb) vcvs gain=1
XS (vin vout ctl) sw_ideal
ends boot_switch'''
TG_IDEAL = '''subckt tg_ideal_add (a b en enb vdd vss)
XS (a b en) sw_ideal
ends tg_ideal_add'''


def blocks(text):
    """model cards and subckt bodies by name (spectre syntax)."""
    lines = text.replace('\r\n', '\n').split('\n')
    models, subs, i = {}, {}, 0
    while i < len(lines):
        l = lines[i]
        m = re.match(r'model (\S+) ', l)
        if m:
            j = i
            while lines[j].rstrip().endswith('\\'):
                j += 1
            models[m.group(1)] = '\n'.join(lines[i:j + 1])
            i = j + 1
            continue
        m = re.match(r'subckt (\S+) ', l)
        if m:
            j = i
            while not re.match(r'ends %s\s*$' % re.escape(m.group(1)), lines[j]):
                j += 1
            subs[m.group(1)] = '\n'.join(lines[i:j + 1])
            i = j + 1
            continue
        i += 1
    return models, subs


def deps(body):
    """subckt names and model names used inside a subckt body."""
    sc, md = set(), set()
    for l in body.split('\n')[1:-1]:
        t = l.split()
        if not t or t[0].startswith('//') or t[0] == 'parameters':
            continue
        m = re.match(r'\S+ \([^)]*\) (\S+)', l)
        if m:
            name = m.group(1)
            (md if name.startswith('shared_') else sc).add(name)
    return sc, md


def main():
    hyb, full, outdir = sys.argv[1:4]
    H = open(hyb).read().replace('\r\n', '\n')
    F = open(full).read().replace('\r\n', '\n')
    hm, hs = blocks(H)
    fm, fs = blocks(F)
    # closure of the full int1
    need, todo, cards = [], ['int1'], set()
    while todo:
        n = todo.pop()
        if n in need or n not in fs:
            continue
        need.append(n)
        sc, md = deps(fs[n])
        cards |= md
        todo += [s for s in sc if s not in ('sky130_fd_pr__cap_mim_m3_1',)]
    add = []
    for c in sorted(cards):
        if c not in hm:
            add.append(fm[c])
    for n in reversed(need):
        body = fs[n]
        if n == 'int1':
            body = re.sub(r'^subckt int1 ', 'subckt int1_full ', body, flags=re.M)
            body = re.sub(r'^ends int1\s*$', 'ends int1_full', body, flags=re.M)
            add.append(body)
        elif n not in hs:
            add.append(body)
        elif hs[n] != body:
            raise SystemExit('subckt %s differs between hybrid and full netlists' % n)
    # rewire XI1 inside the hybrid sdm3
    xi = re.search(r'^XI1 \(vdd vss vcm vp vn vip vin iref1 p1 p1l p2 rst prs (q1 q2 q3 q4 q5 q6 q7) x1p x1n chp chpb\) int1\s*$', H, re.M)
    assert xi, 'XI1 instance not found'
    comp = [('p1', 'p1b'), ('p1l', 'p1lb'), ('p2', 'p2b'), ('rst', 'rstb')] + [('q%d' % k, 'qb%d' % k) for k in range(1, 8)]
    inv = '\n'.join('EINV_%s (%s vss vdd %s) vcvs gain=1' % (x, xb, x) for x, xb in comp)
    qq = ' '.join('q%d qb%d' % (k, k) for k in range(1, 8))
    new = inv + '\nXI1 (vdd vss vcm vp vn vip vin iref1 p1 p1b p1l p1lb p2 p2b rst rstb %s x1p x1n chp chpb) int1_full' % qq
    base = H[:xi.start()] + new + H[xi.end():]
    k = base.index('subckt sdm3 ')
    base = base[:k] + '\n'.join(add) + '\n' + base[k:]
    variants = {'E1': base}
    # E2: ideal bootstrapped samplers
    b = base
    s = re.search(r'^subckt boot_switch \(.*?^ends boot_switch\s*$', b, re.M | re.S)
    variants['E2'] = b[:s.start()] + BOOT_IDEAL + b[s.end():]
    # E3 / E4: selected TGs inside int1_full -> ideal
    def tg_ideal(text, names):
        s = re.search(r'^subckt int1_full \(.*?^ends int1_full\s*$', text, re.M | re.S)
        body, n = re.subn(r'^((?:%s)\d* \([^)]*\)) tg\s*$' % '|'.join(names), r'\1 tg_ideal_add', s.group(0), flags=re.M)
        assert n > 0
        k2 = text.index('subckt sdm3 ')
        out = text[:s.start()] + body + text[s.end():]
        k2 = out.index('subckt sdm3 ')
        return out[:k2] + TG_IDEAL + '\n' + out[k2:], n
    variants['E3'], n3 = tg_ideal(base, ['XVP', 'XVN', 'XNP', 'XNN'])
    variants['E4'], n4 = tg_ideal(base, ['XSP', 'XSN', 'XTP', 'XTN', 'XIP', 'XIN', 'XRP', 'XRN', 'XBRP', 'XBRN'])
    # F1 / F2: E1 plus the real chopper divider / the real non-overlap phase generator
    def add_subckts(text, names):
        need2, todo2, cards2 = [], list(names), []
        while todo2:
            n = todo2.pop()
            if n in need2 or n not in fs:
                continue
            need2.append(n)
            sc, md = deps(fs[n])
            for c in md:
                if c not in hm and ('model %s ' % c) not in text and fm[c] not in cards2:
                    cards2.append(fm[c])
            todo2 += [s for s in sc if s != 'sky130_fd_pr__cap_mim_m3_1']
        new = cards2 + [fs[n] for n in reversed(need2) if ('subckt %s ' % n) not in text]
        k2 = text.index('subckt sdm3 ')
        return text[:k2] + '\n'.join(new) + '\n' + text[k2:]
    f1 = add_subckts(base, ['dff0', 'buf'])
    f1 = re.sub(r'^XCHOP \(clk chp chpb\) chop_gen_hold td=8n\s*$',
                '// real chop divider (as in the full netlist): toggles on p2b rising = end of p2\n'
                'XCHFF (chqb p2b p2 rst chq chqb vdd vss) dff0\nXCHBP (chq chp vdd vss) buf\nXCHBN (chqb chpb vdd vss) buf',
                f1, flags=re.M)
    assert 'XCHFF' in f1
    variants['F1'] = f1
    f2 = add_subckts(base, ['phases', 'or2'])
    f2 = re.sub(r'^XPH \(clk rst p1 p1l p2 ps pq prs\) phase_gen\s*$',
                '// real NOL v3b phase generator; prs = p1 OR rst as in the ideal phase_gen\n'
                'XCLK (vdd vss clk rst p1 p1b ps psb pq pqb p2 p2b p1l p1lb) phases\nXPRS (p1 rst prs vdd vss) or2',
                f2, flags=re.M)
    f2 = re.sub(r'^EINV_(p1|p1l|p2) \(.*\n', '', f2, flags=re.M)
    assert 'XCLK' in f2 and 'EINV_p1 ' not in f2
    variants['F2'] = f2
    for k, v in variants.items():
        with open('%s/add_P12_%s.scs' % (outdir, k), 'w') as f:
            f.write(v)
    print('added subckts:', [n for n in reversed(need)], '| new cards:', len([c for c in cards if c not in hm]),
          '| E3 ideal TGs:', n3, '| E4 ideal TGs:', n4)


if __name__ == '__main__':
    main()
