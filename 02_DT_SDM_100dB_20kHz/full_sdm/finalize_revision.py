"""Publish only the candidate that passes interface, timing and full-loop checks."""
from pathlib import Path
import argparse,json,hashlib,shutil
ROOT=Path(__file__).resolve().parent
BASE=ROOT/'results/fast_extended_320_20000Hz_klu_t4_c2be52c516'
def read(p):return json.loads(p.read_text())
def gather(design):
    cfg=read(design/'config.json');mapping=read(design/'model_mapping.json')
    assert hashlib.sha256((design/'sdm3.spi').read_bytes()).hexdigest()==cfg['netlist_sha256']==mapping['source_sha256']
    assert hashlib.sha256((design/'sdm3_fast.spi').read_bytes()).hexdigest()==mapping['generated_sha256']
    valid=[]
    for p in (design/'results').glob('fast_extended_320_20000Hz_klu_t4_*/metrics.json'):
        meta=read(p.parent/'run_metadata.json')
        if meta['dut_sha256']==mapping['generated_sha256'] and meta['ngspice_returncode']==0:valid.append(p.parent)
    assert valid,'A completed 320-clock regression is required.'
    folder=max(valid,key=lambda p:(p/'metrics.json').stat().st_mtime)
    m=read(folder/'metrics.json');fit=read(folder/'state_update_fit.json')
    assert m['post_reset_clock_cycles']==320 and m['samples_after_discard']==256
    assert all(m[k]==1 for k in ['valid_thermometer_fraction','monotonic_fraction','binary_consistency_fraction'])
    assert m['dac_setup_violations']==0 and m['dac_setup_checks']==256 and not m['phase_overlap']
    assert m['state_peak_V'][2]<.45,'Third state exceeds the provisional 0.45V differential design envelope.'
    assert max(abs(x['relative_error_percent']) for x in fit['results'])<2,'Integrator coefficient compensation needs further work.'
    corners={}
    for p in sorted((design/'results').glob('fast_loaded_quantizer_toggle_*/metrics.json'),key=lambda p:p.stat().st_mtime):
        item=read(p);meta=read(p.parent/'run_metadata.json')
        if meta['dut_sha256']==mapping['generated_sha256']:
            corners[item['corner']]={'folder':str(p.parent),'metrics':item}
    assert set(corners)=={'tt','ss','ff','sf','fs'}
    assert all(v['metrics']['all_passed'] and v['metrics']['changes_every_clock'] and not v['metrics']['phase_overlap'] for v in corners.values())
    fine_path=next((design/'results').glob('fast_loaded_quantizer_first_threshold_fine_*/metrics.json'))
    fine=read(fine_path);bracket=fine['first_positive_threshold_bracket_V']
    assert bracket[0] is not None and bracket[1] is not None and bracket[1]-bracket[0]<=.0041
    stress_path=next((design/'results').glob('fast_bootstrap_terminal_stress_*/metrics.json'))
    stress=read(stress_path);assert stress['worst_by_terminal']['VDS']['max_abs_V']<1.95
    eq=read(design/'results/quantizer_model_equivalence.json');assert eq['passed']
    phase=read(design/'phase_comparison.json');assert phase['complete_after_record'] and not phase['after']['overlap']
    assert phase['after']['mean_integration_high_ns']>=phase['before']['mean_integration_high_ns']-.3
    before=read(BASE/'metrics.json');beforefit=read(BASE/'comparison_state_fit.json')
    return {'status':'Interface and timing corrections verified; complete 320-clock functional regression passed. 100dB SNDR NOT verified.',
      'source_sha256':cfg['netlist_sha256'],'compiled_sha256':mapping['generated_sha256'],
      'design_directory':str(design),'full_run_directory':str(folder),'config':cfg,
      'before':before,'after':m,'before_coefficients':beforefit,'after_coefficients':fit,
      'dynamic_interface_corners':corners,'threshold_scan':{'folder':str(fine_path.parent),'metrics':fine},
      'bootstrap_stress':{'folder':str(stress_path.parent),'metrics':stress},'model_equivalence':eq,
      'phase_comparison':phase,
      'remaining':['long-record SNDR and numerical convergence','sampled intrinsic noise','mismatch/Monte Carlo','whole-converter PVT','layout/extraction and reliability signoff']}

