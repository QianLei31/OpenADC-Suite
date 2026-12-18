#!/usr/bin/env python3
"""ngspice design harness for the CT first-integrator OTA (SKY130 tt).

Topology (fully differential, two stages, Miller compensated):
  stage 1 = P12 chopped telescopic (ota_ng.ota1c: NMOS input, gate TG chopper,
            drain chopper at the NMOS-cascode sources, PMOS cascode, PMOS load
            with source degeneration, local CMFB), current scaled by s1;
            its CM reference vocm1 comes from a diode-connected PMOS replica
            of the stage-2 device, so the stage-2 current is set by a ratio.
  stage 2 = PMOS common source (gate = stage-1 output, weak inversion),
            NMOS current-source load driven by CMFB2 (resistive sense, NMOS
            pair error amplifier, reference vocm = 0.9 V).
  Miller Cc (MIM) in series with Rz from each output to the stage-1 output of
  the same side.
Polarity: vinp -> o1n (stage 1) -> voutp (stage 2): non-inverting vinp->voutp.

Integrator load used here (per side, CT loop of model/ct_params):
  C1 = 57.44 pF from output to the virtual node, virtual node to VCM through
  Rin || Rdac = 3.4 kOhm and Cp to ground; RL = R2 || Rsum1 = 15.6 kOhm to VCM.
"""
import json
import math
import re
import sys

import numpy as np

sys.path.insert(0, r'E:/analog_Design/sdm_100dB_20kHz/chopper_ota/opt')
import ota_ng as o  # noqa: E402

P12 = json.load(open(r'E:/analog_Design/sdm_100dB_20kHz/chopper_ota/opt/P_t1p2_halfcm.json'))
KT = 1.380649e-23 * 300.15
C1, RVG, RL = 57.44e-12, 3400.0, 15.6e3


def stage1(s1=0.5, tg=0.5):
    """P12 with all current-carrying widths scaled by s1 (same current density,
    same bias network), degeneration resistor scaled by 1/s1, chopper TGs by tg."""
    p = dict(P12)
    for w, nf in [('Win', 'NFin'), ('Wtail', 'NFtail'), ('Wnc', 'NFnc'), ('Wpc', 'NFpc'), ('Wpt', 'NFpt')]:
        p[nf] = max(1, round(P12[nf] * s1))
        p[w] = P12[w] * p[nf] / P12[nf]
    p['Rdeg'] = P12['Rdeg'] * P12['NFpt'] / p['NFpt']
    for k in ['Wgn', 'Wgp', 'Wdn', 'Wdp']:
        p[k] = P12[k] * tg
    return p


DEF2 = dict(W2p=800.0, L2p=0.5, NF2p=80, W2n=40.0, L2n=1.0, NF2n=4,
            Wrep=100.0, Wrs=24.0,          # replica: 1/8 of stage 2, sink = iref*Wrs/48
            Cc=16e-12, Rz=1200.0,
            RS2=500e3, CS2=0.5e-12, Wcmt2=9.6)


def mim_side(c):
    return math.sqrt(c / 2e-15) if c > 0 else 0  # ~2 fF/um^2 (MIM, sizing only)


