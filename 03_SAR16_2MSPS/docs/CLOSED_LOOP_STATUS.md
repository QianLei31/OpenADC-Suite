# 16 位输出 / 2 MSPS 电路闭环验证

此页保留首轮闭环搭建与测试过程。后续测量结果和方案取舍以[模拟验证记录](ANALOG_VALIDATION.md)为准。

更新：2026-10-20，测试进行中。验收口径为 **16 位输出、连续 2 MSPS、近 Nyquist SNDR 约 94 dB，并检查 INL、DNL 和缺码**。16 位输出不等于 16 位 ENOB。

当前工作优先级按用户最新要求调整为：**先确定模拟电路，整体使用 Verilog RTL + PDK AMS 联调即可；暂不继续综合、门级或后端优化。** 下文已有数字结果仅作为历史记录。

## 当前实现

- 模拟顶层 `sar16_2msps_circuit/front_end_v5`，由 Virtuoso/OCEAN 原生网表导出，包含双 `split_cdac_half_v3`、`preamp_int_v10`、StrongARM 锁存、1.8 V 输出降压以及 `trim_r2r_v1`。
- [原生网表](../output/front_end_v5_oa_netlist.scs)中的 PDK MOS、MIM 和电阻直接进入 Spectre；未以理想比较器或理想 CDAC 替换。
- [sar16_sequencer.v](../rtl/sar16_sequencer.v)：200 MHz、100 周期/正常转换、500 ns 连续帧，20 次比较。参考开关采用跨越判决更新的 5 ns 断开窗口。提前一拍的译码寄存器减轻半周期路径；与之前正在运行的 AMS 版本逐边沿比对通过，模拟控制波形一致。
- [sar16_adc_core.v](../rtl/sar16_adc_core.v)：50 MHz 校准/重构核心通过保持数据的 toggle mailbox 与 200 MHz 控制器交互，包含请求/应答同步、背压及重新校准的复位释放。
- 实体 12 位互补 R-2R trim DAC 通过电阻注入第一级输出节点。原生 DC 测试斜率约 2.278 µV/code，范围约 ±4.56 mV。RTL 只使用比较器反馈寻找 trim，不读取该测量斜率或电容真值。
- 校准采用原有 ABBA 和 SEM≤0.01 LSB 判据。新增 ±7、±5、±3、±1 code 的实体 trim 抖动，同一 ABBA 四帧内保持恒定，以减轻确定性量化偏差。默认 M=4096、trim N=512 未降低；短测试使用 M=16/64、trim N=2，不代表默认统计精度验证。

## DAC 建立优化

[扫描结果](../output/dac_ref_sweep.json)比较参考传输门规模 8、16、32；最终采用 16，保持原生合法器件几何并增加并联倍数。

| 最高位单次跳变 | 原始规模 4，4 ns 残差 | 规模 16，4 ns 残差 |
|---|---:|---:|
| TT | 925 µV | 24.97 µV |
| SS | 7490.6 µV | 29.62 µV |

以上相对跳变后 39 ns 的电路电压测量，包含开关寄生和保持节点尾部变化。规模 32 仅有小幅改善，因此没有继续翻倍。剩余误差必须由实际逐位转换、冗余范围和最终失真检验，不能由单次阶跃推断完整 ADC 达标。

## 已取得的闭环证据

