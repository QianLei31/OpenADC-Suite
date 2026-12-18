# SAR16 / 2 MSPS 模拟电路与 RTL 闭环

历史电路基线：`sar16_2msps_circuit/front_end_v5/schematic`。该版本及其数据属于旧规格，不能作为当前±5 V差分/90 dB规格的达标证据。

**当前阶段：按新规格重做阶段0/0B，等待v2选型确认，冻结电路单元新建/修改。** 当前交付：[新预算v2](docs/STAGE0_BUDGET_v2.md)、[架构选型v2与用户决定单](docs/ARCHITECTURE_SELECTION_v2.md)、[校准与冗余Monte Carlo v2](docs/STAGE0B_MONTE_CARLO_v2.md)。以下v5电路及v1资料均保留为历史；旧规格仿真可结束归档，自动性能分析已停用。

最新模拟结果与试验方案取舍见 [模拟验证记录](docs/ANALOG_VALIDATION.md)。`front_end_v6` 是保留的跨导加倍试验版本，尚未替代 v5。

逐位 SAR / 模拟前端 / RTL 校准的结构和首轮联调见 [闭环验证记录](docs/CLOSED_LOOP_STATUS.md)。首版 `front_end_v3` 的数据冻结保留，不能替代新版闭环测试。

详细实现、验证结果、限制和工程路径见 [实施记录](docs/IMPLEMENTATION_STATUS.md)。

主要入口：

- [当前 OA 原生网表](output/front_end_v5_oa_netlist.scs)
- [v5 与 v6 试验版 OA 备份](output/sar16_oa_front_end_v5_v6_20261020.tar.gz)
- [逐位 SAR RTL](rtl/sar16_sequencer.v)、[联调顶层](rtl/sar16_adc_core.v)
- [校准 RTL](rtl/sar16_calibrator.v)、[重构 RTL](rtl/sar16_reconstruct.v)
- [长记录自动结果](docs/RUNNING_VALIDATION_RESULTS.md)、[完成证据索引](output/analog_validation_manifest.json)

早期原理图、综合与门级结果保存在[首版实施记录](docs/IMPLEMENTATION_STATUS.md)中。

旧规格逐位SAR与实体PDK前端的联调记录仅供历史追溯。当前v2处于预算、架构选型和行为模型验证阶段，尚未证明±5 V差分输入下的晶体管级整机达到近Nyquist、含噪声90 dB SNDR。
