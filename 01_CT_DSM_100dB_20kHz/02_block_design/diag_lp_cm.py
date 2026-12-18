#!/usr/bin/env python3
"""Diagnose the slow CM tail of the low-power OTAs after the CM kick: ringing
frequency and decay of the output CM (c2), stage-1 CM (c1) and the CMFB control
nodes, in the actual feedback network. Usage: python diag_lp_cm.py SUM ff -40 1.98"""
import sys

import numpy as np

import ota1ct_ng as t
import ota_lp_ng as L
import ota_ng as o
import pvt_lp as P


def run(name, corner, temp, vdd, tstop=12e-6, extra_q=None):
    p1, q = P.DESIGNS[name]
    q = dict(q, **(extra_q or {}))
    o.LIB = P.BASE_LIB.replace(' tt', ' ' + corner)
    head = P.BASE_HEAD(p1, q).replace('VDD vdd 0 1.8', 'VDD vdd 0 %g\n.option temp=%g' % (vdd, temp))
    o.LIB = P.BASE_LIB
    Ld = L.LOADS[name]
    fb = L.net(Ld).replace('RFP op xp 1e9', 'RFP op xp 34k').replace('RFN on xn 1e9', 'RFN on xn 34k')
    deck = head + ('XO 0 iref vdd xp xn vcm on op chp chpb ota1ct\n' + fb +
                   'IKP 0 op pulse(0 10u 1u 1n 1n 20n 1)\nIKN 0 on pulse(0 10u 1u 1n 1n 20n 1)\n'
                   '.control\nset wr_singlescale\noption reltol=1e-5\ntran 50p %g 0 100p\n'
                   'let c2=(v(op)+v(on))/2\nlet c1=(v(xo.o1p)+v(xo.o1n))/2\nlet cin=(v(xp)+v(xn))/2\n'
                   'wrdata cm.dat c2 c1 cin v(xo.vctrl2) v(xo.xs1.vctrl)\n.endc\n.end\n' % tstop)
    out, f = o._run(deck)
    if 'cm.dat' not in f:
        raise RuntimeError(out[-3000:])
    a = np.array([[float(x) for x in l.split()] for l in f['cm.dat'].splitlines() if l.strip()])
    return a


def analyse(a, label):
    tt = a[:, 0]
    names = ['c2 (out CM)', 'c1 (stage-1 CM)', 'cin (input CM)', 'vctrl2', 's1 vctrl']
    ti = np.arange(1.2e-6, tt[-1], 1e-9)
    print('--', label)
    for j, nm in enumerate(names):
        y = a[:, j + 1]
        base = np.interp(0.95e-6, tt, y)
        yi = np.interp(ti, tt, y) - base
        Y = np.abs(np.fft.rfft((yi - yi.mean()) * np.hanning(len(yi))))
        fr = np.fft.rfftfreq(len(yi), 1e-9)
        k = np.argmax(Y[1:]) + 1
        env = [np.max(np.abs(yi[(ti > s) & (ti < s + 1e-6)])) * 1e3 for s in np.arange(1.2e-6, tt[-1] - 1e-6, 2e-6)]
        print('%-16s base %.4f V  peak f %.3f MHz  mean offset %+.3f mV  env/2us %s' % (
            nm, base, fr[k] / 1e6, yi[-2000:].mean() * 1e3, ' '.join('%.3f' % e for e in env)))


if __name__ == '__main__':
    nm, c, tmp, v = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
    a = run(nm, c, tmp, v)
    np.save('diag_cm_%s_%s_%g_%g.npy' % (nm, c, tmp, v), a)
    analyse(a, '%s %s %gC %gV' % (nm, c, tmp, v))