def subckts(p1, q):
    s1 = o.subckts(p1)
    if q.get('cc1scale', 1.0) != 1.0:   # stage-1 CMFB compensation caps (P12: 13.81 um MIM, ~0.38 pF)
        s1 = s1.replace('w=13.8142 l=13.8142', 'w=%.6g l=%.6g' % ((13.8142400438 * math.sqrt(q['cc1scale']),) * 2))
    if q.get('rz1'):   # stage-1 CMFB compensation zero resistor (P12: 3k)
        s1 = s1.replace('RZP zp voutp 3k', 'RZP zp voutp %.6g' % q['rz1']).replace('RZN zn voutn 3k', 'RZN zn voutn %.6g' % q['rz1'])
    L = [s1]
    mos = o.mos
    L.append('.subckt ota1ct vss iref vdd vinn vinp vocm voutn voutp chp chpb')
    L.append('XS1 vss iref vdd vinn vinp vocm1 o1n o1p chp chpb ota1c')
    # replica for the stage-1 CM reference
    L.append(mos('XREP', 'vocm1', 'vocm1', 'vdd', 'vdd', 'p', q['Wrep'], q['L2p'], max(1, round(q['NF2p'] * q['Wrep'] / q['W2p']))))
    L.append(mos('XRS', 'vocm1', 'iref', 'vss', 'vss', 'n', q['Wrs'], 0.5, max(1, round(q['Wrs'] / 12))))
    # stage 2
    L.append(mos('X2PP', 'voutp', 'o1n', 'vdd', 'vdd', 'p', q['W2p'], q['L2p'], q['NF2p']))
    L.append(mos('X2PN', 'voutn', 'o1p', 'vdd', 'vdd', 'p', q['W2p'], q['L2p'], q['NF2p']))
    L.append(mos('X2NP', 'voutp', 'vctrl2', 'vss', 'vss', 'n', q['W2n'], q['L2n'], q['NF2n']))
    L.append(mos('X2NN', 'voutn', 'vctrl2', 'vss', 'vss', 'n', q['W2n'], q['L2n'], q['NF2n']))
    s = mim_side(q['Cc'])
    L += ['RZP o1n zp %.6g' % q['Rz'], o.cap_mim('XCCP', 'zp', 'voutp', s),
          'RZN o1p zn %.6g' % q['Rz'], o.cap_mim('XCCN', 'zn', 'voutn', s)]
    ss = mim_side(q['CS2'])
    if q.get('cmfb2', 'amp') == 'res':
        # resistive CM sense straight onto the NMOS load gates (single-pole local loop)
        L += ['RS2P voutp vctrl2 %.6g' % q['RS2'], 'RS2N voutn vctrl2 %.6g' % q['RS2'],
              o.cap_mim('XC2P', 'voutp', 'vctrl2', ss), o.cap_mim('XC2N', 'voutn', 'vctrl2', ss)]
    else:
        # CMFB2 (same error-amplifier topology as the stage-1 CMFB)
        L += ['RS2P voutp cms2 %.6g' % q['RS2'], 'RS2N voutn cms2 %.6g' % q['RS2'],
              o.cap_mim('XC2P', 'voutp', 'cms2', ss), o.cap_mim('XC2N', 'voutn', 'cms2', ss),
              mos('XM2S', 'dg2', 'cms2', 'ct2', 'vss', 'n', 4.8, 0.5, 1),
              mos('XM2R', 'vctrl2', 'vocm', 'ct2', 'vss', 'n', 4.8, 0.5, 1),
              mos('XM2T', 'ct2', 'iref', 'vss', 'vss', 'n', q['Wcmt2'], 0.5, max(1, round(q['Wcmt2'] / 9.6))),
              mos('XM2L', 'dg2', 'dg2', 'vdd', 'vdd', 'p', 53.76, 4.9, 7),
              mos('XM2LO', 'vctrl2', 'dg2', 'vdd', 'vdd', 'p', 53.76, 4.9, 7)]
    if q.get('Cv1', 0) > 0:   # extra compensation at the stage-1 CMFB control node (to vdd)
        L.append(o.cap_mim('XCV1', 'xs1.vctrl' if False else 'vctrl1x', 'vdd', mim_side(q['Cv1'])))
    if q.get('Cv2', 0) > 0:   # extra compensation at the stage-2 CMFB control node (to vss)
        L.append(o.cap_mim('XCV2', 'vctrl2', 'vss', mim_side(q['Cv2'])))
    L.append('.ends ota1ct')
    return '\n'.join(L)


def head(p1, q):
    return ('* ota1ct harness\n%s\n%s\nVDD vdd 0 1.8\nVCM vcm 0 0.9\nIREF vdd iref %.6g\nVCHP chp 0 1.8\nVCHPB chpb 0 0\n'
            % (o.LIB, subckts(p1, q), p1['iref']))