def report(s):
    b=s['before'];a=s['after'];cfg=s['config'];folder=Path(s['full_run_directory'])
    table='\n'.join(f"| 积分器 {i+1} 增量系数 | {s['before_coefficients']['results'][i]['fitted_increment_coefficient']:.6f} | {s['after_coefficients']['results'][i]['fitted_increment_coefficient']:.6f} | {cfg['integrator_coefficients'][i]:.6f} |" for i in range(3))
    corners='\n'.join(f"| {k.upper()} | {v['metrics']['vdd_V']:.2f} V | {v['metrics']['temperature_C']:g} °C | {len(v['metrics']['points'])}/{len(v['metrics']['points'])} | 无 |" for k,v in s['dynamic_interface_corners'].items())
    lo,hi=s['threshold_scan']['metrics']['first_positive_threshold_bracket_V']
    return f'''# SDM 接口、时序与积分配比修正

已修改实际晶体管电路，并用同样的 20 kHz、0.4 V 差分峰值输入完成 320 周期回归。修改前的量化接口阈值偏移已明显减小；最终版本还通过逐时钟切换输入的判决时序检查。**这不等于已验证 100 dB SNDR。**

## 修改内容

| 项目 | 修改前 | 修改后 |
|---|---|---|
| 比较器输入/参考对 W/L | 8/0.18 µm | 1/0.18 µm |
| 比较器再生和预充电管 W | 8 µm | 1 µm |
| 比较器尾管 W/L | 1/0.5 µm | 0.5/1.333333 µm |
| 比较器每输出附加 MIM 电容 | 100 fF | 12.5 fF |
| 求和节点 VCM 复位 TG，N/P 宽度 | 16/32 µm | 4/8 µm |
| 每侧积分反馈 Ci1 | 40 pF | {cfg['integrator_capacitances_pF']['Ci'][0]:.6g} pF |
| 每侧积分反馈 Ci2 | 1.042693 pF | {cfg['integrator_capacitances_pF']['Ci'][1]:.6g} pF |
| 每侧积分反馈 Ci3 | 0.996076 pF | {cfg['integrator_capacitances_pF']['Ci'][2]:.6g} pF |
| 第二相时序 | 原直接缓冲输出 | 增加 60 kΩ / 100 fF 及 CMOS 缓冲延迟，整体后移 |
| 后两级自举 OFF_CLAMP 宽度 | 1 / 0.5 µm | 2 / 1 µm |

减小比较器及求和节点开关负载，用于减轻电荷回踢及共模扰动；尾管配比和第二相延迟同时保证每拍新判决能进入反馈 DAC。第二相并非只延迟上升沿，实际脉宽和非重叠通过波形检查。

反馈 Ci 的调整补偿有限建立引起的有效增量偏差。Cs 仍为每侧 20/2/0.5 pF，OTA 晶体管及参考电流 **35/3/1.5 µA 均未增加**。这是名义电容配比调整，不是理想增益源或软件修改输出码。

## 同条件完整闭环对比

条件：SKY130 TT、1.8 V、27°C、fs=5.12 MHz；复位后 320 周期。丢弃前 64 周期后统计 256 个输出码。

| 项目 | 修改前 | 修改后 | 名义目标 |
|---|---:|---:|---:|
{table}
| 第三级差分峰值，含开关尖峰 | {b['state_peak_V'][2]:.4f} V | {a['state_peak_V'][2]:.4f} V | 暂定 <0.45 V |
| VDD 端平均功耗 | {b['core_power_mW']:.4f} mW | {a['core_power_mW']:.4f} mW | — |
| Vrefp/Vrefn 端功耗 | {b['reference_power_mW']:.4f} mW | {a['reference_power_mW']:.4f} mW | — |

增量系数是相同采样约定下的诊断性回归，采样点位于实际 φ1 下降沿前 0.5 ns；不是独立的 SNDR 或稳定性指标。功耗不含外部 VCM、输入驱动、主时钟和参考发生器本身。

修改后 256/256 个保留码的电平、温度计码单调性和二进制编码均正确。额外在 **φ2 前 0.5 ns** 检查 DWA 反馈输出，并与 φ2 后的最终量化码比较：**{a['dac_setup_checks']} 次检查，{a['dac_setup_violations']} 次违反**。完整记录未发现 φ1/φ2 重叠。

波形测得，量化时钟至积分启动的间隔由 {s['phase_comparison']['before']['mean_quantize_to_integrate_ns']:.2f} ns 增至 {s['phase_comparison']['after']['mean_quantize_to_integrate_ns']:.2f} ns；积分高电平脉宽由 {s['phase_comparison']['before']['mean_integration_high_ns']:.2f} ns 变为 {s['phase_comparison']['after']['mean_integration_high_ns']:.2f} ns，没有缩短积分建立时间。

![修改前后对比](revision_comparison.png)

## 接入实际 SC 求和器后的量化检查

修改前 4→5 阈值位于 0.28–0.30 V；修改后细扫得到 **{lo:.3f}–{hi:.3f} V**，名义值为 **0.228571 V**，以上均折算到无源求和前。

除了保持输入数周期的阈值检查，还在每一个时钟切换输入符号与码值，以避免锁存器保持旧码导致时序检查误判。以下检查覆盖七个边界两侧，重复两轮，并要求新码在积分前已经有效：

| 工艺角 | 电源 | 温度 | 逐周期判决通过 | 两相重叠 |
|---|---:|---:|---:|---|
{corners}

这是求和、量化和时钟接口的角点检查，不是整个 SDM 的 PVT/SNDR 验收。缩小的比较器仍需进一步检查失配和随机噪声。

## 自举与模型检查

在同一独立自举端点测试（TT、0.7/0.9/1.1 V 输入、0.5 ns 时钟边沿）中，所监测最大 |VDS| 从约 1.986 V 降至 **{s['bootstrap_stress']['metrics']['worst_by_terminal']['VDS']['max_abs_V']:.3f} V**。该测试不代替全电路、全工艺角的可靠性验收。

最终比较器尺寸下，原始 PDK 层次网表与共享 BSIM 模型卡版本的输出码一致，求和节点最大差异为 **{s['model_equivalence']['max_sum_node_difference_V']:.3g} V**。PDK 本身没有修改，共享模型版本仍不能用于 Monte Carlo。

## 保留的验证边界

本次保留 256 点，频率分辨率 20 kHz，不能据此计算 20 kHz 带内 SNDR。普通 `.tran` 未包含器件内禀随机热噪声/闪烁噪声，也没有电容与 MOS 失配。长记录 FFT、数值收敛、采样噪声、失配和版图寄生仍需完成。

## 文件

- 当前网表：[sdm3.spi](sdm3.spi)；完整参数：[config.json](config.json)。
- 电路图：[sdm3.drawio](sdm3.drawio)。
- 验证汇总：[VERIFICATION.json](VERIFICATION.json)。
- 修改前版本：[revisions/before_interface_fix](revisions/before_interface_fix/)。
- 最终回归原始数据：[{folder.name}]({folder.relative_to(ROOT).as_posix()}/)。
- 全部单位测试数据：[{s['design_directory']}]({Path(s['design_directory']).relative_to(ROOT).as_posix()}/results/)。

设计网表 SHA256：`{s['source_sha256']}`。
'''

