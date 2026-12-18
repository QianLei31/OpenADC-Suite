#!/usr/bin/env python3
"""Run the CT hybrid testbench (transistor OTA1, rest ideal) in Spectre and
compute SNDR from the strobed quantizer codes. Python 3.6 compatible.

Testbench: see build_ct_hybrid.py. Input 4531.25 Hz (bin 29 of 32768),
-2 dBFS (0.63546 V peak diff), phase 0.173 rad, fs 5.12 MHz.
FFT: last N codes after `warmup`, periodic Hann, signal bins k-1..k+1,
noise+distortion = bins 1..floor(BW*N/fs) except signal (same as MATLAB
model/measure_sndr.m and virtuoso/run_oa_fft.py).
"""
import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CT = Path('$PROJECT_ROOT/CT_DSM_100dB_20kHz')
VA = CT / 'virtuoso/ct_dsm'
sys.path.insert(0, str(CT / 'virtuoso/scripts'))
from psf_ascii import read_psf  # noqa: E402

SPECTRE = '/eda/cadence/SPECTRE211/tools/bin/spectre'
FS = 5.12e6
TS = 1 / FS
PROFILES = {
    'ref': dict(reltol=1e-6, vabstol=1e-9, iabstol=1e-13, errpreset='conservative', maxstep=2e-9, method='gear2only'),
    'fast': dict(reltol=1e-5, vabstol=1e-8, iabstol=1e-12, errpreset='moderate', maxstep=2e-9, method='gear2only'),
}



