#!/usr/bin/env python3
"""PVT sweep of OTA1-CT v1 (ngspice, integrator-like load): corner / temperature / supply."""
import ota1ct_ng as t
import ota_ng as o

BASE_LIB, BASE_HEAD = o.LIB, t.head


def run(corner='tt', temp=27, vdd=1.8):
    o.LIB = BASE_LIB.replace(' tt', ' ' + corner)
    t.head = lambda p1, q: BASE_HEAD(p1, q).replace('VDD vdd 0 1.8', 'VDD vdd 0 %g\n.option temp=%g' % (vdd, temp))
    try:
        p1, q = t.stage1(0.5, 1.0), t.BEST
        ol = t.openloop(p1, q)
        ck = t.cm_kick(p1, q)
    finally:
        o.LIB, t.head = BASE_LIB, BASE_HEAD
    return ol, ck


if __name__ == '__main__':
    print('%-16s %6s %7s %7s %6s %6s %6s %6s | %8s %8s | %s' % ('case', 'P mW', 'outCM', 'o1CM', 'A0', 'UGB', 'PM', 'GM', 'n1M', 'n1k', 'CM kick early->late mV'))
    for c, tmp, v in [('tt', 27, 1.8), ('ss', 27, 1.8), ('ff', 27, 1.8), ('sf', 27, 1.8), ('fs', 27, 1.8),
                      ('tt', -40, 1.8), ('tt', 125, 1.8), ('tt', 27, 1.62), ('tt', 27, 1.98), ('ss', 125, 1.62), ('ff', -40, 1.98)]:
        try:
            ol, ck = run(c, tmp, v)
            print('%-16s %6.3f %7.3f %7.3f %6.1f %6.1f %6.1f %6.1f | %8.2f %8.1f | %.2f->%.3f' % (
                '%s %dC %.2fV' % (c, tmp, v), ol['P_mW'], ol['vout_cm'], ol['o1_cm'], ol['A0'], ol['UGB_MHz'], ol['PM'], ol['GM_dB'],
                ol['n1M'], ol['n1k'], ck['out']['pk1_mV'], ck['out']['pk_late_mV']), flush=True)
        except Exception as e:  # noqa: BLE001
            print('%-16s failed: %s' % ('%s %dC %.2fV' % (c, tmp, v), str(e)[:200]), flush=True)
