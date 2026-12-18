# CT DSM 非理想模型

理想基线保留在上一级，本目录所有参数都可独立关闭。模型用于敏感度与预算分析，尚不是 PDK 提取模型。

## 运行

```matlab
cd('E:/analog_Design/ct_dsm_100dB_20kHz/model/nonideal')
run_nonideal           % 各单项及组合预算扫描
run_nonideal_simulink  % 线性 OTA/RC/ELD 的 MATLAB–Simulink 对照
run_gm_sweep           % 虚地误差的非线性软饱和扫描
open_system('ct_dsm3_nonideal.slx')
```

仅运行一组：

```matlab
addpath('..')
p = ct_params();
n = ni_params();                 % 全部关闭
n.A0_dB = [70 Inf Inf];           % 只改变第一级
n.GBW_Hz = [20e6 Inf Inf];
n.CpOverCi = [.1 0 0];
r = simulate_nonideal(p,n);
m = measure_sndr(r.code,p);
m.SNDR
```

组合示例从 `nonideal_example.m` 改参数。结果在 `results/summary.csv`、`sweep.csv` 和 `.mat` 文件；不要改仿真内核来改尺寸预算。

## 参数和实现范围

| 参数 | 单位与意义 | MATLAB | 当前 Simulink |
|---|---|---|---|
| A0_dB | 三个 OTA 的有限直流增益 | 有 | 有 |
| GBW_Hz | 三个单极点 OTA 的 GBW | 有 | 有 |
| CpOverCi | 各虚地节点的寄生 / 积分电容 | 有 | 有 |
| RCscale | 各级 RC 时间常数比例；>1 变慢 | 有 | 有 |
| delayError_Ts | 主 DAC 延迟偏差，ELD 系数不重调 | 有 | 有 |
| eldGainError | 辅助 ELD 路径系数相对误差 | 有 | 有 |
| dacMismatch、DWA | 主 DAC 7 单元失配及循环选通 | 有 | 尚未接入 |
| jitter_ps | 主 DAC 更新沿独立 RMS 抖动 | 一阶时间扰动 | 尚未接入 |
| edgeSkew_ps | DAC 上升/下降沿中心时刻差 | 一阶时间扰动 | 尚未接入 |
| inputNoise_nVrtHz | 连续白噪声，单边输入等效 ASD | 精确线性状态噪声协方差 | 尚未接入 |
| comparatorOffset_V | 七个量化阈值偏移 | 有 | 尚未接入 |
| comparatorNoise_Vrms | 量化器输入处的每拍等效噪声 | 有 | 尚未接入 |
| gmLinearRange_V | OTA 虚地误差的 tanh 软饱和尺度 | 非线性相位积分 | 尚未接入 |

Simulink 目前只用于确定性线性模拟环路对照；传入尚未接入的随机或非线性参数会明确报错，不会悄悄忽略。

`ni_params` 默认全关。有限 A0/GBW/Cp 和 RC 的三个值分别对应一级、二级、三级，关闭用 Inf 或零。失配归一化为平均单元权重 1，隔离 INL 与总增益；DWA 作用于主 DAC，未把辅助 ELD DAC 的独立失配算进去。

## OTA 方程

时间 `tau=t/Ts`，输出状态 `v` 和虚地差模误差 `e`：

```text
v' = w * (e - v/A0)
(1+Cp/Ci)*e' = k*input - g*e - v'
w = 2*pi*GBW/fs
```

第一级有输入和反馈两路电阻，`g=2*k1`；后两级 `g=k2/k3`。线性模型以矩阵指数精确积分，不在理想积分器后任意加一个低通。`ni_matrices.m` 保留各级虚地状态；Simulink 则使用由同一方程得到的二阶传递函数，两种实现相互核对。

可选软饱和替换第一行：

```text
v' = w * Vlin * tanh((e-v/A0)/Vlin)
```

这个模型描述受虚地差模误差驱动的有限电流效应，不是输出电压硬限幅。它的渐近摆率为 `2*pi*GBW*Vlin`（V/s），Vlin 尚未从 CT OTA 的 I(vid) 曲线提取。采用 RK4 相位积分；固定输入/DAC 下 64 与 128 步的最大状态差约 3.14e-10 V。此检查只验证该段数值积分，不证明完整电路模型充分。

## 已完成的检查

- 非理想全部关闭时直接复用已对齐的理想内核。
- 有限 A0 的直流传递与解析值一致。
- 连续白噪声强度检查通过，噪声在积分前注入，没有重复除以 OSR。
- DAC 单元平均权重、输出端点与编码检查通过。
- A0=70/60/60 dB、GBW=20/10/5 MHz、Cp/Ci=0.1：MATLAB 与 Simulink 均为 **112.9244 dB**。

## 扫描结果摘录

以下为 4.53125 kHz、−2 dBFS、32768 点、4096 点启动、Hinf=1.5。随机项按 3 个种子在功率域平均；确定性项的 seed 不改变结果，不能把这 3 次当独立统计样本。

| 条件 | SNDR / dB |
|---|---:|
| 理想基线 | 114.92 |
| 第一级 GBW=2 MHz，其余理想 | 107.88 |
| 第一级 GBW=5 MHz，其余理想 | 111.77 |
| RC 时间常数整体 +30% | 107.03 |
| DAC 单元失配 0.1%，不开 DWA | 71.55 |
| 同样失配，打开 DWA | 115.29 |
| 主 DAC 沿抖动 5 ps RMS | 114.25 |
| 主 DAC 沿抖动 50 ps RMS | 101.42 |
| 上升/下降沿中心时刻差 50 ps | 94.88 |
| 输入白噪声 25 nV/sqrt(Hz) | 102.48 |
| 组合示例 | 102.17 |

组合示例：A0=70/60/60 dB、GBW=20/10/5 MHz、Cp/Ci=0.1、主 DAC 0.1% 失配+DWA、5 ps 更新沿抖动、25 nV/sqrt(Hz) 输入白噪声；**不含 gm 软饱和、边沿不对称或比较器非理想**。在 4.53125 和 18.59375 kHz、3 种子下为 101.48–102.63 dB，均未过载。这是可复现的假设预算，不是电路已达标。

第一级线性 A0=70 dB、GBW=20 MHz、Cp/Ci=0.1，单独加入假设的 gm 软饱和：

| Vlin | SNDR / dB |
|---|---:|
| 无限（线性） | 113.96 |
| 50 mV | 112.68 |
| 20 mV | 101.96 |
| 10 mV | 89.83 |

## 解释边界

单项较基线改善一两 dB可能来自有限记录的码流变化，不要当成非理想“有益”的结论。随机噪声、多初相位、跨种子收敛仍需按用途扩展。

本模型尚不含真实 OTA 的 CMFB、额外极点/输出阻抗、输出电压限幅、非线性电容、参考源随码值变化、斩波噪声折叠、比较器亚稳态。抖动只作用于主 DAC 更新沿，不含采样时钟与 ELD DAC 的相关抖动；边沿不对称按脉冲面积误差一阶近似，不是完整上升/下降波形。比较噪声是量化器输入处的共同等效采样噪声，不是七个独立噪声比较器。

非线性 gm 与连续白噪声暂不组合，避免把线性状态协方差错误地当作时变非线性噪声模型。所有这些范围在代码中有明确限制。