def load(cp=2e-12):
    """Integrator-like load on each output (virtual node not fed back)."""
    return ('CFP op xp %g\nCFN on xn %g\nRXP xp vcm %g\nRXN xn vcm %g\nCXP xp 0 %g\nCXN xn 0 %g\nRLP op vcm %g\nRLN on vcm %g\n'
            % (C1, C1, RVG, RVG, cp, cp, RL, RL))


def openloop(p1, q, cp=2e-12):
    deck = head(p1, q) + ('VIP ip 0 dc 0.9 ac 0.5\nVIN im 0 dc 0.9 ac 0.5 180\n'
                          'XO 0 iref vdd im ip vcm on op chp chpb ota1ct\n' + load(cp) +
                          '.control\nset wr_singlescale\nset wr_vecnames\nop\nprint i(VDD) v(op) v(on) v(xo.o1p) v(xo.o1n) v(xo.vocm1) v(xo.vctrl2)\n'
                          'ac dec 40 1 1e9\nlet g=v(op)-v(on)\nwrdata ac.dat mag(g) ph(g)\n'
                          'noise v(op,on) VIP dec 20 10 1e8\nsetplot noise1\nwrdata nz.dat inoise_spectrum\n'
                          '.endc\n.end\n')
    out, f = o._run(deck)
    if 'ac.dat' not in f:
        raise RuntimeError(out[-3000:])
    a = o._table(f['ac.dat'])
    fr, mag, ph = a[:, 0], a[:, 1], np.unwrap(a[:, 2]) * 180 / np.pi
    db = 20 * np.log10(mag)
    ix = np.where((db[:-1] > 0) & (db[1:] <= 0))[0][0]
    t = db[ix] / (db[ix] - db[ix + 1])
    ugb = 10 ** ((1 - t) * np.log10(fr[ix]) + t * np.log10(fr[ix + 1]))
    pm = 180 + (1 - t) * ph[ix] + t * ph[ix + 1]
    # gain margin: gain where the phase crosses -180
    k = np.where(ph < -180)[0]
    gm_db = -db[k[0]] if len(k) else np.inf
    n = o._table(f['nz.dat'])
    fn, vn = n[:, 0], n[:, 1]
    band = lambda lo, hi: math.sqrt(np.trapz(vn[(fn >= lo) & (fn <= hi)] ** 2, fn[(fn >= lo) & (fn <= hi)]))
    g = lambda nm: float(re.search(r'%s\s*=\s*([-+\deE.]+)' % re.escape(nm), out, re.I).group(1))
    return dict(A0=db[0], UGB_MHz=ugb / 1e6, PM=pm, GM_dB=gm_db, P_mW=1.8 * abs(g('i(vdd)')) * 1e3,
                vout_cm=(g('v(op)') + g('v(on)')) / 2, vout_dm=g('v(op)') - g('v(on)'),
                o1_cm=(g('v(xo.o1p)') + g('v(xo.o1n)')) / 2, vocm1=g('v(xo.vocm1)'), vctrl2=g('v(xo.vctrl2)'),
                n1k=np.interp(1e3, fn, vn) * 1e9, n10k=np.interp(1e4, fn, vn) * 1e9, n1M=np.interp(1e6, fn, vn) * 1e9,
                rms_156_20k=band(156.25, 2e4) * 1e6)


def opcheck(p1, q):
    names = {'xs1.xinp': 'n', 'xs1.xtail': 'n', 'xs1.xncp': 'n', 'xs1.xpcn': 'p', 'xs1.xptn': 'p',
             'x2pp': 'p', 'x2np': 'n', 'xrep': 'p', 'xm2r': 'n', 'xm2s': 'n'}
    deck = head(p1, q) + ('VIP ip 0 0.9\nVIN im 0 0.9\nXO 0 iref vdd im ip vcm on op chp chpb ota1ct\n' + load() + '.control\nop\n')
    for n, t in names.items():
        for k in ['id', 'vds', 'vdsat', 'gm', 'gds']:
            deck += 'print @m.xo.%s.msky130_fd_pr__%sfet_01v8[%s]\n' % (n, t, k)
    deck += '.endc\n.end\n'
    out, _ = o._run(deck)
    r = {}
    for n, t in names.items():
        def g(k):
            m = re.search(r'@m\.xo\.%s\.msky130_fd_pr__%sfet_01v8\[%s\]\s*=\s*([-+\deE.]+)' % (re.escape(n), t, k), out, re.I)
            return float(m.group(1)) if m else float('nan')
        r[n] = dict(id=abs(g('id')), margin=abs(g('vds')) - abs(g('vdsat')), gm=g('gm'), gmgds=g('gm') / g('gds'))
    return r


