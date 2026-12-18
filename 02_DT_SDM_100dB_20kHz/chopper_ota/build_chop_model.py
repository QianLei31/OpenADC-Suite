#!/usr/bin/env python3
"""Build sky130_sdm_tt_chop.scs: full model file with ota1 replaced by a
chopped variant (ota1_chop) plus a static-chop wrapper that keeps the
original ota1 name and port list.

Changes vs baseline ota1:
  - input pair L 6u -> 1u, W 979.2u -> 163.2u (same W/L, same current),
    nf 72 -> 12; delvto set to reproduce the baseline effective Vth so
    gm/operating point are preserved (isolates the L shrink).
  - input gate chopper: 4 x tgsmall between vinp/vinn and gates g1/g2.
  - drain chopper: 4 x tg between input-pair drains d1/d2 and NMOS
    cascode sources a1/a2.
  - wrapper ota1 ties chp=vdd, chpb=vss (static straight-through).
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE / 'sky130_sdm_tt.scs'

MIN_TMPL = (
    'MINP (d1 g1 tail vss) shared_n_edf10e5ae2bc8f l=(%s) '
    'w=(%s) nf=(%d) ad=(%s) '
    'as=(%s) pd=(%s) '
    'ps=(%s) nrd=(%s) '
    'nrs=(%s) sa=(0) sb=(0) sd=(0) '
    'delvto=((sw_vth0_sky130_fd_pr__nfet_01v8+sw_vth0_sky130_fd_pr__nfet_01v8_mc)'
    '*(-0.0331344)+sw_mm_vth0_sky130_fd_pr__nfet_01v8*mismatch_factor*mc_mm_switch'
    '*0/sqrt((%g)*(%g)*(1)))'
)


def min_line(L_um, nf=12, w_mult=1.0):
    W_um = 163.2 * L_um * w_mult
    nf = int(round(nf * w_mult))
    ad = 2.9e-13 * W_um
    pd = 2.0426e-6 * W_um
    nrd = 0.14 / W_um
    return MIN_TMPL % (
        '%.17g' % (L_um * 1e-6), '%.17g' % (W_um * 1e-6), nf,
        '%.17g' % ad, '%.17g' % ad, '%.17g' % pd, '%.17g' % pd,
        '%.17g' % nrd, '%.17g' % nrd, L_um, W_um)


def mos_line(head, L_um, W_um, nf):
    ad = 2.9e-13 * W_um
    pd = 2.0426e-6 * W_um
    nrd = 0.14 / W_um
    if 'shared_p_' in head:
        delvto = ('delvto=((sw_vth0_sky130_fd_pr__pfet_01v8+sw_vth0_sky130_fd_pr__pfet_01v8_mc)'
                  '*(0.0230*8/(%g)+0.9770)*(0.028*7/(%g)+0.972)*(0.0005*56/((%g)*(%g))+0.9995)'
                  '+sw_mm_vth0_sky130_fd_pr__pfet_01v8*mismatch_factor*mc_mm_switch*0/sqrt((%g)*(%g)*(1)))'
                  % (L_um, W_um, W_um, L_um, L_um, W_um))
    else:
        delvto = ('delvto=((sw_vth0_sky130_fd_pr__nfet_01v8+sw_mm_vth0_sky130_fd_pr__nfet_01v8'
                  '*mismatch_factor*mc_mm_switch*0/sqrt((%g)*(%g)*(1))+sw_vth0_sky130_fd_pr__nfet_01v8_mc)'
                  '*(0.008*8/(%g)+0.992)*(0.035*7/(%g)+0.965)*(0.001*56/((%g)*(%g))+0.999))'
                  % (L_um, W_um, L_um, W_um, W_um, L_um))
    return ('%s l=(%.17g) w=(%.17g) nf=(%d) ad=(%.17g) as=(%.17g) pd=(%.17g) ps=(%.17g) '
            'nrd=(%.17g) nrs=(%.17g) sa=(0) sb=(0) sd=(0) %s'
            % (head, L_um * 1e-6, W_um * 1e-6, nf, ad, ad, pd, pd, nrd, nrd, delvto))


def scale_mos_width(line, mult):
    """Scale w/nf/ad/as/pd/ps of a converted MOS line by mult; nrd/nrs by 1/mult;
    update the W-geometry spots inside the delvto expression."""
    import re
    m = re.match(r'(\S+ \([^)]*\) \S+) l=\(([^)]+)\) w=\(([^)]+)\) nf=\(([^)]+)\)(.*)', line)
    head, ls, ws, nfs, rest = m.groups()
    return mos_line(head, float(ls) * 1e6, float(ws) * 1e6 * mult, int(round(float(nfs) * mult)))


def scale_mos_length(line, mult):
    """Scale l of a converted MOS line by mult, keep w/nf; regenerate parasitics
    and the delvto geometry spots."""
    import re
    m = re.match(r'(\S+ \([^)]*\) \S+) l=\(([^)]+)\) w=\(([^)]+)\) nf=\(([^)]+)\)(.*)', line)
    head, ls, ws, nfs, rest = m.groups()
    return mos_line(head, float(ls) * 1e6 * mult, float(ws) * 1e6, int(round(float(nfs))))

CHOPPERS = [
    'XGI1 (vinp g1 chp chpb vdd vss) tgsmall',
    'XGI2 (vinn g1 chpb chp vdd vss) tgsmall',
    'XGI3 (vinn g2 chp chpb vdd vss) tgsmall',
    'XGI4 (vinp g2 chpb chp vdd vss) tgsmall',
    'XDO1 (d1 a1 chp chpb vdd vss) tg',
    'XDO2 (d1 a2 chpb chp vdd vss) tg',
    'XDO3 (d2 a2 chp chpb vdd vss) tg',
    'XDO4 (d2 a1 chpb chp vdd vss) tg',
]

WRAPPER = [
    'subckt ota1 (vss iref vdd vinn vinp vocm voutn voutp)',
    'XCORE (vss iref vdd vinn vinp vocm voutn voutp vdd vss) ota1_chop',
    'ends ota1',
]


def main():
    import sys
    L_um = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
    tail_mult = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
    lcasc_mult = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    mpt_mult = float(sys.argv[4]) if len(sys.argv) > 4 else 1.0
    w_mult = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0
    if L_um == 1.0 and tail_mult == 1.0 and lcasc_mult == 1.0 and mpt_mult == 1.0 and w_mult == 1.0:
        name = 'sky130_sdm_tt_chop.scs'
    elif mpt_mult == 1.0 and w_mult == 1.0:
        name = 'sky130_sdm_tt_chop_L%gu%d_T%g_C%g.scs' % (
            int(L_um), int(round(L_um * 10)) % 10, tail_mult, lcasc_mult)
    else:
        name = 'sky130_sdm_tt_chop_L%gu%d_T%g_C%g_M%g_W%g.scs' % (
            int(L_um), int(round(L_um * 10)) % 10, tail_mult, lcasc_mult, mpt_mult, w_mult)
    out = HERE / name
    text = BASE.read_text()
    lines = text.splitlines()

    start = next(i for i, l in enumerate(lines) if l.startswith('subckt ota1 '))
    end = next(i for i, l in enumerate(lines) if l == 'ends ota1')
    body = lines[start + 1:end]

    min_new = min_line(L_um, w_mult=w_mult)
    new_body = []
    for l in body:
        if l.startswith('MINP '):
            new_body.append(min_new)
        elif l.startswith('MINN '):
            new_body.append(min_new.replace('MINP (d1 g1', 'MINN (d2 g2'))
            new_body.extend(CHOPPERS)
        elif l.startswith('MTAIL ') and tail_mult != 1.0:
            new_body.append(scale_mos_width(l, tail_mult))
        elif l.startswith(('MNCP ', 'MNCN ', 'MPCN ', 'MPCP ')) and lcasc_mult != 1.0:
            new_body.append(scale_mos_length(l, lcasc_mult))
        elif l.startswith(('MPTN ', 'MPTP ')) and mpt_mult != 1.0:
            new_body.append(scale_mos_length(l, mpt_mult))
        else:
            new_body.append(l)

    new_block = (
        ['subckt ota1_chop (vss iref vdd vinn vinp vocm voutn voutp chp chpb)']
        + new_body
        + ['ends ota1_chop']
        + WRAPPER
    )
    out_lines = lines[:start] + new_block + lines[end + 1:]
    out.write_text('\n'.join(out_lines) + '\n')
    print('wrote', out, len(out_lines), 'lines')


if __name__ == '__main__':
    main()
