#!/usr/bin/env python3
"""ngspice harness for the low-power CT OTAs (OTA2, OTA3, active summer).

Same two-stage topology as OTA1-CT v2 (ota1ct_ng.subckts): P12-derived telescopic
first stage (chopper switches kept but held static, chp = vdd), PMOS common-source
second stage, resistive CMFB2, Miller Cc + Rz. Currents scaled down.

Loads (per side, from the CT loop, Rin 5.1k design):
  OTA2  : C2 = 38.77 pF feedback, R2 = 20k at the virtual node, Cp 0.5 pF;
          output -> R3 400k || Rsum2 50.67k to VCM
  OTA3  : C3 = 3.44 pF, R3 = 400k at the virtual node, Cp 0.3 pF; output -> Rsum3 40.65k
  summer: Rf = 100k feedback, inputs in parallel 100k/5.8918 = 16.97k at the virtual
          node, Cp 0.5 pF; output -> 7 comparators ~0.3 pF
Loop gain T = A * beta is computed with the actual feedback network (the network
loads the output, its virtual node is observed but not fed back).
"""
import math
import re
import sys

import numpy as np

sys.path.insert(0, r'E:/analog_Design/ct_dsm_100dB_20kHz/ota1')
import ota1ct_ng as t  # noqa: E402
import ota_ng as o  # noqa: E402

LOADS = {
    'OTA2': dict(fb='C', Cf=38.77e-12, Rvg=20e3, Cp=0.5e-12, Rout=1 / (1 / 400e3 + 1 / 50.67e3), Cout=0.2e-12),
    'OTA3': dict(fb='C', Cf=3.44e-12, Rvg=400e3, Cp=0.3e-12, Rout=40.65e3, Cout=0.2e-12),
    'SUM':  dict(fb='R', Rf=100e3, Rvg=100e3 / 5.891773945410925, Cp=0.5e-12, Rout=1e9, Cout=0.3e-12),
}


def net(L):
    s = 'RLP op vcm %g noisy=0\nRLN on vcm %g noisy=0\nCLP op 0 %g\nCLN on 0 %g\n' % (L['Rout'], L['Rout'], L['Cout'], L['Cout'])
    s += 'RXP xp vcm %g noisy=0\nRXN xn vcm %g noisy=0\nCXP xp 0 %g\nCXN xn 0 %g\n' % (L['Rvg'], L['Rvg'], L['Cp'], L['Cp'])
    if L['fb'] == 'C':
        s += 'CFP op xp %g\nCFN on xn %g\nRFP op xp 1e9 noisy=0\nRFN on xn 1e9 noisy=0\n' % (L['Cf'], L['Cf'])
    else:
        s += 'RFP op xp %g noisy=0\nRFN on xn %g noisy=0\n' % (L['Rf'], L['Rf'])
    return s


def loopgain(p1, q, L):
    deck = t.head(p1, q) + ('VIP ip 0 dc 0.9 ac 0.5\nVIN im 0 dc 0.9 ac 0.5 180\n'
                            'XO 0 iref vdd im ip vcm on op chp chpb ota1ct\n' + net(L) +
                            '.control\nset wr_singlescale\nset wr_vecnames\nop\nprint i(VDD) v(op) v(on) v(xo.o1p) v(xo.o1n)\n'
                            'ac dec 40 1 3e9\nlet a=v(op)-v(on)\nlet bt=(v(xp)-v(xn))/(v(op)-v(on))\nlet tl=a*bt\n'
                            'wrdata lg.dat mag(a) mag(tl) ph(tl)\n.endc\n.end\n')
    out, f = o._run(deck)
    if 'lg.dat' not in f:
        raise RuntimeError(out[-2000:])
    a = o._table(f['lg.dat'])
    fr, A, T, ph = a[:, 0], a[:, 1], a[:, 2], np.unwrap(a[:, 3]) * 180 / np.pi
    dbA, dbT = 20 * np.log10(A), 20 * np.log10(T)

    def cross(db):
        i = np.where((db[:-1] > 0) & (db[1:] <= 0))[0][0]
        w = db[i] / (db[i] - db[i + 1])
        return 10 ** ((1 - w) * np.log10(fr[i]) + w * np.log10(fr[i + 1])), i, w
    fu, _, _ = cross(dbA)
    fc, i, w = cross(dbT)
    pm = 180 + (1 - w) * ph[i] + w * ph[i + 1]
    k = np.where(ph < -180)[0]
    gm = -dbT[k[0]] if len(k) else np.inf
    g = lambda nm: float(re.search(r'%s\s*=\s*([-+\deE.]+)' % re.escape(nm), out, re.I).group(1))
    return dict(P_mW=1.8 * abs(g('i(vdd)')) * 1e3, out_cm=(g('v(op)') + g('v(on)')) / 2, o1_cm=(g('v(xo.o1p)') + g('v(xo.o1n)')) / 2,
                A0=dbA[0], GBW_MHz=fu / 1e6, fc_MHz=fc / 1e6, PM=pm, GM=gm, T0=dbT[0])


