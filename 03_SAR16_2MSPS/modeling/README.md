# 16-bit / 2 MSPS SAR：MATLAB + Simulink V2

V2 优化前台校准与冗余重构，保持 V1 的物理参数和 1 ns 时域引擎。当前主输出使用带量化保护的区间修正，保留旧加权结果作为冗余恢复基准。实际验证与边界见 [V2 结果](docs/04_v2_results.md) 和 [算法说明](docs/03_v2_algorithm.md)。

## 打开与运行

在 MATLAB R2022b 中运行项目根目录的 `run_demo.m`，或运行：

```matlab
run('startup_sar16.m');
P = sar16_config('target');
P.N = 8192; P.toneBin = 3687;   % 900.146484375 kHz
R = run_sar16(P,'v2/my_run','rapid-accelerator');
open_system('sar16_time_domain');
```

默认每极性 4096 次校准观测、每失调修调步骤 512 次观测。原生 Simulink 和 MATLAB 独立版本都逐时间步执行采样、20 次逐位比较、参考恢复、失调修调与权重校准；模型不导入预计算码流。Simulink Rapid Accelerator 编译本机模型，独立 MATLAB 版本使用同源 MEX。两条运行路径分别推进物理状态。

首轮编译及完整校准需要时间。`P.logMaxPoints` 只限制高时间分辨率模拟波形记录，全部转换码流和校准更新记录仍会保留。

长验证默认使用 Rapid Accelerator。四个 Scope 供较短的交互式 Normal/Accelerator 运行查看，保存的 `R.trace` 在 Rapid Accelerator 下仍包含物理节点波形。运行环境问题与处理过程见 [执行说明](docs/05_execution_notes.md)。

本轮 MATLAB/Simulink、代码生成、测试和代码分析均通过配置的官方 MathWorks MATLAB MCP 执行。未使用 shell MATLAB、COM 或 Python MATLAB Engine。

## 模型内容

- 1 ns 固定步长；130 ns 跟踪、20 ns 复位和 350 ns 逐位转换，共 500 ns。
- 双边分裂 CDAC、随机失配、桥与节点寄生、电压相关电荷、Ron(V)、有限采集、kT/C、驱动噪声、孔径抖动和采样注入。
- 有限 DAC 建立、参考储能与恢复、比较器积分/饱和/再生/失调/噪声/记忆，以及弱漏电和供电耦合。
- 仅使用数字比较字的校准：ABBA 极性顺序、48 位累加范围检查、Q16 系数、块均值重复性检查及失败标志。
- 无跨转换记忆的重构：当前比较字和已测权重决定输出，不依赖输入真值、历史输出、斜坡方向或排序。

## 保留的物理参数配置

| 配置 | 目的 | Ron 二次系数 |
|---|---|---:|
| `sar16_config('original')` | 原参数负对照，揭示连续输入采样失真 | 0.35 |
| `sar16_config('target')` | 明确标注的设计预算，尚需电路验证 | 0.001 |
| `sar16_config('ideal')` | 移除非理想以检验实现 | 0 |

V2 没有通过降低 Ron、噪声或时间常数获得改善。`target` 的小 Ron 非线性仍是尚未验证的电路假设，不是校准效果。`sar16_config('target',20261020)` 可生成另一个电容失配样本；`P.seed` 控制时域随机噪声。

## 复现验证

```matlab
startup_sar16;
verify_sar16_v2;                % tests, dynamic, faults, both-backend full static
plot_sar16_v2;                  % figures from the resulting records
```

完整验证包括全部比较字的数字误差界测试、所有冗余级双极性故障测试、带非理想因素的故障注入、开启噪声的前台校准与 FFT、MATLAB/Simulink 逐记录比较、时间步细化、全码域升序和降序扫描，以及敏感区的 1/64 LSB 加密。全套运行会持续较长时间。

单独运行和复用实测系数：

```matlab
R = run_sar16_matlab(P,'v2/my_matlab_run');
P.calEnable = false; P.loadCalibration = true;
P.loadedW = int64(R.frames(end,48:67));
P.loadedTrim = R.frames(end,20);
S = static_sar16_v2(fullfile(pwd,'results','v2','my_matlab_run.mat'),8,'matlab');
```

静态测试在开启噪声得到校准系数后关闭随机噪声，保留确定性非理想。有限网格上未观测到某码，不能直接证明该码零宽；结果报告会给出局部加密结论。端点 INL 的仿射拟合只用于分析，不反馈到输出重构。

## 记录格式

`R.frames` 的 67 列：第 1 列为转换完成时间；2–5 为名义码、**V2 主输出码**、严格区间回退码、无效区间标志；6–27 为 22 个物理/控制 trace 字段；28–47 为比较符号；48–67 为 Q16 整数权重。

原生全域静态扫描单独记录 5 列：转换时间、主输出、压缩的完整 20 位比较字、cal_done、cal_fail。`static_sar16_v2` 会逐字比较并保存 `S.packed_decisions` 和 `S.primary_codes`；加载的权重存于参数记录中，不必在每个输入点重复记录。静态斜坡使用该入口。

旧加权和无条件截断区间码分别保存在 `R.legacy_weighted_codes`、`R.clipped_codes`。指标中的 `corrected` 为 V2 主输出，`weighted` 为旧加权对照。

trace 顺序：输入、跟踪/保持节点、比较残差、DAC 状态、参考电压、preamp、latch、phase、bit、运行模式、valid、cal_done、cal_fail、正常转换计数、trim、校准目标、比较符号、参考 droop、权重更新脉冲、比较事件、采样时刻、累计随机亚稳态事件数。

phase=0/1/2/3/4/5 对应 reset/track/settle/integrate/regenerate/logic；模式=0/1/2 对应偏置校准/权重校准/正常转换。校准记录有 55 列：前 22 列 trace、20 个权重、12 个权重 SEM、质量有效标志。

## 文件索引

| 路径 | 内容 |
|---|---|
| `models/sar16_time_domain.slx` | 原生可编辑 Simulink 模型 |
| `matlab/sar16_step.m` | 每时间步的物理与控制引擎 |
| `matlab/sar16_cal_accept.m` | 数字观测校准 |
| `matlab/sar16_decode_robust.m` | V2 主重构 |
| `tests/` | 物理、校准、误差界与冗余测试 |
| `results/v2/` | 本轮实际运行的 MAT、JSON 和图 |
| `docs/03_v2_algorithm.md`、`docs/04_v2_results.md` | 算法、证据和适用范围 |
| `docs/00_review.md`、`docs/01_model_equations.md` | 原包审阅与物理方程 |
| `docs/02_results.md`、`results/` 下 V1 文件 | 历史结果，保留已暴露的问题 |

可选 `sar16_batch_mex.mexw64` 面向 Windows R2022b；源码和 `build_sar16_mex` 同时保留，重建需要 MATLAB Coder。Simulink 模型自身不调用这份 MEX。

原生运行会在项目 `build/` 下使用独立工作及缓存目录，避免已有仿真缓存遮蔽本轮生成文件。该目录不进入交付压缩包，重新运行时自动生成。

静态扫描通过是所测参数与输入的证据，不能外推为任意 PVT、失配或比较错误下的单调性定理。低 8 位仍为名义比例锚点，绝对增益仍未校准。PDK、PEX、PVT/Monte Carlo、晶体管噪声、真实自举开关、功耗和面积需要电路级验证。
