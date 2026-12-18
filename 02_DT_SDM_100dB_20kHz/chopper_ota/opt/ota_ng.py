#!/usr/bin/env python3
"""ngspice design harness for the chopped first-stage OTA (native SKY130 models,
automatic bin selection). Topology = ota1_chop of build_chop_model.py:
NMOS-input telescopic cascode, gate chopper, drain chopper at the NMOS-cascode
sources, internal bias rails, continuous-time CMFB. Every size is a parameter.

Test benches (static chop state chp=vdd, chpb=0 unless noted):
  openloop : 17 pF/side load, A0/UGB/PM + differential input-referred noise
             (raw iprobe value = full differential; NOT divided by 2)
  clnoise  : integration-phase feedback network (Cs, Ci, Cp inherent, Cext),
             virtual-node differential noise integrated 1 Hz..3 GHz ->
             per-sample sigma and in-band estimate sigma/sqrt(OSR... fs/2/BW)
  step     : integration-phase charge step, settling error at t_int
  op       : operating point, saturation margins
"""
from pathlib import Path
import math
import re
import subprocess
import tempfile

import numpy as np

NG = r"E:/analog_Design/sdm_100dB_20kHz/ota/tools/Spice64/bin/ngspice_con.exe"
LIB = '.lib "E:/Qoder_proj/sky130_pdk/sky130/continuous/sky130.lib.spice" tt'
KT = 1.380649e-23 * 300.15

# T2 as frozen by the previous design (only the input pair model was wrong).
T2 = dict(
    Lin=1.5, Win=244.8, NFin=12,
    Wtail=326.4, NFtail=24,
    Wgn=4, Wgp=8,            # gate chopper TG (tgsmall)
    Wdn=16, Wdp=32,          # drain chopper TG (tg)
    Wnc=36.4, NFnc=2, Lnc=0.7,
    Wpc=70.72, NFpc=4, Lpc=0.35,
    Wpt=913.92, NFpt=56, Lpt=4.9, Rdeg=0.0,
    R1=28571.42857, R2=34285.71429,
    iref=35e-6,
)


def mos(name, d, g, s, b, kind, w, l, nf=1, mult=1):
    nf = max(1, int(nf))
    ad = 0.29 * w
    pd = 2 * w + 0.58 * nf
    return ('%s %s %s %s %s sky130_fd_pr__%sfet_01v8 l=%.6g w=%.6g nf=%d ad=%.6g as=%.6g pd=%.6g ps=%.6g mult=%d'
            % (name, d, g, s, b, kind, l, w, nf, ad, ad, pd, pd, mult))


def cap_mim(name, a, b, side):
    return '%s %s %s sky130_fd_pr__cap_mim_m3_1 w=%.6g l=%.6g' % (name, a, b, side, side)


