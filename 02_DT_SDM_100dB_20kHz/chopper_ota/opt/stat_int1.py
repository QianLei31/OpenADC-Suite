#!/usr/bin/env python3
"""Fast static test of the DT first integrator (python3.6, Typhoon): real OTA1 (P12,
chopped with the E1 chop_gen_hold clock), real int1 switches / caps / logic from the E1
netlist, ideal phase_gen clocks, ideal references. Nothing else (no int2/int3/quantizer).

For each DC differential input u (13 points, -0.6 .. +0.6 V) a short run (reset + 28
cycles) is driven by the DAC codes of a first-order 3-bit delta-sigma of that u, so the
integrator stays bounded and the DAC switches toggle as in the loop. Per cycle
dx = x(end of p1, n+1) - x(end of p1, n) is fitted globally as a*u + b*D + c; the per-run
mean residual e(u)/a is the input-referred static charge-transfer error. A cubic fit of
e(u) gives the HD2 / HD3 estimate for a sine of amplitude A = 0.63546 V (-2 dBFS):
HD2 ~ c2 A / 2, HD3 ~ c3 A^2 / 4 (relative to the fundamental).

Variants (comma list): scale:<group>=<m> sets the multiplicity of the switch devices of a
group (m < 1 = smaller switch, same bins); ideal:<group> replaces a group by sw_ideal
(ron 1 ohm unless lin:<ohm> given); groups: xsp dac xip xtp boot.
Usage: python3 stat_int1.py <tag> [variant spec] [--cycles=28] [--reltol=1e-5]"""
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path('$PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre')
sys.path.insert(0, str(ROOT / 'scripts'))
from psf_ascii import read_psf  # noqa: E402

SPECTRE = '/eda/cadence/SPECTRE211/tools/bin/spectre'
TS = 1 / 5.12e6
T0, TW = 2e-9, 9.715625e-08
A = 0.63546
GROUPS = {'xsp': ['XSP', 'XSN'], 'dac': ['XVP', 'XVN', 'XNP', 'XNN'], 'xip': ['XIP', 'XIN'], 'xtp': ['XTP', 'XTN']}
U = np.linspace(-0.6, 0.6, 13)


def opt(name, default):
    for a in sys.argv:
        if a.startswith('--%s=' % name):
            return type(default)(a.split('=', 1)[1])
    return default


def parse(spec):
    v = {'scale': {}, 'ideal': [], 'lin': 1.0}
    for item in filter(None, spec.split(',')):
        k, _, val = item.partition(':')
        if k == 'scale':
            g, m = val.split('=')
            v['scale'][g] = float(m)
        elif k == 'ideal':
            v['ideal'].append(val)
        elif k == 'lin':
            v['lin'] = float(val)
    return v


def model(text, v):
    head = text[:text.index('subckt sdm3 ')]
    m = re.search(r'^subckt int1_full \(.*?^ends int1_full\s*$', head, re.M | re.S)
    body = m.group(0)
    extra = []
    for g, s in v['scale'].items():
        if g == 'boot':
            continue
        cell = 'tg_m%s' % str(s).replace('.', 'p')
        body, n = re.subn(r'^((?:%s)\d* \([^)]*\)) tg\s*$' % '|'.join(GROUPS[g]), r'\1 %s' % cell, body, flags=re.M)
        assert n > 0, g
        tg = re.search(r'^subckt tg \(a b en enb vdd vss\)\n(MN .*)\n(MP .*)\nends tg', head, re.M)
        if not any(e.startswith('subckt %s ' % cell) for e in extra):   # one definition per scale
            extra.append('subckt %s (a b en enb vdd vss)\n%s m=%g\n%s m=%g\nends %s' % (cell, tg.group(1), s, tg.group(2), s, cell))
    if 'boot' in v['scale']:
        b = re.search(r'^subckt boot_switch \(.*?^ends boot_switch\s*$', head, re.M | re.S).group(0)
        b2 = re.sub(r'^(MSAMPLE .*)$', r'\1 m=%g' % v['scale']['boot'], b, flags=re.M).replace('boot_switch', 'boot_switch_s')
        extra.append(b2)
        body = re.sub(r'\) boot_switch\s*$', ') boot_switch_s', body, flags=re.M)
    for g in v['ideal']:
        if g == 'boot':
            body = re.sub(r'\) boot_switch(_s)?\s*$', ') boot_ideal_st', body, flags=re.M)
            extra.append('subckt boot_ideal_st (vdd vss enb vin vout)\nEINV (ctl 0 vdd enb) vcvs gain=1\n'
                         'XS (vin vout ctl) sw_ideal ron=%g\nends boot_ideal_st' % v['lin'])
            continue
        body, n = re.subn(r'^((?:%s)\d* \([^)]*\)) tg\S*\s*$' % '|'.join(GROUPS[g]), r'\1 tg_ideal_st', body, flags=re.M)
        assert n > 0, g
        if not any(e.startswith('subckt tg_ideal_st') for e in extra):
            extra.append('subckt tg_ideal_st (a b en enb vdd vss)\nXS (a b en) sw_ideal ron=%g\nends tg_ideal_st' % v['lin'])
    head = head[:m.start()] + body + head[m.end():]
    return head + '\n' + '\n'.join(extra) + '\n'


