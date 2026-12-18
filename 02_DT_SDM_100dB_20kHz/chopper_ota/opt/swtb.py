#!/usr/bin/env python3
"""Standalone switch testbench of the DT first integrator (python3.6, Typhoon).

The sampling network of int1_full (bootstrapped input switches XBS, 7 x XSP bottom-plate
sampling TGs, 7 unit caps per side, top-plate switches XTP/XIP, 28 DAC reference TGs with
their AND/invbuf enables, reset logic, Ci and its reset switches) is kept at transistor
level exactly as in the E1 netlist; only OTA1 is replaced by an ideal fully differential
amplifier (two VCVS, A = 1e5, output CM = vcm). The integrator output then carries the
charge transferred per cycle, x1[n+1] - x1[n] = -(1/Ci) Q[n].

Stimulus: -2 dBFS 4375 Hz differential sine (as the SNDR runs), ideal phase_gen clocks,
DAC codes from a python first-order 3-bit delta-sigma of the same input (codes track the
input, integrator stays bounded), applied as thermometer q1..q7 at clk fall + 9 ns
(as quant_ideal: pq rise + 1 ns).

Analysis: dx1[n] regressed on [u, D, 1, du/dt]; the residual is sine-fitted at fin, 2 fin,
3 fin and referred to the input through the u coefficient -> HD2 / HD3 in dBc of the input.
Also projections of the residual on u^2, u^3, u|u|, u D, D^2.

Variants (switch groups made ideal): base, boot, xsp, dac, all3, plus any netlist given.
Usage: python3 swtb.py <variant> [cycles] [netlist]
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
T0 = 2e-9                 # clk delay
TW = 9.715625e-08         # clk high width
FIN, AMP = 4375.0, 0.63546
IDEAL = {'boot': [], 'xsp': ['XSP', 'XSN'], 'dac': ['XVP', 'XVN', 'XNP', 'XNN'], 'all3': ['XSP', 'XSN', 'XVP', 'XVN', 'XNP', 'XNN']}
TG_IDEAL = 'subckt tg_ideal_sw (a b en enb vdd vss)\nXS (a b en) sw_ideal\nends tg_ideal_sw'
BOOT_IDEAL = ('subckt boot_switch_ideal (vdd vss enb vin vout)\nEINV (ctl 0 vdd enb) vcvs gain=1\n'
              'XS (vin vout ctl) sw_ideal\nends boot_switch_ideal')


def int1_sw(text, variant):
    s = re.search(r'^subckt int1_full \(.*?^ends int1_full\s*$', text, re.M | re.S).group(0)
    s = s.replace('subckt int1_full ', 'subckt int1_sw ').replace('ends int1_full', 'ends int1_sw')
    s, n = re.subn(r'^XA \(vss iref vdd an ap vcm on op chp chpb\) ota1_chop\s*$',
                   '// OTA1 -> ideal fully differential amplifier: op - on = A (ap - an), CM = vcm\n'
                   'EOP (op vcm ap an) vcvs gain=5e4\nEON (on vcm an ap) vcvs gain=5e4', s, flags=re.M)
    assert n == 1, 'OTA instance not found'
    names = IDEAL.get(variant, [])
    if names:
        s, n = re.subn(r'^((?:%s)\d* \([^)]*\)) tg\s*$' % '|'.join(names), r'\1 tg_ideal_sw', s, flags=re.M)
        assert n > 0
    if variant in ('boot', 'all3'):
        s, n = re.subn(r'\) boot_switch\s*$', ') boot_switch_ideal', s, flags=re.M)
        assert n == 2
    return s


def codes(n):
    """first-order 3-bit delta-sigma of the input sampled at the p1 fall instants"""
    t = T0 + np.arange(n) * TS + TW
    u = AMP * np.sin(2 * np.pi * FIN * t)
    s, c = 0.0, np.zeros(n, int)
    lsb = 0.8 / 7 * 2
    for i in range(n):
        y = s + u[i]
        c[i] = int(np.clip(np.round((y / lsb) + 3.5), 0, 7))
        v = (2 * c[i] - 7) * 0.8 / 7
        s += u[i] - v
    return c


def pwl(bits, times, tr=100e-12):
    w = ['0 %g' % (1.8 * bits[0])]
    for i in range(1, len(bits)):
        if bits[i] != bits[i - 1]:
            w += ['%.12g %g' % (times[i] - tr / 2, 1.8 * bits[i - 1]), '%.12g %g' % (times[i] + tr / 2, 1.8 * bits[i])]
    return 'wave=[%s]' % ' '.join(w)


def build(variant, n, netlist):
    text = Path(netlist).read_text()
    head = text[:text.index('subckt sdm3 ')] if 'subckt sdm3 ' in text else text
    c = codes(n + 8)
    # code for cycle i (from u sampled at the p1 fall of cycle i) must be valid during p2 of
    # cycle i: change at the clk fall of cycle i + 9 ns
    t_q = T0 + np.arange(n + 8) * TS + TW + 9e-9
    top = [head, TG_IDEAL, BOOT_IDEAL, int1_sw(text, variant),
           'vddsrc (vdd 0) vsource dc=1.8', 'vcmsrc (vcm 0) vsource dc=0.9', 'vpsrc (vp 0) vsource dc=1.3', 'vnsrc (vn 0) vsource dc=0.5',
           'vipsrc (vip 0) vsource type=sine dc=0.9 ampl=%.8g freq=%g' % (AMP / 2, FIN),
           'vinsrc (vin 0) vsource type=sine dc=0.9 ampl=%.8g freq=%g sinephase=180' % (AMP / 2, FIN),
           'iref1 (vdd iref1) isource dc=1.75e-05', 'RIREF (iref1 0) resistor r=10k',
           'vclksrc (clk 0) vsource type=pulse val0=0 val1=1.8 delay=%g rise=500p fall=500p width=%.12g period=%.12g' % (T0, TW, TS),
           'vrstsrc (rst 0) vsource type=pwl wave=[0 1.8 1e-06 1.8 1.001e-06 0]',
           'XPH (clk rst p1 p1l p2 ps pq prs) phase_gen',
           'EINV_p1 (p1b 0 vdd p1) vcvs gain=1', 'EINV_p1l (p1lb 0 vdd p1l) vcvs gain=1',
           'EINV_p2 (p2b 0 vdd p2) vcvs gain=1', 'EINV_rst (rstb 0 vdd rst) vcvs gain=1',
           'VCHP (chp 0) vsource dc=1.8', 'VCHPB (chpb 0) vsource dc=0']
    for k in range(1, 8):
        top.append('VQ%d (q%d 0) vsource type=pwl %s' % (k, k, pwl((c >= k).astype(int), t_q)))
        top.append('EINV_q%d (qb%d 0 vdd q%d) vcvs gain=1' % (k, k, k))
    qq = ' '.join('q%d qb%d' % (k, k) for k in range(1, 8))
    top.append('XI1 (vdd 0 vcm vp vn vip vin iref1 p1 p1b p1l p1lb p2 p2b rst rstb %s x1p x1n chp chpb) int1_sw' % qq)
    stop = 1.0e-6 + (n + 3) * TS
    top += ['simulatorOptions options reltol=1e-05 vabstol=1e-08 iabstol=1e-13 temp=27 tnom=27 gmin=1e-12',
            'tran tran stop=%.12g errpreset=moderate method=gear2only maxstep=1e-09 maxiters=50' % stop,
            'save vip vin x1p x1n p1 p2 prs ' + ' '.join('q%d' % k for k in range(1, 8)), 'saveOptions options save=selected', '']
    return '\n'.join(top)


def analyse(run):
    d = read_psf(run / 'psf' / 'tran.tran.tran')
    t = d['time']
    prs = d['prs']
    # top plate opens when prs falls (effective sampling instant); x1 read 2 ns before
    fall = np.flatnonzero((prs[:-1] > 0.9) & (prs[1:] <= 0.9))
    tf = t[fall] + (prs[fall] - 0.9) / (prs[fall] - prs[fall + 1]) * (t[fall + 1] - t[fall])
    tf = tf[tf > 1.3e-6]
    u = AMP * np.sin(2 * np.pi * FIN * tf)
    g = AMP * 2 * np.pi * FIN * np.cos(2 * np.pi * FIN * tf)
    x1 = np.interp(tf - 2e-9, t, d['x1p'] - d['x1n'])
    p2 = d['p2']
    rise = t[np.flatnonzero((p2[:-1] <= 0.9) & (p2[1:] > 0.9))]
    D = []
    for x in tf:
        r = rise[rise > x]
        tm = r[0] + 40e-9 if len(r) else np.nan
        D.append(sum(2 * (np.interp(tm, t, d['q%d' % k]) > 0.9) - 1 for k in range(1, 8)))
    D = np.array(D, float)
    dx = x1[1:] - x1[:-1]
    u0, D0, g0, t0 = u[:-1], D[:-1], g[:-1], tf[:-1]
    A = np.c_[u0, D0, np.ones_like(u0), g0]
    c, *_ = np.linalg.lstsq(A, dx, rcond=None)
    e = dx - A @ c
    ein = e / c[0]                          # input-referred residual (V)
    w = 2 * np.pi * FIN
    B = np.c_[np.sin(w * t0), np.cos(w * t0), np.sin(2 * w * t0), np.cos(2 * w * t0), np.sin(3 * w * t0), np.cos(3 * w * t0), np.ones_like(t0)]
    h, *_ = np.linalg.lstsq(B, ein, rcond=None)
    amp = lambda i: np.hypot(h[i], h[i + 1])  # noqa: E731
    hd2, hd3 = 20 * np.log10(amp(2) / AMP), 20 * np.log10(amp(4) / AMP)
    rres = ein - B @ h
    feats = {'u^2': u0 ** 2, 'u^3': u0 ** 3, 'u|u|': u0 * np.abs(u0), 'uD': u0 * D0, 'D^2': D0 ** 2}
    proj = {}
    for k, f in feats.items():
        fz = f - f.mean()
        cf = float(fz @ ein / (fz @ fz))
        proj[k] = (cf, float(np.sqrt(np.mean((cf * fz) ** 2)) * 1e6))
    return dict(cycles=len(dx), gain_u=float(c[0]), gain_D=float(c[1]), t_shift_ns=float(c[3] / c[0] * 1e9),
                HD2_dBc=float(hd2), HD3_dBc=float(hd3), fund_err_uV=float(amp(0) * 1e6),
                resid_uV=float(np.sqrt(np.mean(ein ** 2)) * 1e6), resid_after_harm_uV=float(np.sqrt(np.mean(rres ** 2)) * 1e6),
                proj=proj, x1_range=(float(x1.min()), float(x1.max())))


def main():
    variant = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 4096
    netlist = sys.argv[3] if len(sys.argv) > 3 else str(ROOT / 'review_chop' / 'add_P12_E1.scs')
    tag = variant if len(sys.argv) <= 3 else variant + '_' + Path(netlist).stem
    run = Path('/tmp/sim_work/chop_review/swtb_%s_%d' % (tag, n))
    if not (run / 'psf' / 'tran.tran.tran').exists() or '--rerun' in sys.argv:
        run.mkdir(parents=True, exist_ok=True)
        (run / 'input.scs').write_text(build(variant, n, netlist))
        rc = subprocess.call([SPECTRE, '-64', 'input.scs', '+aps', '+mt=2', '-format', 'psfascii', '-raw', 'psf', '+log', 'spectre.log'],
                             cwd=str(run), stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        assert rc == 0, 'spectre rc %d (%s)' % (rc, run)
    r = analyse(run)
    print('%-10s %d cycles | HD2 %.1f dBc  HD3 %.1f dBc (input-referred) | gain_u %.6f gain_D %.6f t_shift %.2f ns | '
          'resid %.2f uV (%.2f after harmonics) | x1 %+.3f..%+.3f V'
          % (tag, r['cycles'], r['HD2_dBc'], r['HD3_dBc'], r['gain_u'], r['gain_D'], r['t_shift_ns'], r['resid_uV'],
             r['resid_after_harm_uV'], r['x1_range'][0], r['x1_range'][1]))
    print('           projections (coef, explained uV): ' + '  '.join('%s %.3g/%.2f' % (k, v[0], v[1]) for k, v in r['proj'].items()))


if __name__ == '__main__':
    main()