def report(p1, q, label=''):
    ol = openloop(p1, q)
    op = opcheck(p1, q)
    print('== %s' % label)
    print('  P %.3f mW | out CM %.3f V (DM offset %.2f mV) | o1 CM %.3f vocm1 %.3f vctrl2 %.3f'
          % (ol['P_mW'], ol['vout_cm'], ol['vout_dm'] * 1e3, ol['o1_cm'], ol['vocm1'], ol['vctrl2']))
    print('  loaded open loop: A0 %.1f dB  UGB %.2f MHz  PM %.1f deg  GM %.1f dB'
          % (ol['A0'], ol['UGB_MHz'], ol['PM'], ol['GM_dB']))
    print('  in-ref diff noise (static chop): 1k %.1f 10k %.2f 1M %.2f nV/rtHz; 156 Hz-20 kHz %.3f uV'
          % (ol['n1k'], ol['n10k'], ol['n1M'], ol['rms_156_20k']))
    print('  devices: ' + ' | '.join('%s Id %.1fuA gm %.2fmS gm/Id %.0f margin %.0fmV gm/gds %.0f'
                                     % (k.replace('xs1.', ''), v['id'] * 1e6, v['gm'] * 1e3, v['gm'] / v['id'] if v['id'] else 0,
                                        v['margin'] * 1e3, v['gmgds']) for k, v in op.items()))
    return ol, op


CHOPPED = ('xs1.xinp', 'xs1.xinn', 'xs1.xtail', 'xs1.xgi', 'xs1.xdo')


def noise_breakdown(p1, q, freqs=(1e3, 1e6), cp=2e-12):
    """Input-referred differential noise per device (static chop state) and a
    chopped estimate: devices inside the chopper (input pair, tail, chopper
    switches) keep only their non-1/f part; all others keep everything."""
    deck = head(p1, q) + ('VIP ip 0 dc 0.9 ac 0.5\nVIN im 0 dc 0.9 ac 0.5 180\nXO 0 iref vdd im ip vcm on op chp chpb ota1ct\n'
                          + load(cp) + '.control\nset wr_singlescale\nset wr_vecnames\n')
    res = {}
    for k, f0 in enumerate(freqs):
        deck += 'noise v(op,on) VIP lin 1 %g %g 1\nsetplot noise%d\nwrdata nb%d.dat all\n' % (f0, f0, 2 * k + 1, k)
    deck += '.endc\n.end\n'
    out, f = o._run(deck)
    for k, f0 in enumerate(freqs):
        lines = f['nb%d.dat' % k].split('\n')
        names = lines[0].split()
        vals = [float(x) for x in lines[1].split()]
        d = dict(zip(names, vals))
        gain = d['onoise_spectrum'] / d['inoise_spectrum']
        dev = {}
        for nm, v in d.items():
            m = re.match(r'onoise[._]?(?:m\.)?(?:r\.)?xo\.(.+?)(?:\.msky130_fd_pr__\w+)?$', nm)
            if m and not nm.endswith(('_1overf', '_thermal')) and '.1overf' not in nm and not re.search(r'\.(id|ig\w|rb\w+|rd|rg|rs)$', nm):
                base = m.group(1)
                fl = d.get(nm + '.1overf', d.get(nm + '_1overf', 0.0))
                dev[base] = ((v / gain) ** 2, (fl / gain) ** 2)
        tot = d['inoise_spectrum']
        chop = sum((a - b) if base.startswith(CHOPPED) else a for base, (a, b) in dev.items())
        res[f0] = dict(total=tot, chopped=math.sqrt(max(chop, 0)), dev=dev)
    return res