def readme(s):
    cfg=s['config'];cs=cfg['integrator_capacitances_pF']['Cs'];ci=cfg['integrator_capacitances_pF']['Ci']
    rows='\n'.join(f'| {i+1} | {cs[i]:g} | {ci[i]:.6g} | {cs[i]/ci[i]:.6g} | {cfg["integrator_coefficients"][i]:.6g} |' for i in range(3))
    return f'''# SKY130 常规 OTA 三阶、3-bit SDM

当前版本已修正无源求和/量化器接口、每拍判决时序、积分反馈电容配比及后两级自举关断钳位，并完成 320 周期全晶体管功能回归。**100 dB SNDR 仍是未完成验证的目标。**

[修改与回归报告](REVISION_REPORT.md) · [修改前诊断](revisions/before_interface_fix/SIMULATION_REPORT.md) · [验证清单](VERIFICATION.json)

## 当前电路

`sdm3.spi` 为权威层次网表，包含三个全差分 telescopic-cascode OTA 及 CMFB、三级 SC 积分器、六路自举采样开关、无源 SC 前馈求和、7 个动态比较器与锁存/编码、7 单元反馈 DAC、DWA 以及 CMOS 相位逻辑。

有源模块均由 SKY130 MOS 实现；电容为 PDK MIM 模型。32 个原有电阻及新增相位延迟电阻仍为线性 SPICE 电阻。供电、VCM、参考电压、电流、输入、主时钟和复位为外部端口。参考发生器、数字抽取滤波器、版图/寄生提取没有包含。

- `sdm3.spi`：当前可仿真电路。
- `sdm3_fast.spi`：共享重复 BSIM 模型卡的等效仿真版本，只用于确定性工艺角，不能用于失配 Monte Carlo。
- `config.json`：当前参数及网表哈希。
- `sdm3.drawio`：总连接、积分器连接与 OTA 信号支路三页图；不是 Virtuoso 可直接导入的原理图。
- `devices.csv`：展开器件的 D/G/S/B 连接表及 W/L。
- `ACTIVE_REVISION.json`：当前版本对应的完整仿真数据位置。

## 参数

VDD=1.8 V，VCM=0.9 V，Vrefp/Vrefn=1.3/0.5 V；fs=5.12 MHz，OSR=128，目标信号带宽20 kHz，测试差分峰值0.4 V。反馈 DAC 的八个差分电平为 `(2*k-7)*0.8/7 V`。

| 积分器 | 每侧 Cs / pF | 每侧 Ci / pF | 物理 Cs/Ci | 采样增量目标 |
|---|---:|---:|---:|---:|
{rows}

物理电容比例略高于采样增量目标，用于补偿 TT 下有限建立造成的增量损失。实际结果见回归报告；这不能替代全电路工艺角检查。

三个 OTA 保持原晶体管尺寸和35/3/1.5 µA参考电流。OTA1仍是对称 NMOS 输入的普通 telescopic cascode，W/L=979.2/6 µm输入对，独立 CMFB。独立17 pF负载下原有约12.8 MHz单位增益频率与0.324 mW静态功耗的条件没有改变；完整 SC 闭环负载与该独立测试不同。

前馈权重为 `1, 2.660861, 0.773365, 0.335838`，每侧总求和电容2 pF。比较器输入/参考对W/L=1/0.18 µm，尾管W/L=0.5/1.333333 µm，每输出附加电容12.5 fF。第二相经60 kΩ/100 fF及CMOS缓冲后移，判决时间增加；实际相位和脉宽以仿真为准。

## 复现

在本目录执行：

```powershell
D:\\software\\python.exe build_sdm.py
if ($LASTEXITCODE -ne 0) {{ throw 'build failed' }}
D:\\software\\python.exe compile_models.py
if ($LASTEXITCODE -ne 0) {{ throw 'model compilation failed' }}
D:\\software\\python.exe inspect_netlist.py
D:\\software\\python.exe check_loaded_quantizer.py --toggle --threads 2
D:\\software\\python.exe run_extended.py --cycles 320 --fin 20000 --threads 4 --chunk 32
```

ngspice位于 `../ota/tools/Spice64/bin/ngspice_con.exe`，PDK位于 `E:/Qoder_proj/sky130_pdk/sky130/continuous/sky130.lib.spice`。设置环境变量 `SDM_DESIGN_DIR` 可测试独立候选目录。每个仿真目录保留不可变DUT快照、测试台、日志及原始数据；不要将不同哈希版本混用。

`run_extended.py` 的 stop/resume 保留电路状态，断点用于保存进度。320周期回归仍需数十分钟。其256点保留段的频率分辨率20 kHz，无法给出带内SNDR。

## 未完成的验收

普通 `.tran` 不含器件内禀随机热噪声和闪烁噪声。本次未完成长记录SNDR、采样噪声、失配、整个SDM的PVT、版图寄生及可靠性验证。原有第一级噪声预算余量仍较小；不能把本次功能修正当作100 dB已达标。

## 来源

OTA和自举电路以本地 Analog Design Bench 参考电路为基础，来源见 `provenance.json`。相关参考内容及派生内容遵循原仓库 **CC BY-NC 4.0**，文本见 `REFERENCE_LICENSE.txt`、`CC-BY-NC-4.0.txt`；PDK原许可不变。
'''

