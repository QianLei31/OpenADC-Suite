# CT SDM 的完整 Simulink 模型（ct_sdm3_full.slx）

三阶 CIFF 连续时间 SDM：有源 RC 积分器，3-bit NRZ DAC，ELD 为 0.1 Ts，量化器前采用**有源求和**，fs 5.12 MHz，OSR 128。模型全部用差分电压表示，元件值为每侧的值。

模型由 `build_ct_slx.m` 生成，参数写在模块上。求解器是定步长 ode4，步长 h = Ts/80：DAC 的 0.1 Ts 偏移和噪声的 Ts/16 保持时间都正好是 h 的整数倍。

原来的 `model/ct_dsm3.slx`（理想环路）和 `model/nonideal/ct_dsm3_nonideal.slx`（线性非理想）保持不动。本模型补上了那里标为“尚未接入”的各项：OTA 的 tanh 非线性、电阻和 OTA 的热噪声、DAC 失配与 DWA、DAC 沿抖动、比较器失调与噪声、有源求和的带宽。

## 运行方式
```matlab
cd E:/analog_Design/ct_dsm_100dB_20kHz/simulink
p = ct_sim_params('circuit_v2');   % 当前电路：Rin 5.1k、OTA1-CT v2、热噪声；也可选 'ideal' 或 'circuit_v2_r68'
p.ni.seed = 3;                     % 按需改参数
r = run_ct_slx(p);                 % 生成、仿真、计算 SNDR（r.m.SNDR、r.m.HD3_dBc）
open_system('ct_sdm3_full')        % 查看（保存的是 circuit_v2 版本）
validate_ct_slx; validate_ct_slx_part2   % 与 MATLAB 参考模型比对
```

## 模块与电路的对应（当前电路的数值）
| 子系统 / 模块 | 对应电路 | 方程与参数 |
|---|---|---|
| Input u | 差分输入 | 0.63546 V 峰值（−2 dBFS），4375 Hz |
| Resistor noise 1 | Rin 与 Rdac 的热噪声 | 折算到输入的单边功率谱 16kT·R1（R1 = 5.1k 时为 18.4 nV/√Hz） |
| Resistor noise 2、3 | R2、R3 的热噪声 | 在第二、三级输入端，功率谱 8kT·R |
| OTA1/2/3 noise | OTA 输入噪声 en | 与 OTA 输入串联，噪声增益由电路方程自然给出 |
| Integrator j (active-RC, OTAj) | 有源 RC 积分器加单极点 OTA | (C+Cp)·dE/dt = in/R − E·Σ(1/R_i) − C·dV/dt；dV/dt = 2π·GBW·f(E + en − V/A0)，其中 f 为 tanh（输入级线性范围 Vlin）。OTA 理想时 C·dV/dt = in/R |
| 第 1 级 | Rin = Rdac = 5.1k，C1 = 76.59 pF | DAC 为 7 个 35.7k 单元；OTA1：GBW 17.6 MHz，A0 93 dB，Cp 2 pF，Vlin 67 mV，en 6 nV/√Hz |
| 第 2 级 / 第 3 级 | 20k / 38.77 pF；400k / 3.44 pF | OTA2、OTA3 默认理想 |
| Active summer | 有源求和 | y = 1.3899·x1 + 1.9734·x2 + 2.4602·x3 − 0.06826·q[n−1]；满量程送入量化器，没有衰减；可设带宽 sumBW_Hz |
| Sample at n Ts 与 Quantizer (7 comparators) | 7 个比较器 | 阈值 (−6:2:6)·Vunit 加失调，另加比较器噪声 |
| q[n−1] (ELD DAC) | ELD 补偿 DAC | 取上一拍的名义码值 |
| DWA and unit DAC | DWA 与 7 个单元 | 单元权重可设失配 |
| NRZ DAC (update n Ts + ELD) | NRZ DAC | 在 n·Ts + 0.1·Ts 更新；沿抖动按同等脉冲面积折算为 d + (d_prev − d)·δt/Ts |

环路系数 k、c、eld、延迟取自 `model/ct_params.m`（Hinf 1.5），与 MATLAB、原 Simulink 模型和 Spectre 平台对齐。电容按 C = 1/(fs·k·R) 计算。

## 验证（`results/validation.txt`）
测试条件：−2 dBFS，4375 Hz，N=8192，另加 1024 点预热。参考模型为 `model/simulate_ct.m` 与 `model/nonideal/simulate_nonideal.m`。

| 情况 | Simulink | MATLAB | 结论 |
|---|---|---|---|
| 理想环路 | 114.81 dB | 114.81 dB | 9216 个码完全一致 |
| 线性 OTA：GBW 20/10/5 MHz，A0 70/60/60 dB，Cp/C 0.1 | 112.77 dB | 112.77 dB | 完全一致 |
| 比较器失调 ±30 mV（固定图样） | 108.88 dB | 108.88 dB | 完全一致 |
| RC 时间常数 ×1.2 | 111.03 dB | 111.03 dB | 完全一致 |
| DAC 失配 0.5% 加 DWA，同一组权重 | 113.35 dB | 113.35 dB | 完全一致 |
| OTA1 tanh（17.6 MHz，Vlin 67 mV），4 个初相位的功率平均 | 113.47 dB | 113.42 dB | 非线性环路对数值误差敏感，码流会在约 1500 拍后分叉，因此比较平均值 |
| 只有 Rin 与 Rdac 热噪声（5.1k），4 个种子平均 | 105.65 dB | 105.13 dB | 统计误差内 |
| DAC 沿抖动 20 ps，4 个种子平均 | 109.30 dB | 109.60 dB | 统计误差内 |

**电路预设与 Spectre CT 混合平台对照**（混合平台中 OTA1 为晶体管级，其余理想）：

| 预设 | Simulink 无噪声（4 个初相位平均） | Simulink 含噪声（4 个种子平均） | Spectre 含噪声（4 个种子平均） | Spectre 无噪声（初相位 0） |
|---|---|---|---|---|
| circuit_v2_r68（Rin 6.8k） | 113.87 dB | 102.76 dB | 102.1 dB | 115.6 dB |
| circuit_v2（Rin 5.1k） | 113.19 dB | 103.91 dB | 103.05 dB | 115.5 dB |

- Simulink 含噪声的结果比 Spectre 高约 0.8 dB，因为模型里 OTA1 只有白噪声，不含斩波残余和 1/f。
- 无噪声时 Simulink 比 Spectre 低约 2 dB：用 2nUT 近似 tanh 输入级偏保守。

## 局限
- OTA 用单极点电压放大器表示，输出阻抗为零，所以不体现电阻负载和两级 OTA 的第二极点；斩波没有建模。
- 参考电压噪声没有建模。
- ELD DAC 没有失配。
- 求和器默认是理想的。
