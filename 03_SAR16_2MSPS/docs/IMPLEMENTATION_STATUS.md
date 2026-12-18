# SAR16 / 2 MSPS 电路首版实施记录

更新：2026-10-20。已在 Typhoon 使用 SMIC180BCDE 实际 PDK 建成开关电容前端和比较器 OA 原理图，并实现、优化、综合、回放可综合 Verilog 校准与重构核心。**这是可复核的首版，尚未证明完整 ADC 达到 16 bit / 2 MSPS。**

供电为 5 V 模拟、1.8 V 数字；差分参考幅度 2.048 V，VRP=3.524 V、VRN=1.476 V、VCM=2.5 V，输入目标为 ±2 V 差分。参考、电流偏置及模拟控制时钟当前来自外部理想源。

## 工程入口

- 本地：`E:\analog_Design\SAR16_2MSPS_Circuit`。
- Typhoon：`$PROJECT_ROOT/TEST_CODEX/SAR16_2MSPS_Circuit`。
- Virtuoso 库：`sar16_2msps_circuit`，当前顶层 **`front_end_v3/schematic`**，专用桥端口 65434。
- OA 目录：上述远端工程的 `virtuoso/sar16_2msps_circuit`。
- 数字综合：`$PROJECT_ROOT/PN_calib/sar16_digital_core`。
- Spectre 数据：`/tmp/sim_work/TEST_CODEX/sar16_2msps_circuit`；主要数据和日志已回收至本地 `output/`。
- [原生网表](../output/front_end_v3_oa_netlist.scs)、[OA 备份](../output/sar16_oa_front_end_v3.tar.gz)。

## 实际模拟电路

| 模块 | 当前 cell | 实现 |
|---|---|---|
| 双半边分裂 CDAC | `split_cdac_half_v2` ×2 | 每半边 199 个 PDK 实例，含采样、VCM/VRP/VRN 三路切换、上下极板钳位及 20 组控制 |
| 前置放大/积分 | `preamp_int_v10` | 两级 MOS、多晶硅电阻、MIM 积分电容、差分均衡与加强复位 |
| 动态锁存 | `latch50_v1` | 11 管 StrongARM，实际 5 V MOS |
| 输出降压 | `down50_18_v1` ×2 | 匹配负载的 5 V 耐压 MOS 反相器，供电 1.8 V |
| 前端顶层 | `front_end_v3` | 双 CDAC、比较器、降压、偏置二极管和旁路电容；外部 100 µA 偏置输入 |

上述单元与顶层 `schCheck=(0 0)`，端子均有连接。原理图采用带网络名的工程连接方式，尚未整理为出版用电路图。[PDK 参数审计](../output/oa_parameter_audit.txt)通过。

MIM 单位为 8.2 µm × 8.2 µm，名义 134.48 fF；高段约 139.9 pF、低段约 51.6 pF/半边，桥电容约 202.49 fF。大电容拆分为 `mr<=64`，MOS 使用合法 fingers 和并联倍数，避免 PDK 回调静默截断参数。电阻每段 L=10.2 µm、W=2 µm，满足大于 5 squares 的精度建议。

当前尺寸按性能优先，采样开关很大，输入驱动和时钟驱动的面积/功耗尚未闭合。早期 60 fF 单位、超限 multiplicity 和手写简化应力参数的结果仅作探索记录。最终验证使用 Virtuoso/OCEAN 原生网表，保留 `sa/sb/sd/sca/scb/scc` 等 PDK 参数。

## 模拟验证

### 采样电荷线性度

原生 CDAC，TT/27°C/5 V，fs=2 MHz，64 点相干采样、预热 8 周期，差分输入峰值 1.7825 V；理想参考/时钟、无噪声/失配。CPH=180 fF、CPL=60 fF 是版图前占位。

| 输入频率 | 电荷 SDR | 电荷 SFDR | 等效输入残差 rms |
|---|---:|---:|---:|
| 93.75 kHz | 117.59 dB | 117.60 dB | 1.66 µV |
| 906.25 kHz | 104.19 dB | 104.21 dB | 7.78 µV |

测量将采样后的顶板返回 VCM，积分释放的差分电荷，避免把非线性结电容引起的顶板电压失真直接当作 ADC 失真。`sampling_charge_probe.va` 仅是测量仪器。**这些不是完整 ADC SNDR/ENOB**，未包含量化、比较器噪声、参考驱动、闭环转换、失配或 PEX。见 [final_charge.json](../output/final_charge.json)。

### 比较器

最终 bench `v11` 对应 OA `preamp_int_v10`。扫描 ±2、±5、±10、±50 µV；先作稳定小信号判决，再经历 −1 V 差分过载，46 ns 开始返回小信号，50 ns 积分、60 ns 锁存。22/24 ns 和 62/64 ns 的非零输入判决均正确：

| 工艺 | 模拟/数字供电 | 温度 | 判决及过载恢复 |
|---|---|---:|---|
| TT | 5.00 / 1.80 V | 27°C | 通过 |
| SS | 4.75 / 1.62 V | 125°C | 通过 |
| FF | 5.25 / 1.98 V | −40°C | 通过 |

零输入不限定方向。以上是无失配、无噪声的有限角点检查。旧 `preamp_int_v9` 在慢角过载后复位不足，最终两个积分复位 PMOS 的 `m` 从 1 增至 4，已落实在 OA 和原生网表中。见 [判决数据](../output/final_comparator.json)。