def main():
    p=argparse.ArgumentParser();p.add_argument('design_dir',type=Path);p.add_argument('--publish',action='store_true');a=p.parse_args()
    design=a.design_dir.resolve();s=gather(design)
    (design/'verification_summary.json').write_text(json.dumps(s,indent=2))
    (ROOT/'REVISION_REPORT.md').write_text(report(s),encoding='utf-8')
    if a.publish:
        for name in ['sdm3.spi','sdm3_fast.spi','config.json','model_mapping.json','provenance.json','sdm3.drawio','sdm3.png','integrator.png','ota_core.png']:
            src=design/name
            if src.exists():shutil.copyfile(src,ROOT/name)
        cfg=read(ROOT/'config.json');cfg['status']=s['status'];(ROOT/'config.json').write_text(json.dumps(cfg,indent=2))
        (ROOT/'VERIFICATION.json').write_text(json.dumps(s,indent=2))
        (ROOT/'ACTIVE_REVISION.json').write_text(json.dumps({'design_directory':str(design),'source_sha256':s['source_sha256'],'full_run_directory':s['full_run_directory']},indent=2))
        (ROOT/'README.md').write_text(readme(s),encoding='utf-8')
    print(json.dumps({'published':a.publish,'threshold':s['threshold_scan']['metrics']['first_positive_threshold_bracket_V'],
        'after':s['after'],'coefficients':s['after_coefficients']['results']},indent=2))
if __name__=='__main__':main()