def subckts(p):
    L = []
    for nm, wn, wp in [('tgin', p['Wgn'], p['Wgp']), ('tgd', p['Wdn'], p['Wdp'])]:
        L.append('.subckt %s a b en enb vdd vss' % nm)
        L.append(mos('XN', 'a', 'en', 'b', 'vss', 'n', wn, 0.15, max(1, round(wn / 8))))
        L.append(mos('XP', 'a', 'enb', 'b', 'vdd', 'p', wp, 0.15, max(1, round(wp / 8))))
        L.append('.ends %s' % nm)
    L.append('.subckt ota1c vss iref vdd vinn vinp vocm voutn voutp chp chpb')
    L.append(mos('XREF', 'iref', 'iref', 'vss', 'vss', 'n', 48, 0.5, 4))
    L.append(mos('XTAIL', 'tail', 'iref', 'vss', 'vss', 'n', p['Wtail'], 0.5, p['NFtail']))
    L.append(mos('XINP', 'd1', 'g1', 'tail', 'vss', 'n', p['Win'], p['Lin'], p['NFin']))
    L.append(mos('XINN', 'd2', 'g2', 'tail', 'vss', 'n', p['Win'], p['Lin'], p['NFin']))
    L += ['XGI1 vinp g1 chp chpb vdd vss tgin', 'XGI2 vinn g1 chpb chp vdd vss tgin',
          'XGI3 vinn g2 chp chpb vdd vss tgin', 'XGI4 vinp g2 chpb chp vdd vss tgin',
          'XDO1 d1 a1 chp chpb vdd vss tgd', 'XDO2 d1 a2 chpb chp vdd vss tgd',
          'XDO3 d2 a2 chp chpb vdd vss tgd', 'XDO4 d2 a1 chpb chp vdd vss tgd']
    L.append(mos('XNCP', 'voutn', 'vcn', 'a1', 'vss', 'n', p['Wnc'], p['Lnc'], p['NFnc']))
    L.append(mos('XNCN', 'voutp', 'vcn', 'a2', 'vss', 'n', p['Wnc'], p['Lnc'], p['NFnc']))
    L.append(mos('XPCN', 'voutn', 'vbpc', 'pn', 'pn', 'p', p['Wpc'], p['Lpc'], p['NFpc']))
    L.append(mos('XPCP', 'voutp', 'vbpc', 'pp', 'pp', 'p', p['Wpc'], p['Lpc'], p['NFpc']))
    top_n, top_p = ('vdd', 'vdd') if p['Rdeg'] <= 0 else ('sdn', 'sdp')
    L.append(mos('XPTN', 'pn', 'vctrl', top_n, 'vdd', 'p', p['Wpt'], p['Lpt'], p['NFpt']))
    L.append(mos('XPTP', 'pp', 'vctrl', top_p, 'vdd', 'p', p['Wpt'], p['Lpt'], p['NFpt']))
    if p['Rdeg'] > 0:
        L += ['RDN vdd sdn %.6g' % p['Rdeg'], 'RDP vdd sdp %.6g' % p['Rdeg']]
    L += [mos('XR1', 'vdd', 'vocm', 'srep', 'vss', 'n', 115.2, 6, 12),
          mos('XT1', 'srep', 'iref', 'vss', 'vss', 'n', 19.2, 0.5, 2),
          mos('XPB2', 'vcn', 'vbp', 'vdd', 'vdd', 'p', 16, 0.7, 1),
          mos('XD1', 'vcn', 'vcn', 'x1', 'vss', 'n', 4.28, 0.7, 1),
          'R1 x1 srep %.6g' % p['R1'],
          'RB2 vdd x2 %.6g' % p['R2'],
          mos('XDP1', 'vbpc', 'vbpc', 'x2', 'x2', 'p', 8.32, 0.35, 1),
          mos('XT4', 'vbpc', 'iref', 'vss', 'vss', 'n', 9.6, 0.5, 1),
          mos('XPM', 'vbp', 'vbp', 'vdd', 'vdd', 'p', 19.2, 0.7, 1),
          mos('XT5', 'vbp', 'iref', 'vss', 'vss', 'n', 11.52, 0.5, 1),
          'RSP voutp vcm_sense 4.7Meg', 'RSN voutn vcm_sense 4.7Meg',
          cap_mim('XCSP', 'voutp', 'vcm_sense', 8.51025403784),
          cap_mim('XCSN', 'voutn', 'vcm_sense', 8.51025403784),
          mos('XCMS', 'dg', 'vcm_sense', 'cmt', 'vss', 'n', 4.8, 0.5, 1),
          mos('XCMR', 'vctrl', 'vocm', 'cmt', 'vss', 'n', 4.8, 0.5, 1),
          mos('XCMT', 'cmt', 'iref', 'vss', 'vss', 'n', p.get('Wcmt', 9.6), 0.5, max(1, round(p.get('Wcmt', 9.6) / 9.6))),
          mos('XCML', 'dg', 'dg', 'vdd', 'vdd', 'p', 53.76, 4.9, 7),
          mos('XCMLO', 'vctrl', 'dg', 'vdd', 'vdd', 'p', 53.76, 4.9, 7),
          cap_mim('XCCP', 'vctrl', 'zp', 13.8142400438), 'RZP zp voutp 3k',
          cap_mim('XCCN', 'vctrl', 'zn', 13.8142400438), 'RZN zn voutn 3k']
    L.append('.ends ota1c')
    return '\n'.join(L)


def _run(deck):
    with tempfile.TemporaryDirectory() as td:
        sp = Path(td) / 'x.sp'
        sp.write_text(deck)
        out = subprocess.run([NG, '-b', str(sp)], capture_output=True, text=True, cwd=td)
        files = {f.name: f.read_text() for f in Path(td).glob('*.dat')}
    return out.stdout + out.stderr, files


def _head(p):
    return '* ota harness\n%s\n%s\nVDD vdd 0 1.8\nVCM vcm 0 0.9\nIREF vdd iref %.6g\nVCHP chp 0 1.8\nVCHPB chpb 0 0\n' % (
        LIB, subckts(p), p['iref'])


def _table(txt):
    rows = [l.split() for l in txt.strip().splitlines()[1:]]
    return np.array([[float(x) for x in r] for r in rows])


