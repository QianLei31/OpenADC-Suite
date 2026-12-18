# 采样开关与参考开关：独立线性度及尺寸取舍

按当前要求，先分别验证两类开关、优化尺寸，再回到整机性能。当前 OA 基线仍为 `front_end_v5 / split_cdac_half_v3`，尺寸试验尚未替换它。

## 采样开关

下表为实际原生前端负载、75 ns 采样窗口、2 MSPS、906.25 kHz、64 点无噪声电荷测试。1 Ω 控制驱动；输入源阻抗为每个差分支路的串联电阻。TT=5 V/27°C，SS=4.75 V/125°C。低频 93.75 kHz 结果在各 JSON 内。

| 测试 | 采样尺寸 | 钳位尺寸 | 输入源阻抗 | 电荷 SDR | 等效残差 rms |
|---|---|---|---:|---:|---:|
| [sampling_v5_tt_clk1](../output/sampling_v5_tt_clk1_summary.json) | 1× | 1× | 0 Ω | 103.819 dB | 8.120 µV |
| [sampling_v5_ss_clk1](../output/sampling_v5_ss_clk1_summary.json) | 1× | 1× | 0 Ω | 95.191 dB | 21.927 µV |
| [sampling_size_s2_tt](../output/sampling_size_s2_tt_summary.json) | 2× | 1× | 0 Ω | 108.437 dB | 4.772 µV |
| [sampling_size_s2_ss](../output/sampling_size_s2_ss_summary.json) | 2× | 1× | 0 Ω | 100.106 dB | 12.452 µV |
| [sampling_size_s4_ss](../output/sampling_size_s4_ss_summary.json) | 4× | 1× | 0 Ω | 104.004 dB | 7.949 µV |
| [sampling_size_cl2_ss](../output/sampling_size_cl2_ss_summary.json) | 1× | 2× | 0 Ω | 93.794 dB | 25.751 µV |
| [sampling_v5_tt_rin1](../output/sampling_v5_tt_rin1_summary.json) | 1× | 1× | 1 Ω | 98.914 dB | 14.282 µV |
| [sampling_v5_ss_rin1](../output/sampling_v5_ss_rin1_summary.json) | 1× | 1× | 1 Ω | 93.956 dB | 25.276 µV |
| [sampling_size_s2_ss_rin1](../output/sampling_size_s2_ss_rin1_summary.json) | 2× | 1× | 1 Ω | 85.436 dB | 67.410 µV |
| [sampling_size_s4_ss_rin1](../output/sampling_size_s4_ss_rin1_summary.json) | 4× | 1× | 1 Ω | 78.686 dB | 146.632 µV |
| [sampling_size_n2_ss](../output/sampling_size_n2_ss_summary.json) | N管2×，另一类1× | 1× | 0 Ω | 88.955 dB | 44.953 µV |
| [sampling_size_p2_ss](../output/sampling_size_p2_ss_summary.json) | P管2×，另一类1× | 1× | 0 Ω | 105.839 dB | 6.436 µV |
| sampling_size_n05_ss_rin1 | N 0.5× / P 1× | 1× | 1 Ω | 运行中 / 待运行 | — |
| sampling_size_p2_ss_rin1 | P管2×，另一类1× | 1× | 1 Ω | 运行中 / 待运行 | — |
| sampling_size_p2_ss_rin01 | P管2×，另一类1× | 1× | 0.1 Ω | 运行中 / 待运行 | — |
| sampling_size_n05_ss | N 0.5× / P 1× | 1× | 0 Ω | 运行中 / 待运行 | — |
| sampling_size_p3_ss | N 1× / P 3× | 1× | 0 Ω | 运行中 / 待运行 | — |
| sampling_size_p2_tt | N 1× / P 2× | 1× | 0 Ω | 运行中 / 待运行 | — |

初筛显示：理想输入源下增大采样管有效，但每路串联 1 Ω 后，SS 的原尺寸/2×/4×分别约为 93.96/85.44/78.69 dB。不能据理想源结果直接放大开关。单独增大顶板钳位管反而恶化高频失真；只扩大 PMOS 的 105.84 dB 理想源结果优于同时扩大两类管，正在复查其阻抗敏感性。前级输出阻抗尚未确定，暂不锁定最终尺寸。

MATLAB 通过配置的 MCP 独立复核已完成短记录，见 [复核结果](../output/switch_linearity_matlab_check.json)。旧版 130 ns 采样结果不能替代这里的 75 ns 时序。

## 参考开关

第一层检查保留原生 CM/POS/NEG 开关、关断采样管的寄生和实际 MIM 负载。以测试夹具预置底板电压，随后释放；测试参考开关接入后的误差曲线。顶板由测试源固定在 VCM，此层不是完整 CDAC 的 INL。

| 尺寸 / 角落 | 4 ns 最大非线性残差 | 5–15 ns 平均总误差最大值 | 5–15 ns 平均非线性残差最大值 |
|---|---:|---:|---:|
| [16 / SS](../output/reference_linearity_r16_ss_linearity.json) | 15.441 µV | 2.542 µV | 0.044 µV |
| [16 / TT](../output/reference_linearity_r16_tt_linearity.json) | 0.033 µV | <0.001 µV | <0.001 µV |
| [32 / SS](../output/reference_linearity_r32_ss_linearity.json) | 0.109 µV | <0.001 µV | <0.001 µV |
| [32 / TT](../output/reference_linearity_r32_tt_linearity.json) | <0.001 µV | <0.001 µV | <0.001 µV |
| [8 / SS](../output/reference_linearity_r8_ss_linearity.json) | 719.240 µV | 756.585 µV | 21.972 µV |
| [8 / TT](../output/reference_linearity_r8_tt_linearity.json) | 26.441 µV | 2.680 µV | 0.157 µV |

非线性残差只去除最佳一次项；总误差及其线性记忆项也保留。5–15 ns 为均匀平均的诊断窗口，不等同实际比较器的时间权重。低于 0.001 µV 的数值不作为已证明的物理精度。

第二层检查使用完整原生分裂 CDAC，采样开关保持关断，以虚地电荷表测量逐位参考切换。21 个基码提取线性位权，独立检查 40 个进位模式和 128 个固定 seed 随机模式；保留 2.5 ns 断开间隔及 1 Ω 控制驱动。分别比较 4/10/14/17 ns 的码型相关电荷误差。

| 完整 CDAC 参考测试 | 状态 |
|---|---|
| reference_code_r16_ss | 完成，待综合取舍 |
| reference_code_r32_ss | 完成，待综合取舍 |
| reference_code_r16_tt | 运行中 / 队列中 |

参考尺寸 8 的 SS 支路误差明显较大；尺寸 16 与 32 的最终取舍等待完整 CDAC 结果。虚地电荷测量是测试仪器，不能冒充实际比较器或完整 ADC SNDR。

## 工程位置

- 本地根目录：`E:/analog_Design/SAR16_2MSPS_Circuit`。
- 服务器工程：`$PROJECT_ROOT/TEST_CODEX/SAR16_2MSPS_Circuit`。
- 可编辑 OA 库：服务器工程下的 `virtuoso/sar16_2msps_circuit`；当前基线 `front_end_v5/schematic`。
- 本轮测试网表在 `analog/`，尺寸/分析程序在 `tools/`，完成数据在 `output/`。
- 原始 Spectre 数据：`/tmp/sim_work/TEST_CODEX/sar16_2msps_circuit/<测试名>/spectre/schematic/run`。
