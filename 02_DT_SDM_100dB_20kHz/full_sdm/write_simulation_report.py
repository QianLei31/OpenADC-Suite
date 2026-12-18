"""Publish observed results; do not infer SNDR from the short waveform."""
from pathlib import Path
import json,hashlib
R=Path(__file__).resolve().parent
folder=next((R/'results').glob('fast_extended_320_20000Hz_klu_t4_*'))
m=json.loads((folder/'metrics.json').read_text());fit=json.loads((folder/'state_update_fit.json').read_text())
loaded_path=next((R/'results').glob('fast_loaded_quantizer_thresholds_*/metrics.json'))
q=json.loads(loaded_path.read_text());stress_path=next((R/'results').glob('fast_bootstrap_terminal_stress_*/metrics.json'))
stress=json.loads(stress_path.read_text());cfg=json.loads((R/'config.json').read_text())
meta=json.loads((folder/'run_metadata.json').read_text());mapping=json.loads((R/'model_mapping.json').read_text())
assert meta['dut_sha256']==mapping['generated_sha256']
assert m['post_reset_clock_cycles']==320 and m['samples_after_discard']==256
rows='\n'.join(f"| {i+1} | {m['state_peak_V'][i]:.4f} V | {m['sampled_state_peak_V'][i]:.4f} V | {m['mean_CM_V'][i]:.4f} V |" for i in range(3))
fits='\n'.join(f"| {v['stage']} | {v['ideal_increment_coefficient']:.6f} | {v['fitted_increment_coefficient']:.6f} | {v['relative_error_percent']:+.2f}% |" for v in fit['results'])
bad=[v for v in q['points'] if not v['passed']]
example=q['points'][9]
report=f'''# SDM 本次晶体管仿真结果

**当前电路能在本次记录内闭环运行，但无源 SC 求和器与量化器的接口存在明确的阈值偏移，尚不能作为满足 100 dB 的设计验收。** 本次没有改动电路、偏置、器件尺寸或 PDK 参数。

## 完整闭环瞬态

- 电路：三阶 CIFF、3-bit、三个常规 telescopic cascode OTA；1240 个 MOS。
- 条件：SKY130 TT、27°C、VDD=1.8 V、VCM=0.9 V；fs=5.12 MHz。
- 输入：20 kHz，差分峰值 0.4 V。
- 时长：复位后 320 个时钟，即 62.5 µs，覆盖 1.25 个输入周期。
- 丢弃前 64 个时钟，留下 **256 个码**。下表与功耗数据对应保留段。
- 求解：KLU、4 线程、reltol=1e-4、最大步长 4 ns；用 stop/resume 输出进度，积分器状态连续保留。
- 本次完整瞬态实际耗时约 **{m['elapsed_s']/60:.1f} 分钟**。

| 级数 | 全瞬态差分峰值（含开关尖峰） | φ2 上升后 20 ns 采样峰值 | 时间加权平均共模 |
|---|---:|---:|---:|
{rows}

有效温度计码比例 {100*m['valid_thermometer_fraction']:.1f}%，温度计码单调比例 {100*m['monotonic_fraction']:.1f}%，二进制编码一致比例 {100*m['binary_consistency_fraction']:.1f}%；输出码范围 {m['code_range'][0]}–{m['code_range'][1]}。

VDD 端平均功耗 **{m['core_power_mW']:.3f} mW**，Vrefp/Vrefn 端合计 **{m['reference_power_mW']:.3f} mW**；不包括外部 VCM、输入驱动、主时钟和参考发生器自身功耗。输出码有效仅说明逻辑电平/编码正确，不代表模拟阈值正确。

![完整瞬态与粗频谱](results/{folder.name}/extended.png)

## 积分增量与名义系数存在偏差

对保留段末端采样状态做一阶回归，得到以下诊断值：

| 级数 | 名义增量系数 | 拟合增量系数 | 相对差异 |
|---|---:|---:|---:|
{fits}

回归仅用于检查实现与名义系数是否一致，忽略虚地节点记忆和细节寄生。偏差提示有限建立及开关寄生需纳入模型；它不直接等于 ADC 增益误差或 SNDR 损失。回归残差也不能当作输入噪声。

独立的 50 mV、单时钟电荷脉冲测试，三级单次增量分别约为名义值的 90.8%、79.1%、95.1%。该测试用 3/1/0.15 pF 固定输出负载近似后级，尤其第二级负载与实际分相切换负载不同，因此不应把 79.1% 当成完整电路第二级的系数。

## 量化器接口检查未通过

此前的独立比较器测试使用理想电压源驱动信号输入，不能覆盖无源求和节点的动态负载。本次将实际 MOS 开关电容求和器连接到比较器，测试名义阈值两侧 ±15 mV（指未除以 G 的求和量），**14 点中 {len(bad)} 点与名义量化器判码不一致**。

例如未缩放求和量为 **{example['unscaled_sum_V']:.6f} V** 时，名义输出应为码 {example['expected_code']}，实际为码 {example['binary_code']}。量化后求和节点共模约 **{example['sampled_sum_CM_V']:.4f} V**，低于设计的 0.9 V；差分幅度也发生衰减。这些是实际负载测试结果，尚未将共模变化、寄生衰减和比较器回踢的贡献完全分离。

测试台将三个上游积分器输出固定为零差分，只检查求和器与量化器的接口。该问题可能增加内部状态摆幅；本次尚未用修改前后的完整闭环对照来确认其全部影响。

进一步扫描第一个正阈值：折算到求和前，码 4→5 的名义边界是 **0.228571 V**；实际在 **0.28 V 时仍输出 4、0.30 V 时才输出 5**，所以边界落在 **0.28–0.30 V**，相对名义值偏高约 **22.5%–31.3%**。这是本次最明确的接口偏差；不能再把理想源直接驱动比较器的通过结果用于整个求和量化链路。

## 第三级摆幅和自举端电压

在较早的正半周，OTA3 建立后的差分输出达到约 0.53 V，不全是开关尖峰。独立 DC 扫描中，OTA3 在此处的局部增益约 47.11 dB，零输出附近为 48.57 dB，线性增益下降约 15%。这不直接给出整个 SDM 的失真数值。

自举开关独立端点测试：TT、VDD=1.8 V、输入1.1 V、时钟边沿0.5 ns，第三级 `XBOOTSTRAP_OFF_CLAMP` 的 VDS 峰值约 **1.986 V**。这是独立开关测试，尚非整个 SDM 内该管的应力结果。[SKY130 官方器件文档](https://skywater-pdk.readthedocs.io/en/main/rules/device-details.html) 列出的该 NMOS VDS 模型验证范围为 0–1.95 V；这处短尖峰需要复核，模型验证范围不能直接当作寿命结论。

## 为什么本次不报 100 dB SNDR

256 点记录的频率分辨率是 **20 kHz**，整个信号带宽只有一个正频率 FFT 格点，无法分离基波和带内噪声。图里的频谱只用于观察粗略频率分布，不是 SNDR 测量。

此外，普通 ngspice `.tran` 未包含器件内禀随机热噪声与闪烁噪声；也未加入电容失配。需要先修正/验证求和量化接口、回标实际积分器，再进行足够长的相干记录、数值精度收敛及采样噪声分析。

KLU 与原 Sparse 求解器的同一 32 周期测试中，输出码一致，采样状态最大差约 46 µV。此比较支持功能检查，不是 100 dB 数值精度验收。

日志保留了预设断点对应的 `simulation interrupted` 消息；第一断点另出现一次迭代相关文本。后续已持续运行到目标终点，时间轴连续。ngspice 的错误消息机制会优先输出遗留 `errMsg`，源码核对记录在 `solver_reference/`；仍保留完整原始日志供复核，没有据此声称高精度收敛通过。

## 数据与复现

- [原始数据、测试台、DUT 快照](results/{folder.name}/)
- [完整瞬态指标](results/{folder.name}/metrics.json)
- [积分系数回归](results/{folder.name}/state_update_fit.json)
- [带求和器的量化阈值测试]({loaded_path.relative_to(R).as_posix()})
- [自举开关端电压测试]({stress_path.relative_to(R).as_posix()})
- [OTA DC 摆幅检查](results/ota_dc_swing.json)

```powershell
D:\\software\\python.exe run_extended.py --cycles 320 --fin 20000 --threads 4 --chunk 32
D:\\software\\python.exe check_loaded_quantizer.py
D:\\software\\python.exe check_integrator_steps.py
D:\\software\\python.exe check_bootstrap_stress.py
D:\\software\\python.exe check_ota_swing.py
```

设计网表 SHA256：`{cfg['netlist_sha256']}`。
'''
(R/'SIMULATION_REPORT.md').write_text(report,encoding='utf-8')
print(R/'SIMULATION_REPORT.md')
