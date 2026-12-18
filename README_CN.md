<div align="center">

<img src="docs/assets/hero_banner.jpg" alt="OpenADC-Suite 视觉头图" width="100%" />

# OpenADC-Suite

**高精度模数转换器全栈开源设计套件：行为级物理建模 · 数字自校准 RTL · 全晶体管级电路网表**

*涵盖三大旗舰高分辨率 ADC 架构——**100 dB 20 kHz 连续时间 ΔΣM（SKY130）**、**100 dB 20 kHz 离散时间 ΔΣM（SKY130）** 与 **16-bit 2 MS/s 自校准 SAR ADC**，打通 MATLAB/Simulink 物理建模、Verilog/SV 校准 RTL 到可直接仿真的 Spectre 全晶体管网表*

[![CT-DSM](https://img.shields.io/badge/CT--%CE%94%CE%A3M-103.11%20dB%20SNDR%20(%E5%90%AB%E5%99%AA)-38BDF8?style=for-the-badge)](#1-100-db-20-khz-连续时间-δσm全晶体管-sky130)
[![DT-SDM](https://img.shields.io/badge/DT--%CE%94%CE%A3M-20%20kHz%20SKY130%20%E5%85%A8%E6%99%B6%E4%BD%93%E7%AE%A1-10B981?style=for-the-badge)](#2-100-db-20-khz-离散时间-δσm开关电容-sky130)
[![SAR16](https://img.shields.io/badge/SAR16-2%20MS%2Fs%20%C2%B7%2093.92%20dB%20%C2%B7%200%20%E5%8F%8D%E8%B7%B3-F59E0B?style=for-the-badge)](#3-16-bit-2-mss-自校准-sar-adc建模--rtl--电路)
[![License: MIT](https://img.shields.io/badge/License-MIT-6366F1?style=for-the-badge)](LICENSE)

[**English**](README.md) · [**简体中文**](README_CN.md) · [**DT/CT 独立复算审查报告**](docs/DT_CT_REVIEW.md)

</div>

---

## 为什么打造 OpenADC-Suite？

大多数开源 ADC 代码库仅停留在理想 MATLAB 教材脚本层面，真正决定芯片成败的工程深水区——斩波 OTA 闪烁噪声、NRZ DAC 码间干扰（ISI）、非交叠时钟边沿次序、StrongARM 比较器动态迟滞、桥接电容寄生以及权重校准后的静态反向跳变——往往鲜有完整复现。

**OpenADC-Suite** 将 **系统级物理建模、模块级器件尺寸设计、全晶体管 Spectre 网表、可综合数字校准 RTL、以及独立 FFT 复算与消融排障记录** 完整开源，全部指标均附可追溯的实测数据与客观验证边界，非常适合模拟 IC 设计学习、研究生科研基准对比与 AI 辅助电路设计（EDA Agent）评估。

---

## 三大 ADC 架构核心指标总览

| ADC 架构 | 目录入口 | 设计目标 | 实测关键指标 | 包含交付物 | 工艺与工具链 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **三阶连续时间 CT-ΔΣM**<br/>*（Active-RC CIFF · 3-bit NRZ + DWA · ELD 0.1 Ts）* | [`01_CT_DSM_100dB_20kHz/`](01_CT_DSM_100dB_20kHz/) | **BW = 20 kHz**<br/>`fs = 5.12 MHz`<br/>`OSR = 128`<br/>`SNDR ≥ 100 dB` | **112.47 dB** SNDR *（全晶体管无噪声，HD3 −116 dBc）*<br/>**103.11 dB** SNDR *（全晶体管含瞬态噪声，4 种子功率平均，3.17 µVrms，**1.27 mW**）* | MATLAB + Simulink（`ct_sdm3_full.slx`）、ngspice 模块设计、**可直接运行的 Spectre 全晶体管网表**、频谱数据与设计文档 | **开源 SKY130**（1.8 V）<br/>MATLAB / Simulink / ngspice / Spectre APS |
| **三阶离散时间 DT-ΔΣM**<br/>*（开关电容 CIFF · 3-bit + DWA · 斩波 OTA1）* | [`02_DT_SDM_100dB_20kHz/`](02_DT_SDM_100dB_20kHz/) | **BW = 20 kHz**<br/>`fs = 5.12 MHz`<br/>`OSR = 128`<br/>`SNDR ≥ 100 dB` | **122.88 dB** *（OTA1 混合闭环无噪）* · **103.17 dB** *（混合含噪）*<br/>**98.89 dB** *（全晶体管无噪 @ −2 dBFS）* · **101.27 dB** *（@ −6 dBFS）* | 8 篇渐进式设计报告（`01`–`08`）、MATLAB/Simulink 模型、斩波 OTA 与全晶体管网表（`v3b/v3c`）、开关/OTA 消融及独立复算脚本 | **开源 SKY130**（1.8 V）<br/>MATLAB / Simulink / ngspice / Spectre APS |
| **16-bit 2 MS/s SAR ADC**<br/>*（20 步冗余分裂 CDAC + 前台数字校准）* | [`03_SAR16_2MSPS/`](03_SAR16_2MSPS/) | **`fs = 2 MS/s`**<br/>`16-bit` Nyquist<br/>`SNDR > 90 dB`<br/>`0` 静态反跳 | **93.92 dB SNDR / 15.31 ENOB / 113.7 dBc SFDR** *（100 kHz）*<br/>**93.29 dB SNDR / 15.20 ENOB / 102.7 dBc SFDR** *（900 kHz）*<br/>**529,532 点全域静态扫描 0 反跳**（`1/64 LSB` 加密验证） | 1 ns 物理时域 MATLAB + Simulink V2（`sar16_time_domain.slx`）、ABBA 与 Shen 2018 JSSC III-C 校准 RTL、50 MHz 同步/异步 SAR RTL、1,459-MOS 异步 AMS 与单元网表 | MATLAB R2022b / Simulink<br/>Verilog / SystemVerilog / Verilog-A / Spectre AMS |

---

## 实测频谱、架构图与验证结果展示

### 1. 100 dB 20 kHz 连续时间 CT-ΔΣM（全晶体管 SKY130）
全晶体管三阶 Active-RC CIFF 调制器（斩波 OTA1 + OTA2/OTA3/求和 OTA + 7 路带反相器隔离的 StrongARM 比较器 + 温度计编码器 + DWA + 对称 Sense-Amp 重定时触发器 + 14 路 NRZ DAC 驱动），在 SKY130 TT 27 °C / 1.8 V 下实现 **112.47 dB 无噪声 SNDR** 与 **103.11 dB 含瞬态器件噪声 SNDR**（100 Hz–30 MHz，4 种子功率平均，核心功耗 **1.27 mW**）。

<p align="center">
  <img src="docs/assets/ct_dsm_spectrum.png" alt="CT-DSM 全晶体管仿真频谱 103.11 dB 含噪 / 112.47 dB 无噪" width="100%" />
</p>

<table>
  <tr>
    <td width="54%">
      <img src="docs/assets/ct_dsm_simulink.png" alt="CT-DSM 三阶 Active-RC CIFF Simulink 行为模型" width="100%" />
      <p align="center"><b>CT-ΔΣM 完整 Simulink 行为模型</b>（<code>ct_sdm3_full.slx</code>）— 与 MATLAB 逐码一致，精确建模有限 GBW、<code>tanh</code> 非线性、电阻/OTA 噪声、ELD 与 DWA。</p>
    </td>
    <td width="46%">
      <img src="docs/assets/dt_sdm_arch.png" alt="DT-SDM 三阶开关电容 CIFF 架构图" width="100%" />
      <p align="center"><b>DT-ΔΣM 开关电容架构图</b>（SKY130）— 第一级 <code>Cs = 20 pF</code>、斩波套筒式 OTA1、无源开关电容求和、7 路动态比较器与模 7 DWA。</p>
    </td>
  </tr>
</table>

### 2. 100 dB 20 kHz 离散时间 DT-ΔΣM（开关电容 SKY130）
包含从系统规格到斩波 OTA 设计的完整 8 篇技术文档（`01_system_spec.md` → `08_chopper_ota_design.md`）以及一份极具工程参考价值的深度排障报告（[`docs/DT_CT_REVIEW.md`](docs/DT_CT_REVIEW.md)）：
- 定位并修复第一级顶板/底板非交叠关断时序（`p1l` 延迟不足），使全晶体管闭环 SNDR 提升 **6.26 dB**（`92.63 dB → 98.89 dB`）；
- 通过严格控制变量的混合消融实验，揭示真实开关电容网络与真实 OTA 耦合后的动态三次谐波机制，避免“纯开关测试 −162 dBc 误判整环线性度”的经典陷阱。

### 3. 16-bit 2 MS/s 自校准 SAR ADC（建模 + RTL + 电路）
基于 **1 ns 固定步长** 的物理时域 MATLAB / Simulink V2 引擎（双边分裂 CDAC 失配、桥寄生、电压相关开关 $R_{\text{on}}(V)$、$kT/C$ 噪声、参考源 droop 恢复、比较器再生与亚稳态），配套 **ABBA 前台校准**、**Shen 2018 JSSC III-C 递归自校准 RTL**、**量化保护单调区间重构** 及 **1,459-MOS 异步 SAR AMS 网表**。

<table>
  <tr>
    <td width="50%">
      <img src="docs/assets/sar16_dynamic_fft.png" alt="16-bit 2 MSPS SAR ADC 全 Nyquist 动态频谱" width="100%" />
      <p align="center"><b>全 Nyquist 动态频谱（2 MS/s, N = 8192）</b> — 99.85 kHz 实测 <b>93.92 dB SNDR</b>（15.31 ENOB / 113.7 dBc SFDR），900.15 kHz 实测 <b>93.29 dB SNDR</b>（15.20 ENOB / 102.7 dBc SFDR），MATLAB 与 Simulink 逐位相等。</p>
    </td>
    <td width="50%">
      <img src="docs/assets/sar16_static_monotonic.png" alt="16-bit SAR 529,532 点静态单调性与冗余纠错证明" width="100%" />
      <p align="center"><b>全域静态单调性与冗余纠错</b> — 彻底消除旧加权译码的 76 次反向跳变（529,532 点扫描 + 1/64 LSB 加密 <b>0 次反跳</b>），同时在 12 个冗余级 48 组故障注入下最大误差 ≤ 1 LSB。</p>
    </td>
  </tr>
</table>

<p align="center">
  <img src="docs/assets/sar16_simulink_model.png" alt="16-bit 2 MSPS SAR ADC 1ns 物理时域 Simulink 模型" width="96%" />
</p>

---

## 端到端混合信号设计闭环

```mermaid
flowchart LR
    A["1. 系统与噪声预算<br/>Hinf / OSR / kT/C / 分裂 CDAC"] --> B["2. 物理级行为建模<br/>MATLAB + Simulink<br/>(1 ns 步长 / Active-RC 逐码一致)"]
    B --> C["3. 模块级尺寸设计<br/>ngspice + SKY130<br/>斩波 OTA · 比较器 · DWA"]
    C --> D["4. 全晶体管与数字 RTL<br/>Spectre APS · Verilog/SV<br/>ABBA & Shen-2018 校准 RTL"]
    D --> E["5. 独立复算与消融审查<br/>多子瞬态噪声 FFT<br/>52.9 万点静态扫描 · 误差归因"]
```

---

## 快速上手与复现指南

### 1. 直接运行 CT-ΔΣM 全晶体管网表（Spectre）
可直接运行的网表位于 [`01_CT_DSM_100dB_20kHz/04_final_netlist/`](01_CT_DSM_100dB_20kHz/04_final_netlist/)：

```bash
cd 01_CT_DSM_100dB_20kHz/04_final_netlist
spectre +aps +mt=8 input_noiseless.scs    # 预期：112.47 dB SNDR（TT 27°C）
spectre +aps +mt=8 input_noise_seed2.scs  # 预期：~105.6 dB（4 种子功率平均 103.11 dB）
```

> 说明：Spectre 网表已内嵌按尺寸分档的 SKY130 TT 模型卡；如需运行 `02_block_design/` 中的本地 ngspice 脚本，请将 `ota_ng.py` 中的路径指向本机开源 [SkyWater SKY130 PDK](https://github.com/google/skywater-pdk)。

### 2. 运行 DT / CT 独立 FFT 复算脚本（Python）

```bash
python 02_DT_SDM_100dB_20kHz/analysis/audit_results.py
```

### 3. 运行 16-bit 2 MS/s SAR 行为建模与全套验证（MATLAB R2022b+）

```matlab
cd 03_SAR16_2MSPS/modeling
startup_sar16;
P = sar16_config('target');
P.N = 8192; P.toneBin = 3687;   % 900.146 kHz 近 Nyquist 频点
R = run_sar16(P, 'v2/my_run', 'rapid-accelerator');
open_system('sar16_time_domain');

% 运行完整 V2 回归（12 项单测 + 动态 FFT + 52.9 万点静态扫描 + 自动出图）
verify_sar16_v2;
plot_sar16_v2;
```

---

## 仓库目录结构

```text
OpenADC-Suite/
├── 01_CT_DSM_100dB_20kHz/          # 三阶连续时间 CT-ΔΣM（SKY130）：含噪 103.11 dB / 无噪 112.47 dB
│   ├── 01_system_model/            # MATLAB 与 Simulink 模型（ct_dsm3.slx, ct_sdm3_full.slx）
│   ├── 02_block_design/            # ngspice SKY130 斩波 OTA1、OTA2/3、比较器与 PVT 设计脚本
│   ├── 03_spectre/                 # Spectre 顶层/单元网表、网表生成器、ISI 与 DWA 测试台
│   ├── 04_final_netlist/           # 可直接运行的全晶体管网表 + Verilog-A 文件
│   ├── 05_results/                 # 实测 status.json、spectrum.csv、codes.csv 与频谱图
│   └── docs/                       # OTA1_CT_DESIGN.md、CT_LOOP_CIRCUITS.md 与审查记录
├── 02_DT_SDM_100dB_20kHz/          # 三阶离散时间 DT-ΔΣM（SKY130）：开关电容 + 斩波 OTA
│   ├── docs/                       # 01_system_spec.md .. 08_chopper_ota_design.md 与框图
│   ├── matlab/ & simulink/         # 行为级建模与非理想预算脚本
│   ├── chopper_ota/ & full_sdm/    # 全晶体管 SKY130 网表、DWA 单元与消融探针
│   └── analysis/                   # 独立 FFT 复算与汇总（audit_results.py）
├── 03_SAR16_2MSPS/                 # 16-bit 2 MS/s 自校准 SAR ADC
│   ├── modeling/                   # MATLAB + Simulink V2（1 ns 物理引擎、ABBA 校准、单测与图表）
│   ├── rtl/                        # ABBA 基线、Shen-2018 校准、50 MHz 同步与异步 SAR RTL
│   ├── circuit/                    # 模拟单元网表、AMS 封装与 1,459-MOS 异步 SAR AMS 网表
│   └── docs/                       # 预算 v2、架构选型 v2、Monte Carlo v2 与收敛记录
└── docs/
    ├── assets/                     # 定制头图与精选论文级实测结果图
    └── DT_CT_REVIEW.md             # DT 与 CT 闭环独立复算审查报告
```

---

## 客观验证边界声明

为保持工程严谨性，本仓库明确区分“已验证结果”与“流片前待完善项”：
- **CT-ΔΣM**：已完成 TT 27 °C 全晶体管闭环验证（4 种子含噪平均 `103.11 dB`、核心功耗 `1.27 mW`）；参考源、偏置电流、电平移位电流源与多相时钟仍为理想激励，全环路 PVT / Monte Carlo 与版图寄生提取尚待补齐。
- **DT-ΔΣM**：OTA1 混合闭环含噪超过 `103 dB`；全晶体管核心无噪达到 `98.89 dB`（−2 dBFS）/ `101.27 dB`（−6 dBFS），残余三次谐波机制与排障路径详见 [`docs/DT_CT_REVIEW.md`](docs/DT_CT_REVIEW.md)。
- **16-bit 2 MS/s SAR**：V2 行为模型在含噪前台校准下达到 `93.92 dB` / `93.29 dB` SNDR、静态 `0` 反跳且 12/12 单元测试全部通过；同步/异步校准 RTL 与 1,459-MOS 异步 AMS 网表完整收录供学习复现（本仓库不包含任何商业晶圆厂 PDK 模型库，仿真晶体管级 SAR 网表时请自行挂载本地工艺模型）。

---

## 开源协议

本项目基于 [**MIT License**](LICENSE) 开源；开源 SKY130 工艺相关文件遵循 SkyWater SKY130 PDK 的 Apache-2.0 许可。
