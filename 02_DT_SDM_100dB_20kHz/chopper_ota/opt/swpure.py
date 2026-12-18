#!/usr/bin/env python3
"""Pure switch testbenches of the DT first-stage sampling network (python3.6, Typhoon).
Only an ideal input source, the switch under test and its switched-capacitor load (the
same SKY130 MIM unit capacitors as int1_full, other plate at an ideal 0.9 V); nothing else.
Differential: a P copy driven by vip and an N copy driven by vin (0.9 V +- 0.3177 V,
-2 dBFS, 4375 Hz = bin 7 of 8192 at fs 5.12 MHz, coherent).
Clocks are ideal pulses with the int1 timing: p1l high 21.75 .. 100.9 ns, p2 high
123.2 .. 203.2 ns of each 195.3125 ns period (250 ps edges).

  boot : vin -> boot_switch (enb = p1lb) -> 7 unit caps in parallel (19.7 pF)
  xsp  : vin -> tg N16/P32 (p1l) -> 1 unit cap (2.81 pF)
  chain: vin -> boot_switch -> 7 x (tg -> unit cap)    (the real sampling path)
  xspb : vin -> XSP replaced by a bootstrapped NMOS (same NMOS as the tg, 16/0.15 nf 2, gate
         driven by the int1 bootstrap_cell tracking the switch input) -> 1 unit cap
  chainb: vin -> boot_switch -> one bootstrap_cell on samplep driving 7 bootstrapped NMOS
         (16/0.15) -> 7 unit caps   (the sampling path with XSP bootstrapped)
  dac  : unit cap pre-charged to vin by an ideal switch during p1l, then during p2 the
         DAC tg connects it to vn (P copy, NMOS-conducting) / vp (N copy, PMOS-conducting)
For the samplers: V_track (0.3 ns before the switch opens) and V_hold (5 ns after) per
cycle; harmonics of the sampled sequence (FFT, rectangular, coherent), single-ended and
differential, and the error V - vin(t_open). For dac: settling error V(end of p2) - vref
per cycle and its harmonics referred to the input amplitude.
Usage: python3 swpure.py <boot|xsp|chain|dac> [cycles] [netlist]
"""
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path('$PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre')
sys.path.insert(0, str(ROOT / 'scripts'))
from psf_ascii import read_psf  # noqa: E402

SPECTRE = '/eda/cadence/SPECTRE211/tools/bin/spectre'
TS = 1 / 5.12e6
FIN, A1 = 4375.0, 0.63546 / 2          # per-side amplitude
P1L_R, P1L_F = 21.75e-9, 100.906e-9     # p1l edges within the period
P2_R, P2_F = 123.2e-9, 203.2e-9          # p2 (falls 8 ns into the next period)
UNIT = '\n'.join('XC%%s_%d (%%s %%s) sky130_fd_pr__cap_mim_m3_1 w=18.7482236505 l=18.7482236505' % i for i in range(4))


def unitcap(tag, a, b):
    return UNIT.replace('%s', '{}').format(*([tag, a, b] * 4))


def clocks():
    return ['VP1L (p1l 0) vsource type=pulse val0=0 val1=1.8 delay=%g rise=250p fall=250p width=%g period=%.12g'
            % (P1L_R - 125e-12, P1L_F - P1L_R - 250e-12, TS),
            'VP1LB (p1lb 0) vsource type=pulse val0=1.8 val1=0 delay=%g rise=250p fall=250p width=%g period=%.12g'
            % (P1L_R - 125e-12, P1L_F - P1L_R - 250e-12, TS),
            'VP2 (p2 0) vsource type=pulse val0=0 val1=1.8 delay=%g rise=250p fall=250p width=%g period=%.12g'
            % (P2_R - 125e-12, P2_F - P2_R - 250e-12, TS),
            'VP2B (p2b 0) vsource type=pulse val0=1.8 val1=0 delay=%g rise=250p fall=250p width=%g period=%.12g'
            % (P2_R - 125e-12, P2_F - P2_R - 250e-12, TS)]


def reset_lines(rst, side, nodes):
    """per-cycle reset of the load caps during p2 (ideal switch), as the DAC does in int1:
    rst = 'cm' -> 0.9 V; 'ref' -> P side to vn (0.5 V), N side to vp (1.3 V)"""
    if not rst:
        return []
    v = 'vcm' if rst == 'cm' else ('vn' if side == 'P' else 'vp')
    return ['XRST%s%d (%s %s p2) sw_ideal' % (side, i, nd, v) for i, nd in enumerate(nodes)]


