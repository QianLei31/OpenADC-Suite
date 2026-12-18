#!/usr/bin/env python3
"""Sweep CMFB knobs of the low-power OTAs against the ~1 MHz common-mode ringing
(diag_lp_cm): decay ratio of the output-CM envelope per 2 us after a 10 uA x 20 ns
CM kick, in the actual feedback network, at the worst (ff -40C 1.98V) and nominal
corners. ratio < 1 decays, > 1 grows.
Usage: python sweep_lp_cm.py SUM"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import diag_lp_cm as D
import ota1ct_ng as t
import ota_lp_ng as L
import ota_ng as o
import pvt_lp as P

VARIANTS = {
    'base': {},
    'rz1_10k': dict(rz1=10e3),
    'rz1_30k': dict(rz1=30e3),
    'rz1_100k': dict(rz1=100e3),
    'cc1x30_rz1_30k': dict(cc1scale=30.0, rz1=30e3),
    'Wcmt1_div3': dict(_p1=dict(Wcmt=6.4)),
    'Wcmt1_div3_rz1_30k': dict(rz1=30e3, _p1=dict(Wcmt=6.4)),
    'cc1x3': dict(cc1scale=3.0),
    'cc1x30': dict(cc1scale=30.0),
    'CS2_2p': dict(CS2=2e-12),
    'RS2_150k': dict(RS2=150e3),
    'RS2_150k_CS2_2p': dict(RS2=150e3, CS2=2e-12),
    'Wcmt1_x3': dict(_p1=dict(Wcmt=57.6)),
    'Wcmt1_x3_cc1x3': dict(cc1scale=3.0, _p1=dict(Wcmt=57.6)),
}
CORNERS = [('ff', -40, 1.98), ('tt', 27, 1.8), ('ss', 125, 1.62)]


def job(args):
    name, var, (c, tmp, v) = args
    q = dict(VARIANTS[var])
    p1x = q.pop('_p1', {})
    p1, q0 = P.DESIGNS[name]
    orig = dict(p1)
    try:
        p1.update(p1x)
        a = D.run(name, c, tmp, v, tstop=12e-6, extra_q=q)
    except Exception as e:  # noqa: BLE001
        return var, (c, tmp, v), None, str(e)[:150]
    finally:
        p1.clear()
        p1.update(orig)
    o.LIB = P.BASE_LIB.replace(' tt', ' ' + c)
    t.head = lambda pp, qq: P.BASE_HEAD(pp, qq).replace('VDD vdd 0 1.8', 'VDD vdd 0 %g\n.option temp=%g' % (v, tmp))
    try:
        p1.update(p1x)
        lg = L.loopgain(p1, dict(q0, **q), L.LOADS[name])
    except Exception as e:  # noqa: BLE001
        lg = dict(PM=float('nan'), fc_MHz=float('nan'), GM=float('nan'), P_mW=float('nan'))
    finally:
        o.LIB, t.head = P.BASE_LIB, P.BASE_HEAD
        p1.clear()
        p1.update(orig)
    tt, y = a[:, 0], a[:, 1]
    base = np.interp(0.95e-6, tt, y)
    ti = np.arange(1.2e-6, tt[-1], 1e-9)
    yi = np.interp(ti, tt, y) - base
    env = np.array([np.max(np.abs(yi[(ti > s) & (ti < s + 1e-6)])) for s in np.arange(3.2e-6, tt[-1] - 1e-6, 2e-6)])
    ratio = float(np.exp(np.mean(np.diff(np.log(np.maximum(env, 1e-9))))))
    Y = np.abs(np.fft.rfft((yi - yi.mean()) * np.hanning(len(yi))))
    fr = np.fft.rfftfreq(len(yi), 1e-9)
    return var, (c, tmp, v), dict(ratio=ratio, f_MHz=float(fr[np.argmax(Y[1:]) + 1] / 1e6), pk1_mV=float(np.max(np.abs(yi[ti < 2.2e-6])) * 1e3),
                                  late_mV=float(env[-1] * 1e3), PM=lg['PM'], fc=lg['fc_MHz'], GM=lg['GM'], P=lg['P_mW']), ''


if __name__ == '__main__':
    name = sys.argv[1]
    vars_ = sys.argv[2:] or list(VARIANTS)
    jobs = [(name, v, c) for v in vars_ for c in CORNERS]
    res = {}
    with ProcessPoolExecutor(max_workers=8) as ex:
        for var, c, r, err in ex.map(job, jobs):
            res.setdefault(var, {})['%s %gC %gV' % c] = r
            print('%-18s %-16s %s' % (var, '%s %gC %gV' % c, ('CM ratio/2us %.3f f %.3f MHz first %.2f last %.4f mV | DM fc %.2f MHz PM %.1f GM %.1f | %.3f mW' % (
                r['ratio'], r['f_MHz'], r['pk1_mV'], r['late_mV'], r['fc'], r['PM'], r['GM'], r['P'])) if r else 'failed ' + err), flush=True)
    json.dump(res, open('sweep_lp_cm_%s.json' % name, 'w'), indent=1)