def print_breakdown(res, top=10):
    for f0, r in res.items():
        print('  f=%g Hz: static %.2f nV/rtHz, chopped estimate %.2f nV/rtHz; largest (total, of which 1/f):' % (f0, r['total'] * 1e9, r['chopped'] * 1e9))
        items = sorted(r['dev'].items(), key=lambda kv: -kv[1][0])[:top]
        print('    ' + ', '.join('%s %.2f(%.2f)' % (k.replace('xs1.', ''), math.sqrt(a) * 1e9, math.sqrt(b) * 1e9) for k, (a, b) in items))


if __name__ == '__main__':
    report(stage1(0.5, 0.5), DEF2, 'first cut: P12 x0.5 + PMOS CS stage 2')


V1 = dict(DEF2, Wrs=18, Cc=12e-12, Rz=1500.0, cmfb2='res', W2n=8.0, L2n=2.0, NF2n=1, cc1scale=10.0)
BEST = dict(V1, Cc=8e-12)   # v2 (2026-09-27): Cc 12 -> 8 pF, UGB 13 -> 17.6 MHz, removes the HD3


def tran_check(p1, q, chop=True, cp=2e-12, dstep=0.2286, fchop=2.56e6):
    """Closed-loop integrator (Rin = Rdac = 6.8k, C1, RL) with an NRZ DAC square
    wave (+/-dstep/2 differential, period 2 Ts, edges at 0.1 Ts) and optional
    chopper clocks (flip at 0.5 Ts). Reports virtual-node excursion and the
    output deviation from the ideal integrator response."""
    ts = 1 / 5.12e6
    half = dstep / 4
    chp = ('VCHP chp 0 pulse(0 1.8 %g 100p 100p %g %g)\nVCHPB chpb 0 pulse(1.8 0 %g 100p 100p %g %g)\n'
           % (0.5 * ts, 0.5 / fchop - 100e-12, 1 / fchop, 0.5 * ts, 0.5 / fchop - 100e-12, 1 / fchop)) if chop else \
          'VCHP chp 0 1.8\nVCHPB chpb 0 0\n'
    deck = ('* tran\n%s\n%s\nVDD vdd 0 1.8\nVCM vcm 0 0.9\nIREF vdd iref %.6g\n%s'
            'VDP dp 0 pulse(%g %g %g 20p 20p %g %g)\nVDN dn 0 pulse(%g %g %g 20p 20p %g %g)\n'
            'RIP vcm xn 6800\nRIN vcm xp 6800\nRDP dp xn 6800\nRDN dn xp 6800\n'
            'CFP op xn %g\nCFN on xp %g\nRFP op xn 34k noisy=0\nRFN on xp 34k noisy=0\n'
            'CPN xn 0 %g\nCPP xp 0 %g\nRLP op vcm %g\nRLN on vcm %g\n'
            'XO 0 iref vdd xn xp vcm on op chp chpb ota1ct\n'
            '.control\nset wr_singlescale\noption reltol=1e-5 abstol=1e-12\ntran 20p 12u 0 50p\n'
            'let vo=v(op)-v(on)\nlet vx=v(xp)-v(xn)\nlet vcmo=(v(op)+v(on))/2\nwrdata tr.dat vo vx vcmo\n.endc\n.end\n') % (
        o.LIB, subckts(p1, q), p1['iref'], chp,
        0.9 - half, 0.9 + half, 0.1 * ts, ts - 20e-12, 2 * ts,
        0.9 + half, 0.9 - half, 0.1 * ts, ts - 20e-12, 2 * ts,
        C1, C1, cp, cp, RL, RL)
    out, f = o._run(deck)
    if 'tr.dat' not in f:
        raise RuntimeError(out[-2000:])
    a = np.array([[float(x) for x in l.split()] for l in f['tr.dat'].splitlines() if l.strip()])
    t, vo, vx, vcm = a[:, 0], a[:, 1], a[:, 2], a[:, 3]
    m = t > 8e-6
    # ideal: slope = +/- dstep/(Rin C1) (differential); compare shape after removing mean
    k = 1 / (6800 * C1)
    dac = np.where(((t - 0.1 * ts) % (2 * ts)) < ts, -dstep / 2, dstep / 2)
    # ideal leaky integrator (same 680k DC path): dv/dt = -k*dac - v/(680k*C1)
    ideal = np.zeros_like(t)
    for i in range(1, len(t)):
        dt = t[i] - t[i - 1]
        ideal[i] = ideal[i - 1] + dt * (-k * dac[i - 1] - ideal[i - 1] / (34e3 * C1))
    err = (vo - ideal)[m]
    err -= err.mean()
    return dict(vx_pk_mV=np.max(np.abs(vx[m])) * 1e3, vx_rms_mV=np.sqrt(np.mean(vx[m] ** 2)) * 1e3,
                out_pp_mV=np.ptp(vo[m]) * 1e3, err_pp_mV=np.ptp(err) * 1e3, cm_pp_mV=np.ptp(vcm[m]) * 1e3,
                cm_mean=vcm[m].mean())