1. Xcelium 22.09 + Spectre 21.1 AMS 已将实际 PDK 前端和 Verilog SAR 控制器接通。16 个 DC 样本通过，raw 和输出码均连续 500 ns；未触发 mailbox、比较器互补状态或未知码错误。
2. 64 点调试正弦（另有 8 点预热），906.25 kHz 输入，差分峰值 1.782501876 V。APS 的无噪声码流 SINAD 为 94.316 dB，Spectre X 默认设置为 94.263 dB。此记录少于 1024 点且关闭瞬态噪声，**不是 94 dB 含噪声 SNDR 验收结果**。
3. 两种求解器的 64 个输出有 11 个不同，最大相差 2 LSB。Spectre X 默认预设覆盖了网表容差；严格复测显式使用 `-preset_override`，日志确认 reltol=1e-6、vabstol=1 nV、iabstol=10 fA、maxstep=500 ps 和 gear2only。严格复测已完成，SINAD=94.270 dB，与 APS 相差 0.046 dB；64 个码中 2 个相差 1 LSB，其余一致。默认 Spectre X 的谐波分布与严格结果有差异，最终长记录继续使用 APS。
4. MATLAB 分析通过配置的 MathWorks MCP 执行。[APS 短记录分析](../output/adc_tone64_spectrum.json)、[Spectre X 短记录分析](../output/adc_tone64_spectrex_spectrum.json)明确标记关闭噪声、理想供电和驱动。
5. 新数字顶层已完成一次 SS/1.62 V/150°C 综合，9404 个标准单元、1794 个时序单元、133306.216 µm²，200 MHz 与 50 MHz 无负裕量。200 MHz 最差路径报告约 0 ps，不能视为布局布线后的时序保证。调整优先级前已启动的提前译码版本综合也已结束，暂不继续展开数字实现工作。
6. 综合门级控制回归包含 256 个正常输出、进入校准、复位恢复后 32 个输出；322 个 raw 事件和所有输出码与 RTL 一致。这是功能门级测试，未回标 SDF；比较器仅在这项逻辑回归中使用明确标识的理想测试模型。

## 当前运行及未闭合项目

- 实体校准：无抖动 M=16 和有抖动 M=64 两组均在运行，需以 `AMS_CAL_DONE`、最终权重和独立 MATLAB 逐帧回放一致为完成证据。任何 `CAL_FAIL` 都保留，不放宽 SEM 门限来通过。
- 严格容差的 64 点求解器复测已完成，见[严格频谱结果](../output/adc_tone64_spectrex_tight_spectrum.json)。
- 近 Nyquist 未校准基线：990234.375 Hz、1032 个输出（8 个预热 + 1024 个分析样本），APS，运行中。
- 增加实际 trim DAC 后的比较器热噪声测试正在运行。旧版 12.575 µVrms 不包含该负载，不能直接作为新版最终噪声。
- −1 V、0 V、+1 V 三个主要进位区域的 ±8 LSB 窗口正在按 0.25 LSB 步进扫描，共 219 个输出（含各窗口预热）。可检查局部单调性和码宽，码宽测量分辨率对应 ±0.25 LSB 区间。尚无全码域 INL/DNL/缺码结论，稀疏窗口不能外推全域无缺码。
- 全 ADC 的 64 点噪声诊断运行中，Spectre 日志确认开启 noisefmax=5 GHz、noisefmin=32 kHz、seed=20261020，直接使用 PDK 噪声源；低于 32 kHz 的噪声密度展平。该设置与短记录长度相配，仍不是完整 1024 点含噪声验收。
- SS/4.75 V/1.62 V/125°C 与 FF/5.25 V/1.98 V/−40°C 的实际前端短帧闭环检查运行中，使用对应电压的 AMS 控制接口。
- 全 ADC 含噪声动态频谱、PVT/失配与版图寄生验证尚未完成。
- 1.8→5 V 电平转换和大负载控制缓冲仍由 AMS 理想接口驱动（1 Ω、200 ps）；参考和电源为理想源。输入驱动、参考缓冲、时钟驱动面积和功耗尚未闭合。因此当前结果仅适用于明确写出的前仿真边界。

复现入口：[AMS 测试平台](../ams/tb_ams_adc.sv)、[AMS 运行脚本](../scripts/run_ams_case.csh)、[频谱分析](../tools/analyze_ams_codes.m)、[实际校准回放](../tools/replay_ams_cal.m)、[门级控制回归](../scripts/run_adc_mapped_check.csh)。