def openloop(p, cload=17e-12):
    deck = _head(p) + ('VIP ip 0 dc 0.9 ac 0.5\nVIN im 0 dc 0.9 ac 0.5 180\n'
                       'XO 0 iref vdd im ip vcm on op chp chpb ota1c\nCLP op 0 %g\nCLN on 0 %g\n'
                       '.control\nset wr_singlescale\nset wr_vecnames\nop\nprint i(VDD) v(op) v(on)\n'
                       'ac dec 40 0.1 1e9\nlet g=v(op)-v(on)\nwrdata ac.dat mag(g) ph(g)\n'
                       'noise v(op,on) VIP dec 20 10 1e8\nsetplot noise1\nwrdata nz.dat inoise_spectrum\n'
                       '.endc\n.end\n') % (cload, cload)
    out, f = _run(deck)
    a = _table(f['ac.dat'])
    fr, mag, ph = a[:, 0], a[:, 1], np.unwrap(a[:, 2]) * 180 / np.pi
    db = 20 * np.log10(mag)
    ix = np.where((db[:-1] > 0) & (db[1:] <= 0))[0][0]
    q = db[ix] / (db[ix] - db[ix + 1])
    ugb = 10 ** ((1 - q) * np.log10(fr[ix]) + q * np.log10(fr[ix + 1]))
    pm = 180 + (1 - q) * ph[ix] + q * ph[ix + 1]
    n = _table(f['nz.dat'])
    fn, vn = n[:, 0], n[:, 1]
    band = lambda lo, hi: math.sqrt(np.trapz(vn[(fn >= lo) & (fn <= hi)] ** 2, fn[(fn >= lo) & (fn <= hi)]))
    idd = abs(float(re.search(r'i\(vdd\)\s*=\s*([-+\deE.]+)', out, re.I).group(1)))
    return dict(A0=db[0], UGB=ugb / 1e6, PM=pm, P_mW=1.8 * idd * 1e3,
                n1k=np.interp(1e3, fn, vn) * 1e9, n100k=np.interp(1e5, fn, vn) * 1e9,
                n10M=np.interp(1e7, fn, vn) * 1e9, rms1k20k=band(1e3, 2e4) * 1e6)


def clnoise(p, Cs=20e-12, Ci=40e-12, Cext=1e-12, osr=128):
    """Integration-phase network, per side: Cs from virtual node to vcm, Ci from
    the opposite output to the virtual node, Cext on each output. Noiseless
    1 GOhm DC paths. Returns per-sample sigma of the virtual-node differential
    voltage (input-referred charge error / Cs) and the in-band estimate."""
    deck = _head(p) + ('XO 0 iref vdd an ap vcm on op chp chpb ota1c\n'
                       'CSP ap vcm %g\nCSN an vcm %g\nCIP on ap %g\nCIN op an %g\nCLP op 0 %g\nCLN on 0 %g\n'
                       'RVP ap vcm 1e9 noisy=0\nRVN an vcm 1e9 noisy=0\nRFP on ap 1e9 noisy=0\nRFN op an 1e9 noisy=0\n'
                       'VDUM dum 0 dc 0 ac 1\nRDUM dum 0 1\n'
                       '.control\nset wr_singlescale\nnoise v(ap,an) VDUM dec 20 1 3e9\nsetplot noise1\nwrdata nz.dat onoise_spectrum\n'
                       '.endc\n.end\n') % (Cs, Cs, Ci, Ci, Cext, Cext)
    out, f = _run(deck)
    n = _table(f['nz.dat'])
    fn, vn = n[:, 0], n[:, 1]
    m = fn >= 1e3            # exclude the artificial DC-path corner
    sigma = math.sqrt(np.trapz(vn[m] ** 2, fn[m]))
    return dict(sigma_uV=sigma * 1e6, inband_uV=sigma / math.sqrt(osr) * 1e6,
                vx_white_nV=np.interp(1e6, fn, vn) * 1e9)


def step(p, dU_list=(0.02, 0.1, 0.2, 0.3), Cs=20e-12, Ci=40e-12, Cext=1e-12, t_int=(79.66e-9, 84.46e-9)):
    """Integration-phase charge step: Cs bottom plates step by +/-dU/2 at t=1ns
    (1 ps edge) with top plates on the virtual nodes. Ideal final output
    = dU*Cs/Ci differential (sign per topology). Returns relative error at
    each t_int, taking the final value from a long settle (2 us)."""
    res = []
    for dU in dU_list:
        deck = _head(p) + ('XO 0 iref vdd an ap vcm on op chp chpb ota1c\n'
                           'VBP bp 0 pwl(0 0.9 1n 0.9 1.05n %.6g)\nVBN bn 0 pwl(0 0.9 1n 0.9 1.05n %.6g)\n'
                           'CSP ap bp %g\nCSN an bn %g\nCIP on ap %g\nCIN op an %g\nCLP op 0 %g\nCLN on 0 %g\n'
                           'RVP ap vcm 1e12 noisy=0\nRVN an vcm 1e12 noisy=0\n'
                           '.control\nset wr_singlescale\noption reltol=1e-6 abstol=1e-13 vntol=1e-9\n'
                           'op\ntran 10p 2.001u 0 20p\nlet vo=v(op)-v(on)\nlet vx=v(ap)-v(an)\nwrdata st.dat vo vx\n.endc\n.end\n') % (
            0.9 + dU / 2, 0.9 - dU / 2, Cs, Cs, Ci, Ci, Cext, Cext)
        out, f = _run(deck)
        a = np.array([[float(x) for x in l.split()] for l in f['st.dat'].splitlines()])
        t, vo, vx = a[:, 0], a[:, 1], a[:, 2]
        v0 = np.interp(0.9e-9, t, vo)
        x0 = np.interp(0.9e-9, t, vx)
        vfin = vo[-1]
        row = {'dU': dU, 'final_V': vfin - v0}
        for ti in t_int:
            row['err_%.1fns' % (ti * 1e9)] = (np.interp(1e-9 + ti, t, vo) - vfin) / (vfin - v0)
        early = (t > 1.05e-9) & (t < 3e-9)
        row['kick'] = (np.max(np.abs(vx[early] - x0))) / dU          # virtual-node jump / dU
        late = t > 1e-9 + 0.25 * t_int[0]
        row['overshoot_%'] = 100 * (np.max((vo[late] - vfin) * np.sign(vfin - v0)) / abs(vfin - v0))
        res.append(row)
    return res