def cm_kick(p1, q, cp=2e-12, extra=''):
    """Closed-loop integrator at rest (DAC = VCM); 20 ns, 10 uA common-mode
    current pulse into both outputs at 1 us. Returns ringing frequency and
    envelope decay of the output CM and stage-1 CM."""
    deck = ('* cm kick\n%s\n%s\nVDD vdd 0 1.8\nVCM vcm 0 0.9\nIREF vdd iref %.6g\nVCHP chp 0 1.8\nVCHPB chpb 0 0\n'
            'RIP vcm xn 6800\nRIN vcm xp 6800\nRDP vcm xn 6800\nRDN vcm xp 6800\n'
            'CFP op xn %g\nCFN on xp %g\nRFP op xn 34k\nRFN on xp 34k\nCPN xn 0 %g\nCPP xp 0 %g\nRLP op vcm %g\nRLN on vcm %g\n'
            'IKP 0 op pulse(0 10u 1u 1n 1n 20n 1)\nIKN 0 on pulse(0 10u 1u 1n 1n 20n 1)\n%s'
            'XO 0 iref vdd xn xp vcm on op chp chpb ota1ct\n'
            '.control\nset wr_singlescale\noption reltol=1e-5\ntran 50p 6u 0 100p\n'
            'let c2=(v(op)+v(on))/2\nlet c1=(v(xo.o1p)+v(xo.o1n))/2\nwrdata cm.dat c2 c1\n.endc\n.end\n') % (
        o.LIB, subckts(p1, q), p1['iref'], C1, C1, cp, cp, RL, RL, extra)
    out, f = o._run(deck)
    if 'cm.dat' not in f:
        raise RuntimeError(out[-2000:])
    a = np.array([[float(x) for x in l.split()] for l in f['cm.dat'].splitlines() if l.strip()])
    t = a[:, 0]
    res = {}
    for j, nm in [(1, 'out'), (2, 'o1')]:
        y = a[:, j]
        base = np.interp(0.95e-6, t, y)
        w1 = (t > 1.1e-6) & (t < 2.1e-6)
        w2 = (t > 4.9e-6) & (t < 5.9e-6)
        ti = np.arange(1.1e-6, 5.9e-6, 0.5e-9)
        yi = np.interp(ti, t, y) - base
        Y = np.abs(np.fft.rfft(yi * np.hanning(len(yi))))
        fr = np.fft.rfftfreq(len(yi), 0.5e-9)
        res[nm] = dict(pk1_mV=np.max(np.abs(y[w1] - base)) * 1e3, pk_late_mV=np.max(np.abs(y[w2] - base)) * 1e3,
                       f_MHz=fr[np.argmax(Y[1:]) + 1] / 1e6)
    return res
