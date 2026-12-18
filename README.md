<div align="center">

<img src="docs/assets/hero_banner.jpg" alt="OpenADC-Suite Hero Banner" width="100%" />

# OpenADC-Suite

**End-to-End Behavioral Modeling, Digital Calibration RTL & Transistor-Level Circuit Design Suite for High-Resolution ADCs**

*Three Complete High-Precision Data Converter Architectures — **100 dB 20 kHz CT-ΔΣM (SKY130)**, **100 dB 20 kHz DT-ΔΣM (SKY130)**, and **16-bit 2 MS/s Self-Calibrated SAR ADC** — from MATLAB/Simulink Physical Engines to Runnable Spectre Full-Transistor Netlists & Verilog/SV RTL*

[![CT-DSM](https://img.shields.io/badge/CT--%CE%94%CE%A3M-103.11%20dB%20SNDR%20(Noisy)-38BDF8?style=for-the-badge)](#1-100-db-20-khz-ct-δσm-sky130-full-transistor)
[![DT-SDM](https://img.shields.io/badge/DT--%CE%94%CE%A3M-20%20kHz%20SKY130%20Full--Transistor-10B981?style=for-the-badge)](#2-100-db-20-khz-dt-δσm-sky130-switched-capacitor)
[![SAR16](https://img.shields.io/badge/SAR16-2%20MS%2Fs%20%C2%B7%2093.92%20dB%20%C2%B7%200%20Backsteps-F59E0B?style=for-the-badge)](#3-16-bit-2-mss-sar-adc-modeling--rtl--circuit)
[![License: MIT](https://img.shields.io/badge/License-MIT-6366F1?style=for-the-badge)](LICENSE)

[**English**](README.md) · [**简体中文**](README_CN.md) · [**DT/CT Independent Audit Report**](docs/DT_CT_REVIEW.md)

</div>

---

## Why OpenADC-Suite?

Most open-source ADC repositories stop at textbook ideal MATLAB scripts—leaving the hardest real-world silicon barriers (chopping OTA flicker noise, NRZ DAC inter-symbol interference, non-overlapping clock edge ordering, comparator hysteresis, capacitive bridge parasitics, and non-monotonic calibration backsteps) completely unexplored.

**OpenADC-Suite** bridges the full stack from **system-level physical modeling** to **transistor-level Spectre netlists** and **synthesizable calibration RTL** across three flagship high-resolution ADC architectures, complete with **independent FFT recomputation scripts, negative-control ablation studies, and transparent verification boundaries**.

---

## Suite Benchmark Matrix

| Architecture | Directory | Spec Target | Key Verified Metrics | Deliverables Included | Process / Tools |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **3rd-Order CT-ΔΣM**<br/>*(Active-RC CIFF, 3-bit NRZ + DWA, ELD 0.1 Ts)* | [`01_CT_DSM_100dB_20kHz/`](01_CT_DSM_100dB_20kHz/) | **BW = 20 kHz**<br/>`fs = 5.12 MHz`<br/>`OSR = 128`<br/>`SNDR ≥ 100 dB` | **112.47 dB** SNDR *(full-transistor noiseless, HD3 −116 dBc)*<br/>**103.11 dB** SNDR *(full-transistor noisy, 4-seed power avg, 3.17 µVrms, **1.27 mW**)* | MATLAB + Simulink (`ct_sdm3_full.slx`), ngspice block design, **directly runnable Spectre full-transistor netlists**, FFT results & design docs | **Open-Source SKY130** (1.8 V)<br/>MATLAB / Simulink / ngspice / Spectre APS |
| **3rd-Order DT-ΔΣM**<br/>*(Switched-Cap CIFF, 3-bit + DWA, Chopper OTA1)* | [`02_DT_SDM_100dB_20kHz/`](02_DT_SDM_100dB_20kHz/) | **BW = 20 kHz**<br/>`fs = 5.12 MHz`<br/>`OSR = 128`<br/>`SNDR ≥ 100 dB` | **122.88 dB** *(OTA1 hybrid noiseless)* · **103.17 dB** *(hybrid noisy)*<br/>**98.89 dB** *(full-transistor noiseless @ −2 dBFS)* · **101.27 dB** *(@ −6 dBFS)* | 8 step-by-step design notes (`01`–`08`), MATLAB/Simulink models, chopper OTA & full-transistor Spectre netlists (`v3b/v3c`), switch/OTA ablation & independent FFT audit | **Open-Source SKY130** (1.8 V)<br/>MATLAB / Simulink / ngspice / Spectre APS |
| **16-bit 2 MS/s SAR ADC**<br/>*(20-step Redundant Split-CDAC + Digital Calibration)* | [`03_SAR16_2MSPS/`](03_SAR16_2MSPS/) | **`fs = 2 MS/s`**<br/>`16-bit` Nyquist<br/>`SNDR > 90 dB`<br/>`0` Backsteps | **93.92 dB SNDR / 15.31 ENOB / 113.7 dBc SFDR** *(100 kHz)*<br/>**93.29 dB SNDR / 15.20 ENOB / 102.7 dBc SFDR** *(900 kHz)*<br/>**0 backsteps** across **529,532-pt** full scan (`1/64 LSB` refined) | 1 ns physical MATLAB + Simulink V2 (`sar16_time_domain.slx`), ABBA + Shen 2018 JSSC III-C calibration RTL, 50 MHz sync & async SAR RTL, 1,459-MOS async AMS & block netlists | MATLAB R2022b / Simulink<br/>Verilog / SystemVerilog / Verilog-A / Spectre AMS |

---

## Verified Silicon & Behavioral Results Showcase

### 1. 100 dB 20 kHz CT-ΔΣM (SKY130 Full-Transistor)
Full-transistor 3rd-order active-RC CIFF ΔΣ modulator (4 OTAs with chopped OTA1, 7 buffered StrongARM comparators, thermometer encoder, DWA, symmetric sense-amp retiming FF, 14 NRZ DAC drivers) achieving **112.47 dB noiseless** and **103.11 dB with transient device noise** (100 Hz–30 MHz, 4-seed power average, **1.27 mW** at 1.8 V TT 27 °C).

<p align="center">
  <img src="docs/assets/ct_dsm_spectrum.png" alt="CT-DSM Full-Transistor FFT Spectrum 103.11 dB Noisy / 112.47 dB Noiseless" width="100%" />
</p>

<table>
  <tr>
    <td width="54%">
      <img src="docs/assets/ct_dsm_simulink.png" alt="CT-DSM 3rd-Order Active-RC CIFF Simulink Model" width="100%" />
      <p align="center"><b>CT-ΔΣM Behavioral Simulink Model</b> (<code>ct_sdm3_full.slx</code>) — bit-exact with MATLAB, modeling finite GBW, <code>tanh</code> nonlinearity, resistor/OTA noise, ELD, and DWA.</p>
    </td>
    <td width="46%">
      <img src="docs/assets/dt_sdm_arch.png" alt="DT-SDM 3rd-Order Switched-Capacitor CIFF Architecture" width="100%" />
      <p align="center"><b>DT-ΔΣM Switched-Capacitor Architecture</b> (SKY130) — <code>Cs = 20 pF</code>, chopped telescopic OTA1, passive SC summation, 7 dynamic comparators, and modulo-7 DWA.</p>
    </td>
  </tr>
</table>

### 2. 100 dB 20 kHz DT-ΔΣM (SKY130 Switched-Capacitor)
Complete top-down design archive (`01_system_spec.md` → `08_chopper_ota_design.md`) plus an in-depth engineering root-cause review ([`docs/DT_CT_REVIEW.md`](docs/DT_CT_REVIEW.md)) documenting:
- Why top-plate vs. bottom-plate non-overlapping clock phase (`p1l`) delay error cost **6.26 dB** of HD3 (`92.63 dB → 98.89 dB`), and
- Controlled mixed-signal ablation isolating dynamic nonlinear interaction between real switched-capacitor sampling networks and real OTAs (preventing misleading conclusions from isolated switch-only tests).

### 3. 16-bit 2 MS/s SAR ADC (Modeling + RTL + Circuit)
A physically grounded **1 ns fixed-step** MATLAB/Simulink V2 model (split-CDAC mismatch, bridge parasitics, voltage-dependent switch $R_{\text{on}}(V)$, $kT/C$, reference droop/recovery, comparator regeneration & metastability) paired with **ABBA foreground calibration**, **Shen 2018 JSSC III-C recursive self-calibration RTL**, **quantization-guarded monotonic interval reconstruction**, and **1,459-MOS asynchronous SAR AMS netlists**.

<table>
  <tr>
    <td width="50%">
      <img src="docs/assets/sar16_dynamic_fft.png" alt="16-bit 2 MSPS SAR ADC Full-Nyquist Dynamic FFT" width="100%" />
      <p align="center"><b>Full-Nyquist Dynamic FFT (2 MS/s, N = 8192)</b> — <b>93.92 dB SNDR</b> (15.31 ENOB, 113.7 dBc SFDR) at 99.85 kHz and <b>93.29 dB SNDR</b> (15.20 ENOB, 102.7 dBc SFDR) at 900.15 kHz; bit-exact MATLAB ↔ Simulink.</p>
    </td>
    <td width="50%">
      <img src="docs/assets/sar16_static_monotonic.png" alt="16-bit SAR 529,532-Point Monotonicity & Fault Injection Proof" width="100%" />
      <p align="center"><b>Static Monotonicity &amp; Bounded Redundancy</b> — Eliminates all 76 legacy weighted backsteps (<b>0 backsteps</b> across 529,532 points + 1/64 LSB refinement) while keeping worst-case fault error ≤ 1 LSB across all 12 redundant stages.</p>
    </td>
  </tr>
</table>

<p align="center">
  <img src="docs/assets/sar16_simulink_model.png" alt="16-bit 2 MSPS SAR ADC 1ns Physical Time-Domain Simulink Model" width="96%" />
</p>

---

## End-to-End Mixed-Signal Design Methodology

```mermaid
flowchart LR
    A["1. System & Noise Budget<br/>Hinf / OSR / kT/C / CDAC"] --> B["2. Physical Behavioral Model<br/>MATLAB + Simulink<br/>(Bit-Exact 1 ns / Active-RC)"]
    B --> C["3. Block-Level Sizing<br/>ngspice + SKY130<br/>Chopper OTA · Comparator · DWA"]
    C --> D["4. Full-Transistor & RTL<br/>Spectre APS · Verilog/SV<br/>ABBA & Shen-2018 Cal RTL"]
    D --> E["5. Independent Verification<br/>Multi-Seed TranNoise FFT<br/>529k-pt Static · Ablation Audit"]
```

---

## Quick Start & Reproduction

### 1. Run CT-ΔΣM Full-Transistor Netlist (Spectre)
Directly runnable netlists are provided in [`01_CT_DSM_100dB_20kHz/04_final_netlist/`](01_CT_DSM_100dB_20kHz/04_final_netlist/):

```bash
cd 01_CT_DSM_100dB_20kHz/04_final_netlist
spectre +aps +mt=8 input_noiseless.scs    # Expected: 112.47 dB SNDR (TT 27°C)
spectre +aps +mt=8 input_noise_seed2.scs  # Expected: ~105.6 dB (4-seed avg: 103.11 dB)
```

> Note: SKY130 binned TT model cards are self-contained inside the Spectre netlists; for block-level ngspice sizing scripts in `02_block_design/`, point `ota_ng.py` to your local open-source [SkyWater SKY130 PDK](https://github.com/google/skywater-pdk).

### 2. Recompute Independent DT / CT FFT Audit (Python)

```bash
python 02_DT_SDM_100dB_20kHz/analysis/audit_results.py
```

### 3. Run 16-bit 2 MS/s SAR Behavioral & Calibration Verification (MATLAB R2022b+)

```matlab
cd 03_SAR16_2MSPS/modeling
startup_sar16;
P = sar16_config('target');
P.N = 8192; P.toneBin = 3687;   % 900.146 kHz near-Nyquist tone
R = run_sar16(P, 'v2/my_run', 'rapid-accelerator');
open_system('sar16_time_domain');

% Full verification suite (12 unit tests + dynamic FFT + 529k static scan + plots)
verify_sar16_v2;
plot_sar16_v2;
```

---

## Repository Structure

```text
OpenADC-Suite/
├── 01_CT_DSM_100dB_20kHz/          # 3rd-order CT-ΔΣM (SKY130): 103.11 dB noisy / 112.47 dB noiseless
│   ├── 01_system_model/            # MATLAB & Simulink (ct_dsm3.slx, ct_sdm3_full.slx)
│   ├── 02_block_design/            # ngspice SKY130 OTA1-CT, OTA2/3, comparator & PVT sizing scripts
│   ├── 03_spectre/                 # Spectre core/cell netlists, generators, ISI & DWA testbenches
│   ├── 04_final_netlist/           # Self-contained runnable full-transistor netlists + Verilog-A
│   ├── 05_results/                 # Verified status.json, spectrum.csv, codes.csv & FFT plots
│   └── docs/                       # OTA1_CT_DESIGN.md, CT_LOOP_CIRCUITS.md & reviews
├── 02_DT_SDM_100dB_20kHz/          # 3rd-order DT-ΔΣM (SKY130): Switched-Cap + Chopper OTA
│   ├── docs/                       # 01_system_spec.md .. 08_chopper_ota_design.md + diagrams
│   ├── matlab/ & simulink/         # Behavioral modeling & non-ideality budget scripts
│   ├── chopper_ota/ & full_sdm/    # Full-transistor SKY130 netlists, DWA & ablation probes
│   └── analysis/                   # Independent FFT recomputation (audit_results.py)
├── 03_SAR16_2MSPS/                 # 16-bit 2 MS/s Self-Calibrated SAR ADC
│   ├── modeling/                   # MATLAB + Simulink V2 (1 ns physical engine, ABBA cal, tests, plots)
│   ├── rtl/                        # ABBA baseline, Shen-2018 JSSC cal, 50 MHz sync & async SAR RTL
│   ├── circuit/                    # Block netlists, AMS wrappers & 1,459-MOS async SAR AMS netlists
│   └── docs/                       # Architecture v2, Budget v2, Monte Carlo v2 & Closure reports
└── docs/
    ├── assets/                     # Hero banner & curated publication-grade figures
    └── DT_CT_REVIEW.md             # Independent technical audit comparing DT vs. CT closure
```

---

## Transparency & Verification Boundaries

We explicitly document what is verified versus what remains open for silicon tape-out:
- **CT-ΔΣM**: Verified at full-transistor TT 27 °C (`103.11 dB` 4-seed noisy average, `1.27 mW`). Ideal external voltage references, bias currents, level-shifter current sources, and clock generators are used; full-loop PVT/Monte Carlo and physical layout remain future work.
- **DT-ΔΣM**: Hybrid OTA1 loop exceeds 103 dB with noise; full-transistor core reaches `98.89 dB` (−2 dBFS) / `101.27 dB` (−6 dBFS) noiseless, with residual HD3 root-cause documented transparently in [`docs/DT_CT_REVIEW.md`](docs/DT_CT_REVIEW.md).
- **16-bit 2 MS/s SAR**: Behavioral V2 model achieves `93.92 dB` / `93.29 dB` SNDR with `0` static backsteps and 12/12 unit tests passing; RTL and 1,459-MOS async AMS control closure are included for study (no proprietary foundry PDK model files are redistributed—provide your own process models when simulating transistor-level SAR decks).

---

## License

Released under the [**MIT License**](LICENSE). Open-source SKY130 PDK references follow the Apache-2.0 SkyWater SKY130 PDK license.
