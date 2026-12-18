# CT 三阶 ΔΣ 调制器（SKY130，20 kHz，100 dB SNDR）设计包

整理日期：2026-10-16。内容：系统级模型、模块设计脚本、Spectre 网表与运行脚本、可直接运行的全晶体管网表，以及最终仿真结果。

## 1. 规格

- 三阶连续时间（active-RC）CIFF，有源求和，3-bit NRZ 反馈 DAC 加 DWA，Hinf = 1.5，环路延迟补偿（ELD）0.1 Ts。
- OSR 128，fs = 5.12 MHz，信号带宽 20 kHz，全差分。
- 工艺 SKY130，VDD 1.8 V，VCM 0.9 V，参考 1.3 / 0.5 V，DAC 满量程差分 ±0.8 V。
- 考核点：输入 −2 dBFS（差分峰值 0.63546 V），带内 SNDR ≥ 100 dB。
- 主要元件：Rin = 5.1 kΩ，C1 = 76.6 pF，DAC 单元电阻 35.7 kΩ（每侧 7 个）。其余元件值见 `03_spectre/deps/parameters.json`（其中 R1/C1 是 6.8k 版的值，网表生成时会按 Rin = 5.1k 重新换算）。

## 2. 结果（全晶体管，TT，27 °C）

**测试台**：
- 晶体管级：OTA1-CT（斩波）、OTA2、OTA3、求和 OTA、7 个 StrongARM 比较器（SR 锁存，带反相器缓冲）、电平移位电阻、温度计码编码器、DWA、7 个 sense-amp 重定时触发器、14 个 DAC 单元驱动、积分器复位开关。
- 理想：vp/vn 参考、VCM、OTA 偏置电流、电平移位电流源、全部时钟（包括斩波时钟）、输入源。
- 仿真：Spectre APS，reltol 1e-5（moderate，maxstep 2 ns）。输入 4375 Hz，−2 dBFS，N = 8192，丢弃前 1024 拍，周期 Hann 窗。
- SNDR 口径：信号取第 6–8 格；噪声加失真取 20 kHz 内除信号外的所有格，谐波不剔除。

| 仿真 | SNDR | 带内噪声加失真 | 说明 |
|---|---|---|---|
| 无噪声 | 112.47 dB | 1.08 µV | HD2 −137.3，HD3 −116.0，HD4 −120.5 dBc |
| 带器件瞬态噪声（100 Hz–30 MHz），种子 2/3/4/5 | 105.61 / 103.74 / 101.88 / 102.16 dB | — | 单个种子散布较大 |
| **4 个种子按功率平均** | **103.11 dB** | **3.17 µV** | 满足 100 dB，余量约 3 dB |

频谱图见 `05_results/CT_spectrum_fullsym.png`。功耗（20 µs 冒烟）：1.8 V 电源平均 705 µA，即 1.27 mW，不含参考源。

**只验证了 TT。** 全环路 PVT、真实时钟产生电路、偏置共享和电平移位电流源的晶体管实现都还没有做（见第 6 节）。

## 3. 目录

| 目录 | 内容 |
|---|---|
| `01_system_model/model/` | 理想系统模型（MATLAB + Simulink，Hinf = 1.5），参数在 `ct_params.m`。`nonideal/` 是非理想参数扫描。这部分来自项目早期的系统级工作（另一位作者） |
| `01_system_model/simulink/` | 完整行为模型 `ct_sdm3_full.slx`：含 tanh 非线性、噪声、DWA、抖动、比较器和有源求和，与 MATLAB 逐码一致。框图在 `results/` |
| `02_block_design/` | 模块设计脚本（本地 ngspice + SKY130 原生模型），见第 5 节 |
| `03_spectre/` | Spectre 网表、网表生成器、运行器和专项测试台，见第 4 节 |
| `04_final_netlist/` | **可直接运行的全晶体管网表**：`input_noiseless.scs` 与 `input_noise_seed2.scs`（两者只差 tran 行的噪声参数），以及它们引用的两个 VA 文件 |
| `05_results/` | 最终 5 次仿真的 `status.json`（测试台描述和指标）、`spectrum.csv`、`codes.csv`、`spectre.log`，以及频谱图 |
| `docs/` | `OTA1_CT_DESIGN.md`（第一级 OTA）、`CT_LOOP_CIRCUITS.md`（OTA2/OTA3/求和 OTA、量化器、DAC 和全晶体管调试过程）；`review/` 为系统级审查记录 |

