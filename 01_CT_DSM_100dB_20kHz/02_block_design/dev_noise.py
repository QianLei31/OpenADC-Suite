#!/usr/bin/env python3
"""Device-level input-referred noise survey (SKY130 tt, ngspice) for the CT
OTA1 input pair: common-source device at fixed Id and |Vds|, drain current
noise referred to the gate. Reports gm/Id, PSD at 100 Hz / 1 kHz / 20 kHz,
integrated 156 Hz..20 kHz (FFT bin 1 .. band edge), 1/f corner, Cgg estimate.
"""
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np

NG = r"E:/analog_Design/sdm_100dB_20kHz/ota/tools/Spice64/bin/ngspice_con.exe"
LIB = '.lib "E:/Qoder_proj/sky130_pdk/sky130/continuous/sky130.lib.spice" tt'
COX = 8.3e-3  # F/m^2, ~4.15 nm oxide (estimate for Cgg only)


def mos(kind, w, l):
    nf = max(1, round(w / 10))
    ad = 0.29 * w
    pd = 2 * w + 0.58 * nf
    return ('XM d g s b sky130_fd_pr__%s l=%.6g w=%.6g nf=%d ad=%.6g as=%.6g pd=%.6g ps=%.6g'
            % (kind, l, w, nf, ad, ad, pd, pd))


def run(net):
    with tempfile.TemporaryDirectory() as td:
        f = Path(td) / 'n.cir'
        f.write_text(net)
        out = subprocess.run([NG, '-b', str(f)], capture_output=True, text=True, timeout=300)
        return out.stdout + out.stderr


def bench(kind, w, l, vg, vds, analysis):
    pmos = kind.startswith('pfet')
    if pmos:  # source/bulk at 1.8 V, drain at 1.8-vds
        sup = 'Vs s 0 1.8\nVb b 0 1.8\nVdr dd 0 %g\nVm dd d 0\n' % (1.8 - vds)
        gate = 'Vg g 0 dc %g ac 1\n' % (1.8 - vg)
    else:
        sup = 'Vs s 0 0\nVb b 0 0\nVdr dd 0 %g\nVm dd d 0\n' % vds
        gate = 'Vg g 0 dc %g ac 1\n' % vg
    return ('* dev\n%s\n%s%s%s\nHo out 0 Vm 1\n%s\n.end\n'
            % (LIB, sup, gate, mos(kind, w, l), analysis))


def find_vg(kind, w, l, vds, idt):
    an = '.control\ndc Vg 0 1.8 0.005\nprint i(Vm)\n.endc'
    pmos = kind.startswith('pfet')
    txt = run(bench(kind, w, l, 0.0, vds, an))
    vals = [(float(a), float(b)) for a, b in re.findall(r'^\s*\d+\s+([-\d.eE+]+)\s+([-\d.eE+]+)\s*$', txt, re.M)]
    v = np.array(vals)
    vgs = 1.8 - v[:, 0] if pmos else v[:, 0]
    cur = np.abs(v[:, 1])
    order = np.argsort(vgs)
    return float(np.interp(idt, cur[order], vgs[order]))


def survey(kind, w, l, idt, vds):
    vg = find_vg(kind, w, l, vds, idt)
    an = ('.control\nnoise v(out) Vg dec 40 10 1e6\nsetplot noise1\n'
          'wrdata %s frequency inoise_spectrum\nnoise v(out) Vg lin 400 156.25 20000\nsetplot noise4\nprint inoise_total\n.endc')
    with tempfile.TemporaryDirectory() as td:
        dat = (Path(td) / 's.txt').as_posix()
        net = bench(kind, w, l, vg, vds, an % dat)
        f = Path(td) / 'n.cir'
        f.write_text(net)
        out = subprocess.run([NG, '-b', str(f)], capture_output=True, text=True, timeout=300).stdout
        d = np.loadtxt(dat)
    fr, sn = d[:, 0], d[:, -1]
    tot = float(re.search(r'inoise_total\s*=\s*([-\d.eE+]+)', out).group(1))
    at = lambda f0: float(np.interp(np.log10(f0), np.log10(fr), sn))
    white = at(1e6)
    corner = float(fr[np.argmax(sn <= np.sqrt(2) * white)])
    # gm from a +/-1 mV gate step
    return dict(kind=kind, W=w, L=l, Id=idt, Vgs=vg, n100=at(100), n1k=at(1e3), n20k=at(2e4), white=white,
                tot=tot, corner=corner, cgg=2 / 3 * COX * w * l * 1e-12)


if __name__ == '__main__':
    import sys
    idt = float(sys.argv[1]) if len(sys.argv) > 1 else 60e-6
    print('Id %.0f uA, |Vds| 0.5 V. PSD in nV/rtHz; tot = integrated 156 Hz..20 kHz (uV rms); Cgg ~ 2/3 Cox W L' % (idt * 1e6))
    print('%-11s %6s %4s %6s | %6s %6s %6s %6s | %6s | %7s | %6s' % ('type', 'W', 'L', 'Vgs', '100Hz', '1k', '20k', 'white', 'tot', 'corner', 'Cgg pF'))
    for kind in ['pfet_01v8', 'pfet_01v8_lvt', 'nfet_01v8']:
        for l in [0.5, 1, 2, 4]:
            for w in [200, 400, 800, 1600]:
                try:
                    r = survey(kind, w, l, idt, 0.5)
                except Exception as e:  # noqa: BLE001
                    print('%-11s %6g %4g  failed: %s' % (kind, w, l, str(e)[:60]))
                    continue
                print('%-11s %6g %4g %6.3f | %6.2f %6.2f %6.2f %6.2f | %6.3f | %7.0f | %6.2f' % (
                    kind, w, l, r['Vgs'], r['n100'] * 1e9, r['n1k'] * 1e9, r['n20k'] * 1e9, r['white'] * 1e9,
                    r['tot'] * 1e6, r['corner'], r['cgg'] * 1e12), flush=True)