def opt(name, default=None):
    """--name=value options (sizing sweep of the bootstrapped XSP)"""
    for a in sys.argv:
        if a.startswith('--%s=' % name):
            return a.split('=', 1)[1]
        if a == '--' + name:
            return True
    return default


def nmos(text, name, d, g, s_, b, w_um):
    """SKY130 nfet_01v8 line with the int1 conventions: 8 um fingers (card of the tg NMOS)
    or one 4 um finger (card of the tgsmall NMOS); diffusion geometry scaled with W."""
    if w_um >= 8:
        nf = int(round(w_um / 8))
        card = re.search(r'^subckt tg \(a b en enb vdd vss\)\nMN \(a en b vss\) (\S+) ', text, re.M).group(1)
    else:
        nf = 1
        card = re.search(r'^subckt tgsmall \(a b en enb vdd vss\)\nMN \(a en b vss\) (\S+) ', text, re.M).group(1)
    w = w_um * 1e-6
    dv = ('((sw_vth0_sky130_fd_pr__nfet_01v8+sw_mm_vth0_sky130_fd_pr__nfet_01v8*mismatch_factor*mc_mm_switch*0/sqrt((0.15)*(%g)*(1))'
          '+sw_vth0_sky130_fd_pr__nfet_01v8_mc)*(0.008*8/(0.15)+0.992)*(0.035*7/(%g)+0.965)*(0.001*56/((%g)*(0.15))+0.999))') % (w_um, w_um, w_um)
    return ('%s (%s %s %s %s) %s l=(1.5e-07) w=(%.6g) nf=(%d) ad=(%.6g) as=(%.6g) pd=(%.6g) ps=(%.6g) nrd=(%.6g) nrs=(%.6g) '
            'sa=(0) sb=(0) sd=(0) delvto=%s') % (name, d, g, s_, b, card, w, nf, w * 0.29e-6, w * 0.29e-6,
                                                2 * (w + 0.29e-6 * nf), 2 * (w + 0.29e-6 * nf), 0.14 / w_um, 0.14 / w_um, dv)


def boot_cell_with_caps(text, ncap):
    """copy of bootstrap_cell with only ncap of its 5 MIM boost capacitors (0.79 pF each)"""
    b = re.search(r'^subckt bootstrap_cell \(.*?^ends bootstrap_cell\s*$', text, re.M | re.S).group(0)
    b = '\n'.join(l for l in b.split('\n') if not (l.startswith('XBOOT_') and int(l.split()[0].split('_')[1]) >= ncap))
    return b.replace('subckt bootstrap_cell ', 'subckt bootstrap_cell_c%d ' % ncap).replace('ends bootstrap_cell', 'ends bootstrap_cell_c%d' % ncap)


