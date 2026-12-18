#!/usr/bin/env python3
"""PVT sweep of the low-power CT OTAs (OTA2, OTA3, summer OTA) in their actual feedback
networks (ota_lp_ng.LOADS): loop gain (fc, PM, GM), open-loop A0 / GBW, power, output CM
and the closed-loop common-mode kick. ngspice, SKY130 selected corner library."""
import sys

import ota1ct_ng as t
import ota_lp_ng as L
import ota_ng as o

BASE_LIB, BASE_HEAD = o.LIB, t.head
DESIGNS = {  # same parameters as build_ct_hybrid2.BLOCKS; '--old' = before the rz1 fix
    'OTA2': L.lp(s1=0.1, i2_scale=0.33, Cc=3e-12, cc1scale=10, rz1=None if '--old' in sys.argv else 30e3),
    'OTA3': L.lp(s1=0.1, i2_scale=0.33, Cc=6e-12, cc1scale=10, rz1=None if '--old' in sys.argv else 100e3),
    'SUM': L.lp(s1=0.1, i2_scale=0.66, Cc=1e-12, cc1scale=10, Rz=3000.0, rz1=None if '--old' in sys.argv else 30e3),
}
CORNERS = [('tt', 27, 1.8), ('ss', 27, 1.8), ('ff', 27, 1.8), ('sf', 27, 1.8), ('fs', 27, 1.8),
           ('tt', -40, 1.8), ('tt', 125, 1.8), ('tt', 27, 1.62), ('tt', 27, 1.98), ('ss', 125, 1.62), ('ff', -40, 1.98)]


def run(name, corner='tt', temp=27, vdd=1.8):
    o.LIB = BASE_LIB.replace(' tt', ' ' + corner)
    t.head = lambda p1, q: BASE_HEAD(p1, q).replace('VDD vdd 0 1.8', 'VDD vdd 0 %g\n.option temp=%g' % (vdd, temp))
    try:
        p1, q = DESIGNS[name]
        lg = L.loopgain(p1, q, L.LOADS[name])
        ck = L.cm_kick(p1, q, L.LOADS[name])
    finally:
        o.LIB, t.head = BASE_LIB, BASE_HEAD
    return lg, ck


if __name__ == '__main__':
    names = [a for a in sys.argv[1:] if not a.startswith('--')] or list(DESIGNS)
    for nm in names:
        print('== %s' % nm)
        print('%-16s %6s %7s %7s %6s %6s | %6s %6s %6s | %s' % ('case', 'P mW', 'outCM', 'o1CM', 'A0', 'GBW', 'fc', 'PM', 'GM', 'CM kick envelope per us (mV)'))
        for c, tmp, v in CORNERS:
            case = '%s %dC %.2fV' % (c, tmp, v)
            try:
                lg, ck = run(nm, c, tmp, v)
                print('%-16s %6.3f %7.3f %7.3f %6.1f %6.2f | %6.2f %6.1f %6.1f | %s' % (
                    case, lg['P_mW'], lg['out_cm'], lg['o1_cm'], lg['A0'], lg['GBW_MHz'], lg['fc_MHz'], lg['PM'], lg['GM'],
                    ' '.join('%.3f' % x for x in ck['env_mV'])), flush=True)
            except Exception as e:  # noqa: BLE001
                print('%-16s failed: %s' % (case, str(e)[:200]), flush=True)
