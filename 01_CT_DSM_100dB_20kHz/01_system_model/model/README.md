# 三阶 CT DSM：简洁 MATLAB / Simulink 基线

当前只验证理想 CT 环路，不含 OTA 噪声、非线性、斩波、DAC 失配和时钟抖动。不要把理想 SNDR 当成电路达标。

## 直接运行

```matlab
cd('E:/analog_Design/ct_dsm_100dB_20kHz/model')
run_matlab                 % MATLAB 精确 CT 积分与基本验证
run_simulink               % 连续时间 Simulink 模型，同条件 FFT
open_system('ct_dsm3.slx')  % 查看/修改模块连接
```

需要 MATLAB + Simulink（已在 R2022b 运行）；此简洁版本不依赖外部 Delta-Sigma Toolbox。

`run_simulink` 会按 `ct_params.m` 重建 `.slx`，保证与 MATLAB 参数一致。若手工修改 `.slx`，请另存模型并直接用 Simulink 的 Run 或 `sim` 运行，避免被生成器覆盖。

## 先看这几个文件

| 文件 | 用途 |
|---|---|
| `ct_params.m` | 所有参数、环路系数；修改参数从这里开始 |
| `simulate_ct.m` | 核心 MATLAB 仿真，约 30 行 |
| `ct_matrices.m` | 三个连续积分器的 A、B 矩阵 |
| `measure_sndr.m` | 周期 Hann FFT、信号与噪声功率积分 |
| `run_matlab.m` | MATLAB 运行及幅频/初相位检查入口 |
| `ct_dsm3.slx` | 可视化 Simulink 模型 |
| `build_simulink.m` | 自动生成 `.slx`，不需要手工连线 |
| `run_simulink.m` | 运行 Simulink 并与 MATLAB 结果对比 |
| `validate_simulink.m` | 固定 DAC 码流回放 + 六初相位功率平均对照 |

结果均放在 `results/`，运行日志在当前目录。`matlab/` 初版和 `review/` 文件保持原样；当前入口是本 `model/` 目录。

## 环路方程

所有变量都是差分电压。令归一化时间 `tau = t/Ts`：

```text
dx1/dtau = k1 * (u - dac)
dx2/dtau = k2 * x1
dx3/dtau = k3 * x2

y[n] = c1*x1[n] + c2*x2[n] + c3*x3[n] - eld*q[n-1]
q[n] = 8 电平量化(y[n])
```

每个 `n*Ts` 先采样判决，在 `n*Ts + 0.1*Ts` 后更新主 DAC；此前保留上一拍 DAC 值。ELD 支路使用上一拍码，不引入当前拍代数环。

| 参数 | 值 |
|---|---:|
| 阶数 / 量化与 DAC 位数 | 3 / 3 bit |
| 带宽 / OSR / 采样率 | 20 kHz / 128 / 5.12 MHz |
| NRZ 反馈延迟 | 0.1 Ts = 19.53125 ns |
| DAC 外端电平 | ±0.8 V，8 电平 |
| 输入差分峰值 | 0.6354626 V，−2 dBFS |
| Hinf | 1.5（当前验证基线） |
| FFT / 丢弃启动点数 | 32768 / 4096 |
| 默认输入频率 | 4531.25 Hz（第 29 格） |

`RCscale` 表示实际 RC 时间常数比例，>1 会减慢积分；它与初版的积分速度比例正好互为倒数。不要改变 `delay` 后误认为当前 ELD 系数仍是重新合成过的，只能把这种改动当作容差测试。

## 为什么 MATLAB 逐拍循环仍是 CT

输入是连续正弦，DAC 是两段常值 NRZ 波形。`simulate_ct.m` 用矩阵指数精确计算每一拍内的连续积分；没有把输入替换成采样保持信号，也没有把每个积分器直接写成 DT 累加器。积分链满足 `A^3=0`，因此 DAC 脉冲积分可用三项多项式精确表达。

Simulink 独立使用三个 Continuous Integrator、采样保持、由基本运算块组成的量化器、带采样偏移的 NRZ 保持器和 Unit Delay。量化器子系统可双击展开，没有自定义大函数。

NRZ 保持器的采样时间是 `[Ts, delay*Ts]`，因此只在 `nTs+ELD` 更新。没有用连续 Transport Delay 对跳变码流进行插值。启动复位时状态全为零，DAC 在首个更新沿之前也为零；该初始化在 MATLAB 和 Simulink 中一致。

## 验证口径

1. FFT 输入正弦的积分功率必须等于 `amp^2/2`。
2. NTF 低频斜率应为约 60 dB/十倍频程。
3. 分别记录启动全过程与丢弃启动后的量化器过载，状态最大幅度包含启动段。
4. Simulink 首先回放同一 DAC 码流，以排除积分方程、反馈符号和时序错误。
5. 闭环码流对微小数值扰动敏感，首次量化分歧后不要求每拍相同；比较多初相位的信号/残余功率平均，不能对 dB 值简单求算术平均。

`results/matlab_summary.json`、`results/simulink_summary.json`、`results/validation.json` 保存实测值。没有预设 SNDR 为某个目标，也没有用理想噪声替换实际残余。

### 已跑通的结果

| 检查 | 实测 |
|---|---:|
| 标称 MATLAB 理想 SNDR | 114.916217 dB |
| 标称 Simulink 理想 SNDR | 114.916263 dB |
| 标称 SNDR 差值 | 0.000045 dB |
| 六初相位的 MATLAB 功率平均 SNDR | 115.833011 dB |
| 六初相位的 Simulink 功率平均 SNDR | 115.860707 dB |
| 六相位平均差值 | 0.027696 dB |
| 固定码流回放的 x1/x2/x3 最大绝对误差 | 2.74e-13 / 2.89e-12 / 4.69e-11 V |
| 理想 NTF 低频斜率 | 60.000 dB/dec |

三频点（2.03125 / 4.53125 / 18.59375 kHz）× 三初相位的 −2 dBFS MATLAB 检查均无量化器过载；最小理想 SNDR 113.62 dB。峰值检查包括启动段，三个状态最大值均在 0.45 V 内。

标称 Simulink 全部 36864 拍约运行 1.35 秒（本机该次实测，不含 MATLAB 启动）。首次与 MATLAB 的码流分歧在第 25535 个采样点，但带内功率一致。固定码流回放使用更严格的求解器设置，以防三次开环积分放大细小积分偏差。

## 当前限制

Hinf=1.5 的原筛选误判已避开：先缩放内部状态，再使用物理电压范围作检查。有限记录的稳定性不代表所有输入/PVT 稳定，也不能据此取消 RC 校准需求。

本轮不运行 Spectre，不决定是否用斩波或哪种真实 OTA。

## 非理想版本

已新增 `nonideal/`，理想模型保持不变。参数在 `nonideal/ni_params.m`；从 `run_nonideal`、`run_nonideal_simulink`、`run_gm_sweep` 分别运行单项/组合扫描、线性 Simulink 对照和 gm 软饱和检查。具体模型范围及结果见 `nonideal/README.md`。