def build(kind, n, netlist, rst=''):
    text = Path(netlist).read_text()
    head = text[:text.index('subckt sdm3 ')] if 'subckt sdm3 ' in text else text
    s = [head, 'vddsrc (vdd 0) vsource dc=1.8', 'vcmsrc (vcm 0) vsource dc=0.9',
         'vpsrc (vp 0) vsource dc=1.3', 'vnsrc (vn 0) vsource dc=0.5',
         'vipsrc (vip 0) vsource type=sine dc=0.9 ampl=%.8g freq=%g' % (A1, FIN),
         'vinsrc (vin 0) vsource type=sine dc=0.9 ampl=%.8g freq=%g sinephase=180' % (A1, FIN)] + clocks()
    # NMOS of the int1 tg (16/0.15, nf 2, its selected-bin card), reused as bootstrapped XSP
    mn = re.search(r'^subckt tg \(a b en enb vdd vss\)\nMN \(a en b vss\) (.*)$', text, re.M).group(1)
    s.append('subckt boot_xsp (vdd vss enb vin vout)\nXDRV (vdd vss enb vin gb) bootstrap_cell\n'
             'MSAMPLE (vout gb vin vss) %s\nends boot_xsp' % mn)
    for side, src in (('P', 'vip'), ('N', 'vin')):
        if kind == 'xspb':
            s.append('XBX%s (vdd 0 p1lb %s o%s) boot_xsp' % (side, src, side))
            s.append(unitcap(side, 'o' + side, 'vcm'))
            s += reset_lines(rst, side, ['o' + side])
            continue
        if kind == 'chainb':
            s.append('XBS%s (vdd 0 p1lb %s smp%s) boot_switch' % (side, src, side))
            s.append('XBC%s (vdd 0 p1lb smp%s gbx%s) bootstrap_cell' % (side, side, side))
            for k in range(7):
                s.append('MSX%s%d (o%s%d gbx%s smp%s 0) %s' % (side, k, side, k, side, side, mn))
                s.append(unitcap('%s%d' % (side, k), 'o%s%d' % (side, k), 'vcm'))
            s += reset_lines(rst, side, ['o%s%d' % (side, k) for k in range(7)])
            continue
        if kind == 'chainx':
            w_um, ncap = float(opt('w', 16)), int(opt('capn', 5))
            if side == 'P':
                s.append(boot_cell_with_caps(text, ncap))
            s.append('XBS%s (vdd 0 p1lb %s smp%s) boot_switch' % (side, src, side))
            body = ('smp' + side) if opt('bodysrc') else '0'
            if not opt('perunit'):
                s.append('XBC%s (vdd 0 p1lb smp%s gbx%s) bootstrap_cell_c%d' % (side, side, side, ncap))
            for k in range(7):
                g = 'gbx%s' % side
                if opt('perunit'):
                    g = 'gbx%s%d' % (side, k)
                    s.append('XBC%s%d (vdd 0 p1lb smp%s %s) bootstrap_cell_c%d' % (side, k, side, g, ncap))
                s.append(nmos(text, 'MSX%s%d' % (side, k), 'o%s%d' % (side, k), g, 'smp' + side, body, w_um))
                s.append(unitcap('%s%d' % (side, k), 'o%s%d' % (side, k), 'vcm'))
            s += reset_lines(rst, side, ['o%s%d' % (side, k) for k in range(7)])
            continue
        if kind == 'boot':
            s.append('XBS%s (vdd 0 p1lb %s o%s) boot_switch' % (side, src, side))
            for k in range(7):
                s.append(unitcap('%s%d' % (side, k), 'o' + side, 'vcm'))
            s += reset_lines(rst, side, ['o' + side])
        elif kind == 'xsp':
            s.append('XSP%s (o%s %s p1l p1lb vdd 0) tg' % (side, side, src))
            s.append(unitcap(side, 'o' + side, 'vcm'))
            s += reset_lines(rst, side, ['o' + side])
        elif kind == 'chain':
            s.append('XBS%s (vdd 0 p1lb %s smp%s) boot_switch' % (side, src, side))
            for k in range(7):
                s.append('XSP%s%d (o%s%d smp%s p1l p1lb vdd 0) tg' % (side, k, side, k, side))
                s.append(unitcap('%s%d' % (side, k), 'o%s%d' % (side, k), 'vcm'))
            s += reset_lines(rst, side, ['o%s%d' % (side, k) for k in range(7)])
        elif kind == 'dac':
            ref = 'vn' if side == 'P' else 'vp'
            s.append('XPRE%s (%s o%s p1l) sw_ideal' % (side, src, side))
            s.append('XDAC%s (o%s %s p2 p2b vdd 0) tg' % (side, side, ref))
            s.append(unitcap(side, 'o' + side, 'vcm'))
        else:
            raise SystemExit('unknown kind ' + kind)
    out = 'oP0 oN0' if kind in ('chain', 'chainb', 'chainx') else 'oP oN'
    stop = (n + 1) * TS
    # the bootstrap cell hits minstep with conservative / reltol 1e-6 (fails at ~11 us): relaxed
    # settings for the configurations that contain it
    tol = ('reltol=1e-05 vabstol=1e-08', 'moderate') if kind in ('boot', 'chain', 'xspb', 'chainb', 'chainx') else ('reltol=1e-06 vabstol=1e-09', 'conservative')
    s += ['simulatorOptions options %s iabstol=1e-14 temp=27 tnom=27 gmin=1e-15' % tol[0],
          'tran tran stop=%.12g errpreset=%s method=gear2only maxstep=1e-09' % (stop, tol[1]),
          'save vip vin %s' % out, 'saveOptions options save=selected', '']
    return '\n'.join(s), out.split()


