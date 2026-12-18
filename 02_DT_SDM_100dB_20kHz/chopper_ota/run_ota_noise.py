#!/usr/bin/env python3
"""Standalone OTA metrics: dc + ac + noise in one Spectre run.

Metrics: A0/UGB/PM/CM/power (same formulas as run_spectre.py --case ota),
input capacitance from vipsrc AC current, input-referred noise spectrum
(iprobe=vipsrc, divided by 2 for the differential drive) with spot values
and integrated 10 Hz..20 kHz / 1 kHz..20 kHz RMS.

Usage: python3 run_ota_noise.py --model <models.scs> [--tag NAME]
"""
from pathlib import Path
import argparse, datetime, hashlib, json, os, subprocess, time
import numpy as np

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from psf_ascii import read_psf

HERE = Path(__file__).resolve().parent
BIN = os.environ.get('SPECTRE_BIN', '/eda/cadence/SPECTRE211/tools/bin/spectre')
RUNROOT = Path(os.environ.get('SDM_RUN_ROOT', '/tmp/sim_work/SKY130_SDM_100dB_20kHz'))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--model', type=Path, required=True)
    p.add_argument('--tag', default='')
    a = p.parse_args()

    tag = datetime.datetime.utcnow().strftime('%Y%m%dT%H%M%S%fZ') + '_otanoise' + ('_' + a.tag if a.tag else '')
    run = RUNROOT / tag
    run.mkdir(parents=True, exist_ok=False)
    import shutil
    shutil.copyfile(str(a.model), str(run / 'models.scs'))

    deck = 'simulator lang=spectre\ninclude "models.scs"\n'
    deck += 'simulatorOptions options reltol=1e-6 vabstol=1e-10 iabstol=1e-14 temp=27 tnom=27 gmin=1e-12 cmin=0\n'
    deck += 'vddsrc (vdd 0) vsource dc=1.8\nvcmsrc (vcm 0) vsource dc=0.9\n'
    deck += 'vipsrc (ip 0) vsource dc=0.9 mag=0.5\nvinsrc (im 0) vsource dc=0.9 mag=0.5 phase=180\n'
    deck += 'irefsrc (vdd iref) isource dc=35u\n'
    deck += 'xota (0 iref vdd im ip vcm on op) ota1\n'
    deck += 'clp (op 0) capacitor c=17p\ncln (on 0) capacitor c=17p\n'
    deck += 'dcOp dc\n'
    deck += 'ac ac start=0.1 stop=1G dec=40\n'
    deck += 'noi ( op on ) noise start=0.1 stop=1G dec=40 iprobe=vipsrc\n'
    deck += 'save op on iref vddsrc:p vipsrc:1\n'
    deck += 'saveOptions options save=selected\n'
    (run / 'input.scs').write_text(deck)

    command = [BIN, '-64', 'input.scs', '+aps', '+mt=2', '-format', 'psfascii', '-raw', 'psf', '+log', 'spectre.log']
    env = os.environ.copy()
    env.setdefault('LM_LICENSE_FILE', '27000@QINQIONG')
    env['CDS_AUTO_64BIT'] = 'ALL'
    start = time.monotonic()
    with (run / 'console.log').open('w') as out:
        rc = subprocess.call(command, cwd=str(run), stdout=out, stderr=subprocess.STDOUT, env=env)
    if rc:
        print('FAILED rc=%d run=%s' % (rc, run))
        raise SystemExit(rc)

    dc = read_psf(run / 'psf/dcOp.dc')
    ac = read_psf(run / 'psf/ac.ac')
    noi = read_psf(run / 'psf/noi.noise')

    f = ac.get('freq', ac.get('frequency'))
    g = ac['op'] - ac['on']
    db = 20 * np.log10(abs(g))
    phase = np.unwrap(np.angle(g)) * 180 / np.pi
    ix = np.where((db[:-1] > 0) & (db[1:] <= 0))[0][0]
    q = db[ix] / (db[ix] - db[ix + 1])

    iin = None
    for k in ac.keys():
        if 'vipsrc' in k.lower():
            iin = ac[k]
    cp_pF = None
    if iin is not None:
        ik = np.argmin(abs(f - 1e3))
        cp_pF = float(abs(iin[ik]) / (2 * np.pi * f[ik] * 0.5) * 1e12)

    fn = noi.get('freq', noi.get('frequency'))
    inoise_src = noi.get('inoise', noi.get('in'))
    onoise = noi.get('out')
    if inoise_src is None:
        raise SystemExit('no inoise in %s; keys=%s' % (run / 'psf/noi.noise', list(noi.keys())))
    inoise = np.abs(inoise_src) / 2.0  # differential drive = 2 x vipsrc

    def band_rms(lo, hi):
        m = (fn >= lo) & (fn <= hi)
        return float(np.sqrt(np.trapz(inoise[m] ** 2, fn[m])))

    spots = {}
    for fs_ in [0.1, 1, 10, 100, 1e3, 1e4, 2e4, 1e5]:
        spots['%.4gHz_nVrtHz' % fs_] = float(inoise[np.argmin(abs(fn - fs_))] * 1e9)

    metrics = {
        'A0_dB': float(db[np.argmin(abs(f - 0.1))]),
        'UGB_MHz': float(10 ** ((1 - q) * np.log10(f[ix]) + q * np.log10(f[ix + 1])) / 1e6),
        'PM_deg': float(180 + (1 - q) * phase[ix] + q * phase[ix + 1]),
        'CM_V': float((dc['op'][0] + dc['on'][0]) / 2),
        'power_mW': float(-1.8 * dc['vddsrc:p'][0] * 1e3),
        'Cp_in_pF_at_1kHz': cp_pF,
        'inoise_spots_nVrtHz_diff': spots,
        'inoise_rms_10Hz_20kHz_uV': band_rms(10, 2e4) * 1e6,
        'inoise_rms_1kHz_20kHz_uV': band_rms(1e3, 2e4) * 1e6,
        'onoise_20kHz_nVrtHz': float(abs(onoise[np.argmin(abs(fn - 2e4))]) * 1e9) if onoise is not None else None,
        'elapsed_s': time.monotonic() - start,
        'run': str(run),
        'model_sha256': hashlib.sha256((run / 'models.scs').read_bytes()).hexdigest(),
    }
    (run / 'metrics.json').write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))


if __name__ == '__main__':
    main()
