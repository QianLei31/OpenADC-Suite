# Running analog validation results

This file records the existing simulation jobs. It does not mark complete ADC signoff.

| Case | State | Outputs | Rectangular SINAD | BH SINAD | Strict-weight RTL replay |
|---|---|---:|---:|---:|---:|
| adc_cal64_strict_spectrex_tight | complete | 16 | n.a. | n.a. | pending / n.a. |
| adc_tone1024_nyq | complete | 1032 | 95.851 dB | 96.256 dB | pending / n.a. |
| adc_ckpt_tone64_spectrex_tight | complete | 72 | 96.792 dB | 98.272 dB | 97.623 dB |
| adc_ckpt_noise64_adaptive | complete | 72 | 95.953 dB | 96.066 dB | 95.339 dB |
| adc_ckpt_noise1024_adaptive | running | 871 | pending | pending | pending / n.a. |
| adc_ckpt_noise1024_spectrex_tight | stopped_reference | 68 | not used | not used | pending / n.a. |

A 64-sample record is diagnostic. Rectangular coherent DFT includes bins 1..Nyquist; Blackman-Harris excludes DC bins 0..3 and integrates the fundamental mainlobe.
Calibration checkpoints come only from a completed transistor-level run and retain the physical trim DAC. Consult ANALOG_VALIDATION.md and the per-case JSON for conditions.