def harm(x, n):
    X = np.fft.rfft(x - x.mean()) / (n / 2)
    k = int(round(FIN * n * TS))
    a = np.abs(X)
    return {h: a[h * k] for h in (1, 2, 3, 4, 5)}


def main():
    kind, rst = (sys.argv[1].split('_') + [''])[:2]      # e.g. boot, boot_cm, chain_ref
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 8192
    args = [a for a in sys.argv if not a.startswith('--')]
    netlist = args[3] if len(args) > 3 else str(ROOT / 'review_chop' / 'add_P12_E1.scs')
    tag = sys.argv[1] + ('' if len(args) <= 3 else '_' + Path(netlist).stem)
    if kind == 'chainx':
        tag += '_w%g_c%d%s%s' % (float(opt('w', 16)), int(opt('capn', 5)), '_pu' if opt('perunit') else '', '_bs' if opt('bodysrc') else '')
    run = Path('/tmp/sim_work/chop_review/swpure_%s_%d' % (tag, n))
    run.mkdir(parents=True, exist_ok=True)
    net, (op, on) = build(kind, n, netlist, rst)
    if '--analyse-only' in sys.argv and (run / 'psf' / 'tran.tran.tran').exists():
        rc = 0
    else:
        (run / 'input.scs').write_text(net)
        rc = subprocess.call([SPECTRE, '-64', 'input.scs', '+aps', '+mt=1', '-format', 'psfascii', '-raw', 'psf', '+log', 'spectre.log'],
                             cwd=str(run), stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    assert rc == 0, 'spectre rc %d (%s)' % (rc, run)
    # one psf reader at a time: several ~1 GB psfascii reads in parallel were OOM-killed
    import fcntl
    lock = open('/tmp/sim_work/chop_review/swpure_read.lock', 'w')
    fcntl.flock(lock, fcntl.LOCK_EX)
    d = read_psf(run / 'psf' / 'tran.tran.tran')
    fcntl.flock(lock, fcntl.LOCK_UN)
    t = d['time']
    cyc = np.arange(n) * TS
    if kind == 'dac':
        tsamp = cyc + P1L_F                                   # input value held on the cap
        tend = cyc + P2_F - 0.3e-9                            # just before the DAC switch opens
        res = {}
        for side, node, ref, src in (('P', op, 0.5, 'vip'), ('N', on, 1.3, 'vin')):
            e = np.interp(tend, t, d[node]) - ref
            res[side] = e
            h = harm(e, n)
            print('dac %s (to %.1f V): settling error mean %+.3f uV, pp %.3f uV | error harmonics vs input amplitude: '
                  'h1 %.1f h2 %.1f h3 %.1f dB' % (side, ref, e.mean() * 1e6, np.ptp(e) * 1e6,
                                                  *(20 * np.log10(h[i] / A1 + 1e-30) for i in (1, 2, 3))))
        ed = res['P'] - res['N']
        h = harm(ed, n)
        print('dac diff error: h1 %.1f h2 %.1f h3 %.1f dB re 2*A1' % tuple(20 * np.log10(h[i] / (2 * A1) + 1e-30) for i in (1, 2, 3)))
        return
    t_open = cyc + P1L_F
    for label, tt in (('track', t_open - 0.3e-9), ('hold', t_open + 5e-9)):
        vp, vn = np.interp(tt, t, d[op]), np.interp(tt, t, d[on])
        up, un = np.interp(t_open, t, d['vip']), np.interp(t_open, t, d['vin'])
        hp, hn, hd = harm(vp, n), harm(vn, n), harm(vp - vn, n)
        ep, ed = vp - up, (vp - vn) - (up - un)
        print('%-10s %-5s | single-ended: HD2 %.1f HD3 %.1f dBc | differential: HD2 %.1f HD3 %.1f HD5 %.1f dBc | '
              'error P mean %+.2f mV pp %.3f mV, diff mean %+.3f mV pp %.3f mV'
              % (sys.argv[1], label, 20 * np.log10(hp[2] / hp[1]), 20 * np.log10(hp[3] / hp[1]),
                 20 * np.log10(hd[2] / hd[1]), 20 * np.log10(hd[3] / hd[1]), 20 * np.log10(hd[5] / hd[1]),
                 ep.mean() * 1e3, np.ptp(ep) * 1e3, ed.mean() * 1e3, np.ptp(ed) * 1e3))


if __name__ == '__main__':
    main()
