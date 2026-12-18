#!/usr/bin/env python3
"""Short full-transistor transient: phase edges, widths, gaps, overlaps and
phase-generator power. Uses the testbench of an existing smoke run.

Usage: python3 phase_check.py <netlist.scs> <smoke_run_dir> <work_dir> [cycles]
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, '$PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/scripts')
from psf_ascii import read_psf  # noqa: E402

SPECTRE = '/eda/cadence/SPECTRE211/tools/bin/spectre'
TS = 1 / 5.12e6


def main():
    net, smoke, work = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    cycles = int(sys.argv[4]) if len(sys.argv) > 4 else 24
    temp = float(sys.argv[5]) if len(sys.argv) > 5 else None
    vdd = float(sys.argv[6]) if len(sys.argv) > 6 else None
    work.mkdir(parents=True, exist_ok=True)
    (work / 'models.scs').write_text(net.read_text())
    tb = [l for l in (smoke / 'input.scs').read_text().splitlines()
          if not l.startswith(('tran ', 'save ', 'saveOptions'))]
    import re
    if temp is not None:
        tb = [re.sub(r'\btemp=[-\d.eE+]+', 'temp=%g' % temp, l) if l.startswith('simulatorOptions') else l for l in tb]
    if vdd is not None:
        tb = [re.sub(r'dc=[\d.eE+-]+', 'dc=%g' % vdd, l) if l.startswith('vddsrc ') else l for l in tb]
    stop = 1.001e-6 + cycles * TS
    tb.append('tran tran stop=%.12g errpreset=moderate method=gear2only relref=sigglobal lteratio=3.5 maxstep=0.2e-09 maxiters=20' % stop)
    tb.append('save clk xdut.p1 xdut.p1l xdut.ps xdut.pq xdut.p2 xdut.XCLK:vdd vddsrc:p')
    tb.append('saveOptions options save=selected')
    (work / 'input.scs').write_text('\n'.join(tb) + '\n')
    rc = subprocess.call([SPECTRE, '-64', 'input.scs', '+aps', '+mt=2', '-format', 'psfascii', '-raw', 'psf',
                          '+log', 'spectre.log'], cwd=str(work), stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    if rc:
        print('spectre rc', rc)
        sys.exit(rc)
    d = read_psf(next((work / 'psf').glob('tran*.tran')))
    t = d['time']
    t0 = 1.001e-6 + 6 * TS
    m = t > t0

    def cross(v, s):
        i = np.flatnonzero((s * (v[:-1] - .9) < 0) & (s * (v[1:] - .9) >= 0))
        x = t[i] + (.9 - v[i]) / (v[i + 1] - v[i]) * (t[i + 1] - t[i])
        return x[x > t0]
    clk_r = cross(d['clk'], 1)
    sig = {k: (cross(d['xdut.' + k], 1), cross(d['xdut.' + k], -1)) for k in ['p1', 'p1l', 'ps', 'pq', 'p2']}

    def rel(x):  # time after the preceding clk rising edge
        c = clk_r[clk_r <= x]
        return (x - c[-1]) * 1e9 if len(c) else np.nan
    print('edges (ns after clk rise; clk falls at ~97.9 ns):')
    for k, (r, f) in sig.items():
        rr = np.array([rel(x) for x in r])
        ff = np.array([rel(x) for x in f])
        w = [(f[f > x][0] - x) * 1e9 for x in r if len(f[f > x])]
        print('  %-4s rise %7.2f +/- %.2f  fall %7.2f +/- %.2f  width %6.2f' % (
            k, np.nanmean(rr), np.nanstd(rr), np.nanmean(ff), np.nanstd(ff), np.mean(w)))

    def gap(a_fall, b_rise):
        g = [(b_rise[b_rise > x][0] - x) * 1e9 for x in a_fall if len(b_rise[b_rise > x])]
        return min(g) if g else np.nan
    print('gaps (min over run): p2 fall -> p1 rise %.2f ns | p1l fall -> ps rise %.2f ns | p1 fall -> p2 rise %.2f ns | pq rise -> p2 rise %.2f ns'
          % (gap(sig['p2'][1], sig['p1'][0]), gap(sig['p1l'][1], sig['ps'][0]), gap(sig['p1'][1], sig['p2'][0]),
             gap(sig['pq'][0], sig['p2'][0])))
    both = lambda a, b: float(np.sum(np.diff(t, append=t[-1])[m & (d['xdut.' + a] > .9) & (d['xdut.' + b] > .9)]) * 1e12)
    print('overlap time (both > 0.9 V): p1&p2 %.1f ps, p1l&p2 %.1f ps, p1l&ps %.1f ps' % (both('p1', 'p2'), both('p1l', 'p2'), both('p1l', 'ps')))
    avg = lambda k: float(np.trapz(d[k][m], t[m]) / (t[m][-1] - t[m][0]))
    print('XCLK power %.4f mW | VDD total %.4f mW' % (1.8 * avg('xdut.XCLK:vdd') * 1e3, -1.8 * avg('vddsrc:p') * 1e3))


if __name__ == '__main__':
    main()