def lp(s1=0.1, tg=0.25, i2_scale=0.33, Cc=3e-12, Rz=None, cc1scale=10.0, rz1=None):
    """low-power variant: stage 1 = P12 x s1, stage 2 current = OTA1-v2 x i2_scale;
    rz1 = stage-1 CMFB compensation zero resistor (P12 value 3k when None)."""
    p1 = t.stage1(s1, tg)
    q = dict(t.BEST)
    nf2 = max(2, round(80 * i2_scale))
    q.update(W2p=800 * nf2 / 80, NF2p=nf2, Wrs=max(3.0, 18 * i2_scale), W2n=8.0 * i2_scale, L2n=2.0, NF2n=1,
             Cc=Cc, cc1scale=cc1scale)
    q['Wrep'] = q['W2p'] / 8
    q['Rz'] = Rz if Rz else 1500.0 / i2_scale
    if rz1:
        q['rz1'] = rz1
    return p1, q


if __name__ == '__main__':
    for nm, (s1, i2, cc) in {'OTA2': (0.1, 0.33, 3e-12), 'OTA3': (0.1, 0.33, 6e-12), 'SUM': (0.1, 0.33, 0.7e-12)}.items():
        p1, q = lp(s1=s1, i2_scale=i2, Cc=cc)
        r = loopgain(p1, q, LOADS[nm])
        print('%-5s P %.3f mW | A0 %.1f dB GBW %.1f MHz | loop T0 %.1f dB fc %.2f MHz PM %.1f GM %.1f | outCM %.3f o1CM %.3f'
              % (nm, r['P_mW'], r['A0'], r['GBW_MHz'], r['T0'], r['fc_MHz'], r['PM'], r['GM'], r['out_cm'], r['o1_cm']))


def cm_kick(p1, q, L):
    """10 uA, 20 ns common-mode current kick into both outputs, closed loop with
    the actual feedback network (C-feedback loops get a 34k DC path to set the
    operating point, as in ota1ct_ng.cm_kick). Envelope per microsecond."""
    fb = net(L).replace('RFP op xp 1e9', 'RFP op xp 34k').replace('RFN on xn 1e9', 'RFN on xn 34k')
    # op -> xp through the network, so xp must be the INVERTING input (vinn) of the OTA
    deck = t.head(p1, q) + ('XO 0 iref vdd xp xn vcm on op chp chpb ota1ct\n' + fb +
                            'IKP 0 op pulse(0 10u 1u 1n 1n 20n 1)\nIKN 0 on pulse(0 10u 1u 1n 1n 20n 1)\n'
                            '.control\nset wr_singlescale\noption reltol=1e-5\ntran 50p 6u 0 100p\n'
                            'let c2=(v(op)+v(on))/2\nlet c1=(v(xo.o1p)+v(xo.o1n))/2\nlet dm=v(op)-v(on)\nwrdata cm.dat c2 c1 dm\n.endc\n.end\n')
    out, f = o._run(deck)
    if 'cm.dat' not in f:
        raise RuntimeError(out[-2000:])
    a = np.array([[float(x) for x in l.split()] for l in f['cm.dat'].splitlines() if l.strip()])
    tt, y = a[:, 0], a[:, 1]
    base = np.interp(0.95e-6, tt, y)
    env = [float(np.max(np.abs(y[(tt > s) & (tt < s + 1e-6)] - base)) * 1e3) for s in (1.0e-6, 2e-6, 3e-6, 4e-6, 5e-6)]
    dm = a[:, 3]
    return dict(env_mV=env, dm_pp_mV=float(np.ptp(dm[tt > 2e-6]) * 1e3))
