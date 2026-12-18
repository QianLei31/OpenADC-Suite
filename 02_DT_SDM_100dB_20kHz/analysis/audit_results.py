"""Recompute existing DT/CT code records; does not launch or alter simulations."""
import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
FS, BW, N, BIN = 5.12e6, 20e3, 8192, 7


def read_json(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8-sig"))


def measure(record):
    a = np.asarray(record["data"], dtype=float)
    code = a[:, record["columns"].index("code")]
    assert np.all(code == np.rint(code)) and np.all((code >= 0) & (code <= 7))
    if record["kind"] == "CT":
        assert len(code) == N + 1024 and np.all(np.diff(a[:, 0]) == 1)
        code = code[1024:]
    else:
        assert len(code) == N and np.allclose(np.diff(a[:, 0]), 1 / FS, rtol=1e-7, atol=1e-15)
    y = (2 * code - 7) * 0.8 / 7
    w = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N) / N)
    p = np.abs(np.fft.rfft(y * w)) ** 2 / (N * np.sum(w**2))
    p[1:-1] *= 2
    signal_bins = np.arange(BIN - 1, BIN + 2)
    nd_bins = np.setdiff1d(np.arange(1, int(BW * N / FS) + 1), signal_bins)
    ps, pn = p[signal_bins].sum(), p[nd_bins].sum()
    result = dict(name=record["name"], kind=record["kind"], source=record["path"],
                  SNDR_dB=float(10 * np.log10(ps / pn)), signal_rms_V=float(np.sqrt(ps)),
                  ND_rms_uV=float(np.sqrt(pn) * 1e6), code_checks_passed=True)
    ph = 0.0
    for h in [2, 3, 4]:
        q = p[h * BIN - 1:h * BIN + 2].sum()
        ph += q
        result[f"HD{h}_dBc"] = float(10 * np.log10(q / ps))
        result[f"H{h}_rms_uV"] = float(np.sqrt(q) * 1e6)
        result[f"H{h}_fraction_of_ND_power"] = float(q / pn)
    result["nonharmonic_residual_uV"] = float(np.sqrt(max(0, pn - ph)) * 1e6)
    return result


def main():
    records = read_json("code_evidence.json")["datasets"]
    original = {r["name"]: r["json"].get("SNDR.json", r["json"].get("status.json", {}))
                for r in read_json("remote_evidence.json")["runs"]}
    rows = [measure(r) for r in records]
    for r in rows:
        old = original.get(r["name"], {}).get("SNDR_dB")
        if old is not None:
            r["published_SNDR_difference_dB"] = r["SNDR_dB"] - old
            assert abs(r["published_SNDR_difference_dB"]) < 1e-8, r["name"]
    by_name = {r["name"]: r for r in rows}
    ct = [r for r in rows if r["name"].startswith("fullsym_N8192_noise")]
    pool_ps = np.mean([r["signal_rms_V"]**2 for r in ct])
    pool_pn = np.mean([r["ND_rms_uV"]**2 for r in ct]) * 1e-12
    dt = by_name["sndr_full_P12nol_v3c_m2dBFS"]
    noise = by_name["sndr_ktc_P12_m2dBFS_v1"]["ND_rms_uV"]
    limit = dt["signal_rms_V"] * 1e-5 * 1e6
    budget = dict(
        note="Noise combination is a provisional budget using hybrid OTA1 + noisy-switch ND, not a full-transistor noise result.",
        total_ND_budget_uV=limit,
        provisional_noise_uV=noise,
        provisional_DT_combined_SNDR_dB=float(20*np.log10(dt["signal_rms_V"]/(np.hypot(dt["ND_rms_uV"], noise)*1e-6))),
        allowed_deterministic_residual_uV=float(np.sqrt(limit**2-noise**2)),
        required_deterministic_SNDR_dB=float(20*np.log10(dt["signal_rms_V"]/(np.sqrt(limit**2-noise**2)*1e-6))),
    )
    result = dict(common=dict(fs_Hz=FS, BW_Hz=BW, NFFT=N, fin_Hz=BIN*FS/N,
                              window="periodic Hann", signal_bins=[6,7,8], mean_subtraction=False,
                              harmonics_excluded_from_SNDR=False),
                  runs=rows, CT_noise_power_average=dict(ND_rms_uV=float(np.sqrt(pool_pn)*1e6),
                  SNDR_dB=float(10*np.log10(pool_ps/pool_pn))), DT_provisional_budget=budget)
    (ROOT / "recomputed_results.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    with (ROOT / "recomputed_results.csv").open("w", newline="", encoding="utf-8-sig") as f:
        keys = ["kind", "name", "SNDR_dB", "HD3_dBc", "ND_rms_uV", "H3_fraction_of_ND_power", "source"]
        writer = csv.DictWriter(f, keys, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    for r in rows:
        print(f'{r["name"]}: SNDR {r["SNDR_dB"]:.5f} dB, HD3 {r["HD3_dBc"]:.3f} dBc, ND {r["ND_rms_uV"]:.4f} uVrms')
    print(json.dumps({"CT_noise_power_average":result["CT_noise_power_average"], "DT_provisional_budget":budget}, indent=2))


if __name__ == "__main__":
    main()
