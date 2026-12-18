#!/usr/bin/env python3
"""PSS/PNoise verification of the chopped OTA: does chopping at f_chop=fs/2
remove the input pair 1/f noise from the signal band?

Deck: same bias/load as run_ota_noise.py but drives ota1_chop directly with
complementary chop clocks (period 2*Ts = 390.625 ns) and runs PSS + PNoise
with iprobe=vipsrc. Input-referred numbers are divided by 2 (differential).

Usage: python3 run_ota_pnoise.py --model <models.scs> [--tag NAME]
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

FS = 5.12e6
TCHOP = 2.0 / FS  # 390.625 ns, f_chop = fs/2


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--model', type=Path, required=True)
    p.add_argument('--tag', default='')
    p.add_argument('--timeout', type=int, default=1800)
    a = p.parse_args()

    tag = datetime.datetime.utcnow().strftime('%Y%m%dT%H%M%S%fZ') + '_otapnoise' + ('_' + a.tag if a.tag else '')
    run = RUNROOT / tag
    run.mkdir(parents=True, exist_ok=False)
    import shutil
    shutil.copyfile(str(a.model), str(run / 'models.scs'))

    w = TCHOP / 2 - 0.5e-9
    deck = 'simulator lang=spectre\ninclude "models.scs"\n'
    deck += 'simulatorOptions options reltol=1e-6 vabstol=1e-10 iabstol=1e-14 temp=27 tnom=27 gmin=1e-12 cmin=0\n'
    deck += 'vddsrc (vdd 0) vsource dc=1.8\nvcmsrc (vcm 0) vsource dc=0.9\n'
    deck += 'vipsrc (ip 0) vsource dc=0.9 mag=0.5\nvinsrc (im 0) vsource dc=0.9 mag=0.5 phase=180\n'
    deck += 'irefsrc (vdd iref) isource dc=35u\n'
    deck += 'vchp (chp 0) vsource type=pulse val0=0 val1=1.8 delay=0 rise=500p fall=500p width=%.15g period=%.15g\n' % (w, TCHOP)
    deck += 'vchpb (chpb 0) vsource type=pulse val0=1.8 val1=0 delay=0 rise=500p fall=500p width=%.15g period=%.15g\n' % (w, TCHOP)
    deck += 'xota (0 iref vdd im ip vcm on op chp chpb) ota1_chop\n'
    deck += 'clp (op 0) capacitor c=17p\ncln (on 0) capacitor c=17p\n'
    deck += 'pss pss fund=%.15g harms=16 errpreset=moderate tstab=1u maxstep=2n\n' % (1.0 / TCHOP)
    deck += 'pnoise ( op on ) pnoise start=0.1 stop=1e6 dec=40 iprobe=vipsrc refsideband=0 maxsideband=32\n'
    deck += 'save op on iref\n'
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

    noi = read_psf(run / 'psf/pnoise.pnoise')
    fn = noi.get('freq', noi.get('frequency'))
    inoise_src = noi.get('inoise', noi.get('in'))
    inoise = np.abs(inoise_src) / 2.0

    def band_rms(lo, hi):
        m = (fn >= lo) & (fn <= hi)
        return float(np.sqrt(np.trapz(inoise[m] ** 2, fn[m])))

    spots = {}
    for fs_ in [0.1, 1, 10, 100, 1e3, 1e4, 2e4, 1e5, 5e5]:
        spots['%.4gHz_nVrtHz' % fs_] = float(inoise[np.argmin(abs(fn - fs_))] * 1e9)

    metrics = {
        'f_chop_MHz': 1.0 / TCHOP / 1e6,
        'inoise_spots_nVrtHz_diff_chopped': spots,
        'inoise_rms_10Hz_20kHz_uV': band_rms(10, 2e4) * 1e6,
        'inoise_rms_1kHz_20kHz_uV': band_rms(1e3, 2e4) * 1e6,
        'elapsed_s': time.monotonic() - start,
        'run': str(run),
        'model_sha256': hashlib.sha256((run / 'models.scs').read_bytes()).hexdigest(),
    }
    (run / 'metrics.json').write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))


if __name__ == '__main__':
    main()