def op(p):
    deck = _head(p) + ('VIP ip 0 0.9\nVIN im 0 0.9\nXO 0 iref vdd im ip vcm on op chp chpb ota1c\nCLP op 0 17p\nCLN on 0 17p\n'
                       '.control\nop\n')
    names = ['xinp', 'xtail', 'xncp', 'xpcn', 'xptn']
    for n in names:
        for k in ['id', 'vds', 'vdsat', 'gm', 'gds', 'vgs']:
            deck += 'print @m.xo.%s.msky130_fd_pr__%sfet_01v8[%s]\n' % (n, 'p' if n in ('xpcn', 'xptn') else 'n', k)
    deck += 'print v(xo.vctrl) v(xo.vbpc) v(xo.vcn) v(xo.tail) v(xo.pn) v(op) v(on)\n.endc\n.end\n'
    out, _ = _run(deck)
    r = {}
    for n in names:
        g = lambda k: float(re.search(r'@m\.xo\.%s\.msky130_fd_pr__[np]fet_01v8\[%s\]\s*=\s*([-+\deE.]+)' % (n, k), out, re.I).group(1))
        r[n] = dict(id=abs(g('id')), margin=abs(g('vds')) - abs(g('vdsat')), gm=g('gm'), gmgds=g('gm') / g('gds'))
    for v in ['vctrl', 'vbpc', 'vcn', 'tail', 'pn']:
        r[v] = float(re.search(r'v\(xo\.%s\)\s*=\s*([-+\deE.]+)' % v, out, re.I).group(1))
    return r


def summary(p, label=''):
    o = op(p)
    ol = openloop(p)
    cl = clnoise(p)
    st = step(p)
    print('== %s' % label)
    print('  op: Id_in=%.1fuA gm_in=%.3fmS gm/Id=%.1f | margins mV: IN %.0f NC %.0f PC %.0f PT %.0f TAIL %.0f | gm/gds IN %.0f PT %.0f | vctrl %.3f vbpc %.3f pn %.3f'
          % (o['xinp']['id'] * 1e6, o['xinp']['gm'] * 1e3, o['xinp']['gm'] / o['xinp']['id'], o['xinp']['margin'] * 1e3,
             o['xncp']['margin'] * 1e3, o['xpcn']['margin'] * 1e3, o['xptn']['margin'] * 1e3, o['xtail']['margin'] * 1e3,
             o['xinp']['gmgds'], o['xptn']['gmgds'], o['vctrl'], o['vbpc'], o['pn']))
    print('  openloop(17pF): A0=%.2f dB UGB=%.2f MHz PM=%.1f P=%.3f mW | in-ref diff noise: 1k %.1f, 100k %.2f, 10M %.2f nV/rtHz; 1k-20k %.2f uV'
          % (ol['A0'], ol['UGB'], ol['PM'], ol['P_mW'], ol['n1k'], ol['n100k'], ol['n10M'], ol['rms1k20k']))
    print('  int-phase noise: vx white %.2f nV/rtHz, per-sample sigma %.1f uV, in-band est %.2f uV'
          % (cl['vx_white_nV'], cl['sigma_uV'], cl['inband_uV']))
    for r in st:
        print('  step dU=%.2fV: final %.4f V  kick vx/dU %.2f  err@79.7ns %+.2e  err@84.5ns %+.2e  overshoot %.1f%%'
              % (r['dU'], r['final_V'], r['kick'], r['err_79.7ns'], r['err_84.5ns'], r['overshoot_%']))
    return o, ol, cl, st


if __name__ == '__main__':
    summary(T2, 'T2 (L=1.5, as frozen; native bins)')