def codes(u, n):
    s, c = 0.0, []
    for _ in range(n):
        y = s + u
        k = int(np.clip(np.round(y / (1.6 / 7) + 3.5), 0, 7))
        s += u - (2 * k - 7) * 0.8 / 7
        c.append(k)
    return c


def testbench(u, n, reltol):
    c = codes(u, n + 8)
    s = ['simulator lang=spectre', 'include "models.scs"',
         'VDD (vdd 0) vsource dc=1.8', 'VCM (vcm 0) vsource dc=0.9', 'VP (vp 0) vsource dc=1.3', 'VN (vn 0) vsource dc=0.5',
         'VIP (vip 0) vsource dc=%.9g' % (0.9 + u / 2), 'VIN (vin 0) vsource dc=%.9g' % (0.9 - u / 2),
         'IREF (vdd iref1) isource dc=1.75e-05',
         'VCLK (clk 0) vsource type=pulse val0=0 val1=1.8 delay=2n rise=500p fall=500p width=%.12g period=%.12g' % (TW, TS),
         'VRST (rst 0) vsource type=pwl wave=[0 1.8 1e-06 1.8 1.001e-06 0]',
         'XPH (clk rst p1 p1l p2 ps pq prs) phase_gen', 'XCHOP (clk chp chpb) chop_gen_hold td=8n']
    for p in ('p1', 'p1l', 'p2', 'rst'):
        s.append('EINV_%s (%sb 0 vdd %s) vcvs gain=1' % (p, p, p))
    tq = T0 + np.arange(n + 8) * TS + TW + 9e-9      # code i valid during p2 of cycle i
    for k in range(1, 8):
        w = ['0 %g' % (1.8 * (c[0] >= k))]
        for i in range(1, len(c)):
            if (c[i] >= k) != (c[i - 1] >= k):
                w += ['%.12g %g' % (tq[i] - 50e-12, 1.8 * (c[i - 1] >= k)), '%.12g %g' % (tq[i] + 50e-12, 1.8 * (c[i] >= k))]
        s += ['VQ%d (q%d 0) vsource type=pwl wave=[%s]' % (k, k, ' '.join(w)), 'EINV_q%d (qb%d 0 vdd q%d) vcvs gain=1' % (k, k, k)]
    qq = ' '.join('q%d qb%d' % (k, k) for k in range(1, 8))
    s += ['XI1 (vdd 0 vcm vp vn vip vin iref1 p1 p1b p1l p1lb p2 p2b rst rstb %s x1p x1n chp chpb) int1_full' % qq,
          'simulatorOptions options reltol=%g vabstol=%g iabstol=1e-13 temp=27 tnom=27 gmin=1e-12' % (reltol, reltol * 1e-3),
          'tran tran stop=%.12g errpreset=moderate method=gear2only maxstep=2e-10 maxiters=50' % (1.0e-6 + (n + 2) * TS),
          'save x1p x1n p1 p2 ' + ' '.join('q%d' % k for k in range(1, 8)), 'saveOptions options save=selected', '']
    return '\n'.join(s)


