"""First-integrator hand estimates; no circuit or modulator simulation.

All capacitor values refer to one differential half circuit. The elementary
sampling-noise estimate excludes additional SC phases, DAC/OTA noise and
correlations. Settling assumes one dominant pole and a frozen feedback factor.
"""
import json
import math
from pathlib import Path

k = 1.380649e-23
bw = 20e3
osr = 128
fs = 2 * bw * osr
signal_peak = 0.4
signal_rms = signal_peak / math.sqrt(2)
noise_budget = 1.2e-6
t_linear = 65e-9
cs = 96e-12
ci = 192e-12
cp = 10e-12
cl = 10e-12
beta = ci / (ci + cs + cp)
ceff = cl + ci * (cs + cp) / (ci + cs + cp)

result = {
    "status": "analytical estimates only; assumptions not signed off",
    "fs_MHz": fs / 1e6,
    "period_ns": 1e9 / fs,
    "half_period_ns": 0.5e9 / fs,
    "signal_rms_V": signal_rms,
    "total_noise_distortion_limit_uV": signal_rms / 1e5 * 1e6,
    "sampling_Cmin_pF_per_side_125C": 2 * k * 398.15 / (osr * noise_budget**2) * 1e12,
    "sampling_noise_uV": [
        {"Cs_pF_per_side": c, "temperature_C": temp,
         "noise_uV": math.sqrt(2 * k * (temp + 273.15) / (c * 1e-12 * osr)) * 1e6}
        for c in [64, 96, 128] for temp in [27, 125]
    ],
    "ota1_effective_white_density_nV_sqrtHz_for_0p8uV": 0.8e-6 / math.sqrt(bw) * 1e9,
    "example": {
        "Cs_pF_per_side": cs * 1e12,
        "Ci_pF_per_side": ci * 1e12,
        "Cp_pF_per_side": cp * 1e12,
        "CL_pF_per_side": cl * 1e12,
        "a1": cs / ci,
        "beta": beta,
        "effective_load_pF_per_side": ceff * 1e12,
        "single_stage_effective_gm_mS_at_100MHz": 2 * math.pi * 100e6 * ceff * 1e3,
        "peak_current_mA_at_25V_per_us": ceff * 25e6 * 1e3,
        "approx_switched_input_resistance_ohm_per_side": 1 / (cs * fs),
        "Rpath_max_ohm_for_85ns_1ppm_sampling": 85e-9 / (cs * math.log(1e6)),
    },
    "settling_min_fu_MHz": [
        {"beta": b, "dynamic_relative_error": eps,
         "linear_settling_ns": t_linear * 1e9,
         "fu_MHz": math.log(1 / eps) / (2 * math.pi * b * t_linear) / 1e6}
        for b in [0.4, beta, 0.65] for eps in [1e-5, 1e-6]
    ],
    "finite_loop_gain_error_proxy_ppm": [
        {"A0_dB": db, "beta": 0.6, "error_ppm": 1e6 / (10**(db / 20) * 0.6)}
        for db in [80, 90, 100]
    ],
    "required_single_ended_SR_V_per_us": (0.8 / 2) / 20e-9 / 1e6,
    "first_stage_distortion_budget_dBc": 20 * math.log10(0.5e-6 / signal_rms),
}

if __name__ == "__main__":
    output = Path(__file__).with_name("integrator1_budget.json")
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))