## 4. Spectre 部分（`03_spectre/`）

**最终网表**：`ct_full_core_rin5.1k.scs`（顶层环路、时钟、激励）加 `ct_full_cells.scs`（全部晶体管单元，内含按尺寸分档生成的 SKY130 TT 模型卡）。

其余网表是调试过程中的对照版本：

| 文件 | 内容 |
|---|---|
| `ct_full_core_rin5.1k_dff0.scs` | 旧的 dff0 重定时（有 DAC 码间干扰） |
| `ct_full_core_rin5.1k_saffdirect.scs` | sense-amp 重定时，但输入直接连接（驱动不对称） |
| `ct_full_core_rin5.1k_qreal.scs` / `_dreal.scs` | 拆分实验：只有量化器为晶体管级 / 只有 DAC 路径为晶体管级 |
| `ct_full_cells_nobuf.scs`、`ctq_cells_nobuf.scs` | 比较器未加反相器缓冲的旧版（有 8 mV 迟滞） |
| `ct_hybrid*_core*.scs` | 混合平台：只有 OTA 为晶体管级，量化器和 DAC 为 VA 理想模型 |

各单元：
- `ota1_ct*.scs`：OTA1-CT 的几个版本，`_cc8` 为最终的 Cc = 8 pF。
- `ota_all.scs`：四个 OTA 的合集。
- `ctq_cells.scs`：比较器、DAC 驱动和重定时单元。
- `sky130_tt_params_mim.scs`：MIM 电容参数。

脚本：

| 脚本 | 作用 |
|---|---|
| `run_ct_hybrid.py` | 运行器：拼装网表，调用 Spectre，按 (n+0.5)·Ts 取码，计算 SNDR 并写出 `status.json` |
| `build_ct_full.py` | 生成全晶体管网表。用法 `python3 build_ct_full.py <DT 网表> <输出目录>`。DT 网表（`deps/sky130_sdm_tt_P12_nol_v3b.scs`）只用来提取编码器、DWA 等数字单元 |
| `build_ct_split.py` | 生成拆分实验网表（`qtherm_va.va` 为理想温度计量化器） |
| `dac_isi_tb.py`、`dwa_timing_tb.py`、`dreal_probe_analyse*.py`、`patch_tbdesc.py` | DAC 码间干扰测试台、DWA 时序测试台、环路内 DAC 探针分析、更新测试台描述 |

`deps/` 里是这些脚本依赖的文件：
- `parameters.json`：环路元件值。
- `psf_ascii.py`：psfascii 读取器。
- `quantizer_va.va`、`dac_driver_va.va`：VA 模型。
- `sky130_sdm_tt_P12_nol_v3b.scs`：DT 网表，见上表。

**换环境运行前要改的绝对路径**（脚本里写的是原服务器路径）：
- `run_ct_hybrid.py`：`CT`（工程根目录；VA 文件从 `CT/virtuoso/ct_dsm/<cell>/veriloga/veriloga.va` 读取，`psf_ascii` 从 `CT/virtuoso/scripts` 导入）和 `SPECTRE` 的路径。可以都改成指向 `deps/`。
- `build_ct_full.py`：`parameters.json` 的路径。
- `dac_isi_tb.py`、`dwa_timing_tb.py`、`dreal_probe_analyse*.py`：`psf_ascii` 的路径和 `SPECTRE` 的路径。