def one(args):
    run, u, n, reltol = args
    run.mkdir(parents=True, exist_ok=True)
    if '--analyse-only' in sys.argv and (run / 'psf' / 'tran.tran.tran').exists():
        rc = 0
    else:
        (run / 'input.scs').write_text(testbench(u, n, reltol))
        rc = subprocess.call([SPECTRE, '-64', 'input.scs', '+aps', '+mt=1', '-format', 'psfascii', '-raw', 'psf', '+log', 'spectre.log'],
                             cwd=str(run), stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    if rc:
        return u, None
    d = read_psf(run / 'psf' / 'tran.tran.tran')
    t, p1, p2 = d['time'], d['p1'], d['p2']
    f = np.flatnonzero((p1[:-1] > 0.9) & (p1[1:] <= 0.9))
    tf = t[f][t[f] > 1.3e-6]
    x = np.interp(tf - 1e-9, t, d['x1p'] - d['x1n'])
    r = t[np.flatnonzero((p2[:-1] <= 0.9) & (p2[1:] > 0.9))]
    D = []
    for a in tf[:-1]:
        rr = r[r > a]
        tm = rr[0] + 40e-9
        D.append(sum(2 * (np.interp(tm, t, d['q%d' % k]) > 0.9) - 1 for k in range(1, 8)))
    return u, (np.diff(x), np.array(D, float), x[:-1])


def main():
    tag = sys.argv[1]
    spec = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith('--') else ''
    n, reltol = opt('cycles', 28), opt('reltol', 1e-5)
    v = parse(spec)
    base = Path('/tmp/sim_work/chop_review/stat_%s' % tag)
    base.mkdir(parents=True, exist_ok=True)
    text = (ROOT / 'review_chop' / 'add_P12_E1.scs').read_text()
    mtext = model(text, v)
    jobs = []
    for i, u in enumerate(U):
        run = base / ('u%02d' % i)
        run.mkdir(parents=True, exist_ok=True)
        (run / 'models.scs').write_text(mtext)
        jobs.append((run, float(u), n, reltol))
    with ThreadPoolExecutor(max_workers=len(jobs)) as ex:
        res = list(ex.map(one, jobs))
    bad = [u for u, r in res if r is None]
    assert not bad, 'spectre failed for u = %s (%s)' % (bad, base)
    rows = []
    for u, (dx, D, x0) in res:
        for j in range(4, len(dx)):
            rows.append((u, D[j], dx[j], D[j - 1], x0[j]))
    R = np.array(rows)
    np.savetxt(str(base / 'rows.csv'), R, delimiter=',', header='u,D,dx,Dprev,x', comments='')
    # linear regressors: previous code (finite settling of the previous transfer) and the
    # integrator state x (finite OTA gain / leakage), as in the other debug harness
    X = np.c_[R[:, 0], R[:, 1], np.ones(len(R)), R[:, 3], R[:, 4]]
    c, *_ = np.linalg.lstsq(X, R[:, 2], rcond=None)
    e = (R[:, 2] - X @ c) / c[0]
    eu = np.array([e[R[:, 0] == u].mean() for u in U])
    sd = np.array([e[R[:, 0] == u].std() / np.sqrt((R[:, 0] == u).sum()) for u in U])
    k, *_ = np.linalg.lstsq(np.c_[np.ones_like(U), U, U ** 2, U ** 3], eu, rcond=None)
    hd2 = 20 * np.log10(abs(k[2]) * A / 2 + 1e-30)
    hd3 = 20 * np.log10(abs(k[3]) * A ** 2 / 4 + 1e-30)
    print('%-22s %-40s | a %.6f b %.6f | e(u) uV: %s | per-run std %.2f uV | est. HD2 %.1f dBc HD3 %.1f dBc'
          % (tag, spec or 'base', c[0], c[1], ' '.join('%+.1f' % (x * 1e6) for x in eu), np.mean(sd) * 1e6, hd2, hd3))
    np.savetxt(str(base / 'e_of_u.csv'), np.c_[U, eu, sd], delimiter=',', header='u,e_in,sem', comments='')
    # difference against the reference G8 (XSP, DAC, boot ideal; identical stimuli): the
    # code-pattern part of e(u) cancels and only the switch-induced static error remains
    ref = base.parent / 'stat_G8' / 'e_of_u.csv'
    if ref.exists() and tag != 'G8':
        dd = eu - np.loadtxt(str(ref), delimiter=',', skiprows=1)[:, 1]
        M = np.c_[np.ones_like(U), U, U ** 2, U ** 3]
        kd, *_ = np.linalg.lstsq(M, dd, rcond=None)
        print('%-22s vs G8: diff e(u) uV %s | cubic resid %.2f uV | switch-induced HD2 %.1f HD3 %.1f dBc'
              % (tag, ' '.join('%+.1f' % (x * 1e6) for x in dd), np.sqrt(np.mean((dd - M @ kd) ** 2)) * 1e6,
                 20 * np.log10(abs(kd[2]) * A / 2 + 1e-30), 20 * np.log10(abs(kd[3]) * A ** 2 / 4 + 1e-30)))


if __name__ == '__main__':
    main()