def tb_desc(a):
    """What is transistor-level and what is ideal, derived from the core netlist used."""
    core = Path(a.core).name
    if core.startswith('ct_full_core'):
        buf = 'ctq_inv' in Path(a.ota).read_text()
        d = ('CT full: SKY130 transistor OTA1-CT v2 (chopped), OTA2, OTA3, summer OTA, 7 StrongARM comparators '
             '+ NAND SR latches (%s) with resistive level shift (ideal 0.4-2.3 uA shift currents), encoder, DWA, '
             '7 retiming %s, 14 unit drivers, integrator reset TGs; ideal: vp/vn references (1.3/0.5 V), VCM, '
             'OTA bias currents, clocks, input source, chopper clock'
             % ('inverter-buffered' if buf else 'unbuffered, 8 mV hysteresis',
                'dff0 flip-flops' if 'dff0' in core else 'sense-amplifier flip-flops (StrongARM + SR latch)'))
    elif core.startswith('ct_hybrid2_core'):
        d = ('CT hybrid2: SKY130 transistor OTA1-CT v2 (chopped), OTA2, OTA3, summer OTA; '
             'ideal VA quantizer/NRZ DAC/ELD source')
    else:
        d = ('CT hybrid: SKY130 transistor OTA1 in int1, ideal int2/int3 OTAs, ideal active summer '
             '(with its input-resistor load), ideal VA quantizer/NRZ DAC')
    return d + '; core %s; Spectre APS profile %s; chop=%s; noise=%s' % (core, a.profile, a.chop, a.noise) + (
        ' (fmax %g Hz, fmin %g Hz, seed %d)' % (a.noisefmax, a.noisefmin, a.noiseseed) if a.noise else '')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', required=True)
    ap.add_argument('--N', type=int, default=32768)
    ap.add_argument('--warmup', type=int, default=4096)
    ap.add_argument('--bin', type=int, default=29)
    ap.add_argument('--amp', type=float, default=0.8 * 10 ** (-2 / 20))
    ap.add_argument('--phase', type=float, default=0.0)
    ap.add_argument('--chop', choices=['on', 'off'], default='on')
    ap.add_argument('--chop-div', type=int, default=2, help='chop period in Ts (2 -> fchop = fs/2)')
    ap.add_argument('--chop-delay', type=float, default=0.5, help='first flip, in Ts')
    ap.add_argument('--chop-edge', type=float, default=500e-12, help='chopper clock rise/fall time (s)')
    ap.add_argument('--profile', choices=sorted(PROFILES), default='ref')
    ap.add_argument('--threads', type=int, default=4)
    ap.add_argument('--stop', type=float, help='override stop time (smoke runs); no SNDR then')
    ap.add_argument('--save-all', action='store_true')
    ap.add_argument('--noise', action='store_true', help='transient noise: resistors + OTA1 devices')
    ap.add_argument('--noisefmax', type=float, default=2e9)
    ap.add_argument('--noisefmin', type=float, default=100.0)
    ap.add_argument('--noiseseed', type=int, default=1)
    ap.add_argument('--core', default=str(HERE / 'ct_hybrid_core.scs'))
    ap.add_argument('--ota', default=str(HERE / 'ota1_ct.scs'))
    a = ap.parse_args()

    run = Path('/tmp/sim_work/CT_DSM_100dB_20kHz/review_ct') / a.tag
    out = CT / 'review_ct/results' / a.tag
    for d in (run, out):
        d.mkdir(parents=True, exist_ok=False)
    for cell in ('quantizer_va', 'dac_driver_va'):
        shutil.copyfile(str(VA / cell / 'veriloga/veriloga.va'), str(run / (cell + '.va')))
    fin = a.bin * FS / a.N
    stop = a.stop if a.stop else (a.N + a.warmup) * TS
    pr = PROFILES[a.profile]
    if a.chop == 'on':
        per = a.chop_div * TS
        e = a.chop_edge   # edges centred on chop_delay (+ k * per / 2)
        chop = ('VCHP (chp 0) vsource type=pulse val0=0 val1=1.8 delay=%.12g rise=%.12g fall=%.12g width=%.12g period=%.12g\n'
                'VCHPB (chpb 0) vsource type=pulse val0=1.8 val1=0 delay=%.12g rise=%.12g fall=%.12g width=%.12g period=%.12g\n'
                % (a.chop_delay * TS - e / 2, e, e, per / 2 - e, per, a.chop_delay * TS - e / 2, e, e, per / 2 - e, per))
    else:
        chop = 'VCHP (chp 0) vsource dc=1.8 type=dc\nVCHPB (chpb 0) vsource dc=0 type=dc\n'
    deg = a.phase * 180 / np.pi
    src = ('VIP (ip 0) vsource type=sine sinedc=0.9 ampl=%.15g freq=%.15g sinephase=%.15g\n'
           'VIN (im 0) vsource type=sine sinedc=0.9 ampl=%.15g freq=%.15g sinephase=%.15g\n'
           % (a.amp / 2, fin, deg, a.amp / 2, fin, deg + 180))
    noise = ''
    if a.noise:
        noise = ' trannoise=yes noisefmax=%g noisefmin=%g noiseseed=%d noisescale=1' % (a.noisefmax, a.noisefmin, a.noiseseed)
    save = 'save ip im code x1p x1n x2p x2n x3p x3n\n'
    strobe = 'strobeperiod=%.12g strobedelay=%.12g strobeoutput=strobeonly' % (TS, TS / 2)
    if a.save_all:
        save = 'save ip im code x1p x1n x2p x2n x3p x3n fbp fbn chp chpb XOTA1.o1p XOTA1.o1n VDDA:p\n'
        strobe = ''
    text = '\n'.join([
        '// CT hybrid: transistor OTA1 (SKY130 tt), ideal int2/int3/summer/quantizer/DAC',
        'simulator lang=spectre', 'global 0',
        'ahdl_include "quantizer_va.va"', 'ahdl_include "dac_driver_va.va"',
        (HERE / 'sky130_tt_params_mim.scs').read_text(),
        Path(a.ota).read_text(), Path(a.core).read_text(), src + chop,
        'simulatorOptions options reltol=%g vabstol=%g iabstol=%g gmin=1e-15 temp=27 tnom=27' % (pr['reltol'], pr['vabstol'], pr['iabstol']),
        'tran tran stop=%.12g maxstep=%g errpreset=%s method=%s skipdc=no maxiters=50 %s%s'
        % (stop, pr['maxstep'], pr['errpreset'], pr['method'], strobe, noise),
        save + 'saveOptions options save=selected', ''])
    (run / 'input.scs').write_text(text)
    state = dict(status='running', run=str(run), result=str(out), args=vars(a), fin_Hz=fin, stop_s=stop,
                 testbench=tb_desc(a),
                 started=datetime.datetime.utcnow().isoformat() + 'Z')
    status = out / 'status.json'
    status.write_text(json.dumps(state, indent=1))
    t0 = time.time()
    with (run / 'console.log').open('w') as f:
        rc = subprocess.call([SPECTRE, '-64', 'input.scs', '+aps', '+mt=%d' % a.threads, '-format', 'psfascii', '-raw', 'psf',
                              '+log', 'spectre.log'], cwd=str(run), stdout=f, stderr=subprocess.STDOUT)
    state.update(returncode=rc, elapsed_s=time.time() - t0, status='simulation_complete' if rc == 0 else 'failed')
    log = (run / 'spectre.log').read_text(errors='replace')
    state['diagnostics'] = [l.strip() for l in log.splitlines() if 'ERROR (' in l or 'WARNING (' in l][:20]
    for fn in ('input.scs', 'spectre.log'):
        shutil.copyfile(str(run / fn), str(out / fn))
    status.write_text(json.dumps(state, indent=1))
    if rc or a.stop:
        return
    d = read_psf(next((run / 'psf').glob('tran*.tran')))
    tt = d['time']
    grid = (tt - 0.5 * TS) / TS
    ix = np.rint(grid).astype(int)
    keep = (np.abs(grid - ix) < 1e-6) & (ix >= 0) & (ix < a.N + a.warmup)
    codes = np.rint(d['code'][keep]).astype(int)
    assert len(codes) == a.N + a.warmup and np.all((codes >= 0) & (codes <= 7)), len(codes)
    y = (2 * codes[a.warmup:] - 7) * 0.8 / 7
    w = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(a.N) / a.N)
    z = np.fft.rfft(y * w)
    pw = np.abs(z) ** 2 / (a.N * np.sum(w * w))
    pw[1:-1] *= 2
    sig = np.array([a.bin - 1, a.bin, a.bin + 1])
    band = np.arange(1, int(20e3 * a.N / FS) + 1)
    nd = np.setdiff1d(band, sig)
    ps, pn = pw[sig].sum(), pw[nd].sum()
    harm = {}
    for h in (2, 3, 4):
        b = h * a.bin + np.array([-1, 0, 1])
        if b.max() <= band.max():
            harm['HD%d_dBc' % h] = float(10 * np.log10(pw[b].sum() / ps))
    x = {k: (d[k + 'p'][keep] - d[k + 'n'][keep]) for k in ('x1', 'x2', 'x3')}
    state.update(status='SNDR_computed', SNDR_dB=float(10 * np.log10(ps / pn)), signal_rms_V=float(np.sqrt(ps)),
                 ND_rms_uV=float(np.sqrt(pn) * 1e6), samples=int(len(codes)),
                 state_peak_V=[float(np.max(np.abs(x[k][a.warmup:]))) for k in ('x1', 'x2', 'x3')], **harm)
    np.savetxt(str(out / 'codes.csv'), np.c_[ix[keep], codes], delimiter=',', fmt='%d', header='index,code', comments='')
    np.savetxt(str(out / 'spectrum.csv'), np.c_[np.fft.rfftfreq(a.N, TS), pw], delimiter=',', header='frequency_Hz,power_V2', comments='')
    status.write_text(json.dumps(state, indent=1))
    print(json.dumps(state, indent=1))


if __name__ == '__main__':
    main()