最终运行时用的命令（N = 8192，第 7 格，fast 精度档）：

```bash
python3 run_ct_hybrid.py --tag fullsym_N8192_fast --N 8192 --warmup 1024 --bin 7 --profile fast --threads 8 \
    --core ct_full_core_rin5.1k.scs --ota ct_full_cells.scs
# 带噪声时加：--noise --noisefmax 30e6 --noisefmin 100 --noiseseed 2
```

## 5. 模块设计脚本（`02_block_design/`）

都用本地 ngspice 和 SKY130 原生模型（TT 及工艺角）。

| 脚本 | 作用 |
|---|---|
| `ota1ct_ng.py`、`pvt_ota1ct.py`、`spec_ota1.m`、`dev_noise.py` | OTA1-CT 设计、PVT、由环路推出的规格、器件噪声扫描 |
| `ota_lp_ng.py`、`pvt_lp.py`、`sweep_lp_cm.py`、`diag_lp_cm.py` | OTA2、OTA3、求和 OTA 设计，以及共模反馈稳定性（rz1 修正） |
| `ct_quant_ng.py`、`build_ct_quant_cells.py`、`cmp_hyst.py`、`pvt_cmp.py` | 比较器与量化器单元、迟滞测量、阈值与延迟的 PVT |
| `build_ct_hybrid.py`、`build_ct_hybrid2.py`、`ref_ct_hybrid.m` | 生成混合平台网表；MATLAB 参照 |
| `*.log` | 各 PVT 和扫描的原始输出 |

`deps/` 里是从 DT 项目借用的文件：
- `ota_ng.py`：ngspice 设计框架。
- `P_t1p2_halfcm.json`：P12 斩波输入级的设计点。
- `make_bin_card.py`、`convert_models.py`：按尺寸生成 Spectre 模型卡分档。
- `parameters.json`。

要改的路径：脚本里的 `E:/analog_Design/...` 改为本包的 `deps/`；`ota_ng.py` 里的 ngspice 可执行文件路径，以及 SKY130 PDK 路径（`sky130.lib.spice`、`models_fet.spice`）改成本机路径。SKY130 PDK 是开源的，本包里不含 PDK。

## 6. 已知局限与待办

1. 只做了 TT。比较器 PVT 和全环路 PVT 还没做。
2. 时钟（比较器、DWA/重定时、斩波）和偏置电流都是理想源，还需要真实电路。
3. 电平移位电流源是理想源，还需要晶体管实现。
4. OTA2、OTA3 和求和 OTA 各自带一份偏置电路，约 38 µA，可以改成共享偏置。
5. 环路内 DAC 每拍还有约 75 ppm rms 的残差，来源未明，估算带内贡献约 0.8 µV。

## 7. 主要设计问题与修法（详见 `docs/CT_LOOP_CIRCUITS.md`）

| 现象 | 原因 | 修法 |
|---|---|---|
| 1 MHz 左右共模振铃，个别角发散 | OTA 第一级缩小后，共模反馈环相位裕度不够 | 调零电阻 rz1 改为 30k / 100k |
| 比较器有 8.3 mV 迟滞 | StrongARM 直接接 SR 锁存，负载随锁存状态变化 | 每侧加两级反相器隔离 |
| HD2 约 −90 dBc | NRZ DAC 码间干扰：重定时 q/qb 不对称，触发器两个输入的驱动不对称 | 改为 sense-amp 触发器，两个输入用相同的反相器驱动 |
| 启动后进入极限环 | DWA 复位期间 7 个单元全部不选 | 积分电容并联复位开关，保持到 3.15 Ts |

## 8. 本包不包含

- 原始 psf 波形（每次仿真数百 MB 到 GB）和调试中间结果。
- 早期的 `matlab/` 初版设计（已被 Hinf = 1.5 的版本取代）。
- `v2/` 研究副本。
- Virtuoso OA 库。