完整比较器热噪声拟合为 **12.611 µV rms**，Wald 95% 区间 **11.084–14.349 µV**；拟合中心偏移 +0.816 µV（不是失配 offset 测量）。七个输入电平每周期统计一次，各 129 次判决，共 903 次，均完成互补输出解析。原始计数及拟合见 [final_noise.json](../output/final_noise.json)。2026-10-20 后续核对中，按固定 strobe 网格排除了 Spectre 额外保存的最终端点，避免将最后一次判决统计两遍；修正前统计保留在 `output/noise_statistics_before_strobe_fix/`。`noisefmin=noisefmax=5 GHz`，仅含热噪声；未含低频闪烁、失配、trim DAC 或参考噪声。区间假设各次判决独立，单一随机种子、有限样本不替代统计签核。

TT bench 的 70–90 ns 平均电源电流折算每套比较器约 12.5 mW（包括一份 100 µA 偏置、两个 10 fF 输出负载；不含时钟驱动），是特定激励下的模拟估计。原生仿真保留了 Spectre 的 MinR 告警：小于 1 mΩ 的部分寄生 Rs/Rd 被删除。最终热噪声运行还报告过一次 c6outn 翻转时 LTE 容差临时放宽，后续统计精化须作时间步/容差收敛验证。

### DAC 建立与时序边界

实际参考开关、原生偏置和复位状态前置放大负载，测试单个电容从 VCM 切到参考。最大高段位在 4 ns 后的顶板残差约为 TT 0.925 mV、SS 7.49 mV；低段小步进更快。见 [final_settling.json](../output/final_settling.json)。

不能把比较器积分/再生时间直接当作完整 SAR 每位时序。非二进制冗余可容忍一定早期建立误差，但必须通过真实逐位闭环码流验证。**尚未证明所有位 4 ns 达到 16 bit 精度，也未证明 500 ns 整机转换。**

## 可综合数字部分

- [校准器](../rtl/sar16_calibrator.v)：默认 M=4096 对/目标，ABBA 调制、12 个学习权重、8 个锚定权重；512 次投票×12 轮 offset trim。trim 数字输出有符号 12 bit、名义 2 µV/码，模拟 trim DAC 尚未实现。
- Q16 权重、串行下位权重累加、48 bit 累加器及溢出检查；SEM 平方比较改为整数统计，不需要浮点、平方根或运行时通用除法。
- 48×48 串行平方器每轮拆为两个 48 bit 阶段，共 96 周期；符号转换、绝对值与累加分阶段。校准统计存在背压，必须遵守 `word_valid/word_ready`。
- [重构器](../rtl/sar16_reconstruct.v)：20 周期累加及精确等价的半 LSB 区间 guard；50 MHz 下输出延迟约 400 ns、最短连续接收间隔 21 周期约 420 ns，可覆盖 2 MSPS 的数字重构吞吐。
- [数字顶层](../rtl/sar16_digital_core.v)：异步复位拉低、两级同步释放；重启校准清除正在重构的旧字。外部快速模拟控制 FSM 尚未实现。

校准器只读取可观测的比较字，不输入物理电容真值。验证激励中的已知扰动仅用于独立造数据。

## 数字验证与综合

MATLAB 金标准全部通过官方 MathWorks MCP，调用独立 V2 参考函数生成。

| 检查 | 结果 |
|---|---|
| RTL 全码解码 | 两组权重，各 1,048,576 个比较字；code/projected/recovered 全部一致 |
| RTL 校准 | 正常 104,448 帧、SEM 失败、rail 失败；权重、trim、状态符合参考 |
| 重启 flush | 中途丢弃旧字通过 |
| 映射后功能 GLS | 顶层完整校准 104,448 帧，再核对 4,137 个黄金解码字；50 MHz 通过 |
| 本地 ModelSim | 编译通过，运行被 Terminal Services 许可证限制阻止，未绕过许可 |
| 已完成仿真平台 | Typhoon 授权的 Xcelium 22.09；RTL/GLS 日志已回收 |

最终 Genus 21.16 使用 SCC018 UHD RVT，SS/1.62 V/150°C、20 ns 时钟，setup uncertainty=2.0 ns、hold uncertainty=0.05 ns，显式 I/O max/min=2.0/0.2 ns，输出 20 fF 内部 IP 负载。SDC 全部成功，无未解析模块。

| 综合结果 | 数值 |
|---|---:|
| 单元数 / 时序单元数 | 8,505 / 1,607 |
| 标准单元面积 | 120,621.313 µm²，约 0.1206 mm² |
| WNS / TNS | +4.9 ps / 0 |
| 数字功耗预估 | 5.095 mW，仅 vectorless 默认活动率估计 |

关键路径是校准统计 80 bit 平方和累加。2 ns 预留已计入 STA；仍需 PnR 后验证时钟树、互连、hold、OCV 与复位。综合 SDF 已交付，但本次 GLS **未注入 SDF**。尚无 DEF/GDS/PEX/DRC/LVS 或版图后签核结果。

证据：[RTL 日志](../output/xcelium_rtl.log)、[GLS 日志](../output/xcelium_gls.log)、[QoR](../output/synthesis/qor.rpt)、[STA](../output/synthesis/timing.rpt)、[映射网表](../output/synthesis/sar16_digital_core_mapped.v)。

## 下一阶段

1. 实际逐位 SAR 控制、非重叠时序、模拟前端与 RTL 校准联调；验证 500 ns 完整转换。
2. 根据闭环结果调整参考开关及建立时间，完成参考缓冲、时钟驱动、1.8→5 V 控制转换和 offset trim DAC。
3. 闭环 DNL/INL/SNDR、噪声、失配 Monte Carlo、更多角点/频率、校准收敛与误码率验证；当前锚定权重方案不提供绝对增益校准。
4. 面积/功耗收敛、模拟版图与 PEX、数字 PnR 和签核。

复现工具位于 `tools/` 与 `scripts/`。OA 创建脚本有已存在单元保护，不应当作原位更新脚本反复执行。
