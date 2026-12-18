#!/usr/bin/env python3
"""Assemble the CT SDM netlist with everything at transistor level except the
reference voltages (vp/vn), the input and the clock sources (python3.6, Typhoon).

  cells : ota_all.scs (OTA1-CT v2, OTA2, OTA3, summer OTA) + ctq_cells.scs
          (StrongARM comparator, DAC unit driver) + DT digital cells taken from the
          DT full netlist (inv, buf, nand2, nand4, and2, or2, xor2, fa, mux2, dff0,
          tgsmall, dwa7) with their selected-bin cards (deduplicated by name).
  core  : loop of ct_hybrid2_core (Rin 5.1k) with
          - quantizer: 7 comparators, per-comparator level shift (R 150k, I = |T|/2/R),
            q_k = [y > (2k-8)*Vunit] (DT order), clocked at n*Ts;
          - DT thermometer->binary encoder, DT dwa7 and 7 retiming flip-flops clocked at
            n*Ts + 0.1*Ts (default: ctq_cmpq as sense-amplifier FF, symmetric r/rb; the
            dff0 version had 73 ppm/transition NRZ ISI -> HD2 -90 dBc); 14 unit drivers
            between vp (1.3 V) and vn (0.5 V);
          - unit resistors 7*Rin per side, ELD through 7 resistors of 7*Rf/eld per side;
          - code = (4 b2 + 2 b1 + b0)/1.8 (for the SNDR runner);
          - integrator reset TGs held on until 3.15 Ts (after the first valid DAC update).
Usage: python3 build_ct_full.py <DT full netlist> <outdir>
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TS = 1 / 5.12e6
VUNIT = 0.8 / 7
DT_CELLS = ['inv', 'buf', 'nand2', 'nand4', 'and2', 'or2', 'xor2', 'fa', 'mux2', 'dff0', 'tgsmall', 'dwa7']


def blocks(text):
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
    sc, md = set(), set()
    for l in body.split('\n')[1:-1]:
        m = re.match(r'\S+ \([^)]*\) (\S+)', l)
        if m:
            (md if m.group(1).startswith('shared_') else sc).add(m.group(1))
    return sc, md


def cells(dt_netlist):
    have_models, have_subs = {}, {}
    parts = []
    for f in ('ota_all.scs', 'ctq_cells.scs'):
        txt = (HERE / f).read_text()
        m, s = blocks(txt)
        new_models = [v for k, v in m.items() if k not in have_models]
        have_models.update(m)
        have_subs.update(s)
        parts.append('\n'.join(new_models) + '\n' + '\n'.join(s.values()))
    fm, fs = blocks(Path(dt_netlist).read_text())
    need, todo = [], list(DT_CELLS)
    while todo:
        n = todo.pop()
        if n in need or n not in fs:
            continue
        need.append(n)
        sc, md = deps(fs[n])
        todo += [x for x in sc if x != 'sky130_fd_pr__cap_mim_m3_1']
    cards = set()
    for n in need:
        cards |= deps(fs[n])[1]
    new_models = [fm[c] for c in sorted(cards) if c not in have_models]
    clash = [n for n in need if n in have_subs]
    assert not clash, clash
    parts.append('// DT digital cells\n' + '\n'.join(new_models) + '\n' + '\n'.join(fs[n] for n in reversed(need)))
    return '\n'.join(parts) + '\n', need


def core(rin=5100.0, retime='saff'):
    vp = json.loads((HERE / 'ota_all_params.json').read_text())  # sanity: file must exist
    del vp
    P = json.loads(Path('$PROJECT_ROOT/CT_DSM_100dB_20kHz/virtuoso/parameters.json').read_text())
    c, eld = P['c'], P['eld']
    R, C = list(P['R']), list(P['C'])
    C[0] = C[0] * R[0] / rin
    R[0] = rin
    Rf, Rls = 100e3, 150e3
    s = ['// ---- CT SDM, all loop circuits transistor-level (build_ct_full.py)',
         '// clocks: comparators at n*Ts, DWA/retiming at n*Ts + 0.1*Ts; reset of the DWA pointer at start',
         'VQCLK (qclk 0) vsource type=pulse val0=0 val1=1.8 delay=%.12g rise=100p fall=100p width=%.12g period=%.12g' % (TS - 50e-12, TS / 2 - 100e-12, TS),
         'VDCLK (dclk 0) vsource type=pulse val0=0 val1=1.8 delay=%.12g rise=100p fall=100p width=%.12g period=%.12g' % (1.1 * TS - 50e-12, TS / 2 - 100e-12, TS),
         'VDCLKB (dclkb 0) vsource type=pulse val0=1.8 val1=0 delay=%.12g rise=100p fall=100p width=%.12g period=%.12g' % (1.1 * TS - 50e-12, TS / 2 - 100e-12, TS),
         'VRSTQ (rstq 0) vsource type=pwl wave=[0 1.8 0.5u 1.8 0.5001u 0]',
         # integrator reset (TG across every integrating cap) released just after the first
         # valid DAC update (3.1 Ts): during the DWA reset all units are deselected, i.e. a
         # full-scale negative DAC, which would overload the loop into a limit cycle
         'VRSTI (rsti 0) vsource type=pwl wave=[0 1.8 %.12g 1.8 %.12g 0]' % (3.15 * TS, 3.15 * TS + 1e-9),
         'VRSTIB (rstib 0) vsource type=pwl wave=[0 0 %.12g 0 %.12g 1.8]' % (3.15 * TS, 3.15 * TS + 1e-9),
         'VREFP (vp 0) vsource dc=1.3 type=dc', 'VREFN (vn 0) vsource dc=0.5 type=dc',
         '// int1 + transistor OTA1 (chopped)',
         'RIN1 (im fbp) resistor r=%.12g' % R[0], 'RIP1 (ip fbn) resistor r=%.12g' % R[0],
         'CF1N (x1p fbp) capacitor c=%.12g' % C[0], 'CF1P (x1n fbn) capacitor c=%.12g' % C[0],
         'RDC1N (x1p fbp) resistor r=1e9', 'RDC1P (x1n fbn) resistor r=1e9',
         'XOTA1 (0 iref1 vdda fbp fbn cm x1n x1p chp chpb) ota1_ct',
         '// int2 / int3',
         'RIN2 (x1n a2n) resistor r=%.12g' % R[1], 'RIP2 (x1p a2p) resistor r=%.12g' % R[1],
         'CF2N (x2p a2n) capacitor c=%.12g' % C[1], 'CF2P (x2n a2p) capacitor c=%.12g' % C[1],
         'RDC2N (x2p a2n) resistor r=1e9', 'RDC2P (x2n a2p) resistor r=1e9',
         'XOTA2 (0 iref2 vdda a2n a2p cm x2n x2p vdda 0) ota2_ct',
         'RIN3 (x2n a3n) resistor r=%.12g' % R[2], 'RIP3 (x2p a3p) resistor r=%.12g' % R[2],
         'CF3N (x3p a3n) capacitor c=%.12g' % C[2], 'CF3P (x3n a3p) capacitor c=%.12g' % C[2],
         'RDC3N (x3p a3n) resistor r=1e9', 'RDC3P (x3n a3p) resistor r=1e9',
         'XOTA3 (0 iref3 vdda a3n a3p cm x3n x3p vdda 0) ota3_ct',
         '// integrator reset switches (DT tgsmall, N 4/0.15 + P 8/0.15)',
         'XRS1N (x1p fbp rsti rstib vdda 0) tgsmall', 'XRS1P (x1n fbn rsti rstib vdda 0) tgsmall',
         'XRS2N (x2p a2n rsti rstib vdda 0) tgsmall', 'XRS2P (x2n a2p rsti rstib vdda 0) tgsmall',
         'XRS3N (x3p a3n rsti rstib vdda 0) tgsmall', 'XRS3P (x3n a3p rsti rstib vdda 0) tgsmall',
         '// active summer (ELD from the unit driver outputs, see below)']
    s += ['RS%dN (x%dn sgn) resistor r=%.12g\nRS%dP (x%dp sgp) resistor r=%.12g' % (j + 1, j + 1, Rf / c[j], j + 1, j + 1, Rf / c[j]) for j in range(3)]
    s += ['RFSP (ysp sgn) resistor r=%.12g' % Rf, 'RFSN (ysn sgp) resistor r=%.12g' % Rf,
          'XOTAS (0 irefs vdda sgn sgp cm ysn ysp vdda 0) otas_ct',
          '// quantizer: q_k = [y > T_k], T_k = (2k-8) Vunit; level shift a = ysp - T/2, b = ysn + T/2']
    for k in range(1, 8):
        T = (2 * k - 8) * VUNIT
        I = abs(T) / 2 / Rls
        s += ['RQA%d (ysp qa%d) resistor r=%.12g' % (k, k, Rls), 'RQB%d (ysn qb%d) resistor r=%.12g' % (k, k, Rls)]
        if I > 0:
            if T > 0:
                s += ['IQA%d (qa%d 0) isource dc=%.9g type=dc' % (k, k, I), 'IQB%d (vdda qb%d) isource dc=%.9g type=dc' % (k, k, I)]
            else:
                s += ['IQA%d (vdda qa%d) isource dc=%.9g type=dc' % (k, k, I), 'IQB%d (qb%d 0) isource dc=%.9g type=dc' % (k, k, I)]
        s.append('XQC%d (qa%d qb%d qclk q%d qbar%d vdda 0) ctq_cmpq' % (k, k, k, k, k))
    s += ['// thermometer -> binary (DT quant3 encoder)',
          'XE1 (q2 n2 vdda 0) inv', 'XE2 (q4 n4 vdda 0) inv', 'XE3 (q6 n6 vdda 0) inv', 'XE4 (q7 n7 vdda 0) inv',
          'XE5 (q2 n4 x1 vdda 0) nand2', 'XE6 (n6 x1 b1 vdda 0) nand2', 'XE7 (q5 n6 y1 vdda 0) nand2',
          'XE8 (q3 n4 y2 vdda 0) nand2', 'XE9 (q1 n2 y3 vdda 0) nand2', 'XE10 (n7 y1 y2 y3 b0 vdda 0) nand4',
          'XE11 (q4 b2 vdda 0) buf',
          '// DWA (DT dwa7) and retiming, clocked at n*Ts + 0.1*Ts',
          'XDWA (vdda 0 dclk dclkb rstq b2 b1 b0 q1 q2 q3 q4 q5 q6 q7 d1 db1 d2 db2 d3 db3 d4 db4 d5 db5 d6 db6 d7 db7) dwa7']
    for k in range(1, 8):
        if retime == 'saff':
            # sense-amplifier flip-flop (StrongARM + SR latch, mirror-symmetric r / rb): NRZ ISI
            # 0.15 ppm of a unit per transition vs 73 ppm with dff0 (q = inv(qb)), dac_isi_tb.py.
            # Its inputs must see equal source impedances: dwa7 drives d_k with buf (invbuf
            # 32/64 um) but db_k with inv (2/4 um); the StrongARM kickback then skews r vs rb
            # by ~8 ps (in-loop ISI 40 ppm/transition). Both inputs through identical inverters:
            s += ['XSIP%d (db%d sip%d vdda 0) inv' % (k, k, k), 'XSIN%d (d%d sin%d vdda 0) inv' % (k, k, k),
                  'XRT%d (sip%d sin%d dclk r%d rb%d vdda 0) ctq_cmpq' % (k, k, k, k, k)]
        elif retime == 'saff_direct':
            s.append('XRT%d (d%d db%d dclk r%d rb%d vdda 0) ctq_cmpq' % (k, k, k, k, k))
        else:
            s.append('XRT%d (d%d dclk dclkb rstq r%d rb%d vdda 0) dff0' % (k, k, k, k))
        s += [
              'XDRP%d (rb%d u%dp vp vn vdda 0) ctq_dacdrv' % (k, k, k),     # selected (r=1): P side -> vp
              'XDRN%d (r%d u%dn vp vn vdda 0) ctq_dacdrv' % (k, k, k),      # selected: N side -> vn
              'RU%dP (u%dp fbp) resistor r=%.12g' % (k, k, 7 * R[0]), 'RU%dN (u%dn fbn) resistor r=%.12g' % (k, k, 7 * R[0]),
              'REL%dP (u%dp sgn) resistor r=%.12g' % (k, k, 7 * Rf / eld), 'REL%dN (u%dn sgp) resistor r=%.12g' % (k, k, 7 * Rf / eld)]
    s += ['// code for the SNDR runner: (4 b2 + 2 b1 + b0)',
          'ECD2 (code cd1 b2 0) vcvs gain=%.12g' % (4 / 1.8), 'ECD1 (cd1 cd0 b1 0) vcvs gain=%.12g' % (2 / 1.8),
          'ECD0 (cd0 0 b0 0) vcvs gain=%.12g' % (1 / 1.8),
          'VCM (cm 0) vsource dc=0.9 type=dc', 'VDDA (vdda 0) vsource dc=1.8 type=dc']
    s += ['IREF%s (vdda iref%s) isource dc=1.75e-05 type=dc' % (x, x) for x in ('1', '2', '3', 's')]
    return '\n'.join(s) + '\n'


def main():
    dt, outdir = sys.argv[1], Path(sys.argv[2])
    txt, need = cells(dt)
    (outdir / 'ct_full_cells.scs').write_text(txt)
    (outdir / 'ct_full_core_rin5.1k.scs').write_text(core())
    (outdir / 'ct_full_core_rin5.1k_dff0.scs').write_text(core(retime='dff0'))
    (outdir / 'ct_full_core_rin5.1k_saffdirect.scs').write_text(core(retime='saff_direct'))
    print('wrote ct_full_cells.scs (%d chars, DT cells %s) and ct_full_core_rin5.1k.scs' % (len(txt), need))


if __name__ == '__main__':
    main()
