# 阶段0B：校准与冗余 MATLAB Monte Carlo

本报告验证**指定误差模型内的算法可行性**，不是整机晶体管级签核。所有MATLAB执行均通过配置的MathWorks MCP，项目目录为 `E:\analog_Design\SAR16_2MSPS_Circuit`。未调用MATLAB命令行、COM或Python Engine。

## 条件与方法

| 项目 | 设置和边界 |
|---|---|
| 样本 | 各方案100个失配样本；种子20261020＋样本号，同一组随机失配用于方案对照，不能把各方案相加称作400颗独立芯片。27°C，2 MSPS，差分±2.048 V。 |
| 动态 | 每样本4096点、bin=2028、fin=990234.375 Hz、−1.2 dBFS；1024个不同正弦相位重复4次，噪声独立。相干矩形DFT扣除DC/基波，剩余所有频点计入SNDR；配对无噪声记录采用相同权重、静态offset、时序和输入频率。 |
| MIM | PDK MIM2密度2 fF/µm²；局部失配σrel=0.00495/√面积，单元按独立面积聚合；全局电容σ=3.333%，即3σ约±10%；桥单独失配。未包含空间相关梯度、边缘系统误差或MIM电压系数。 |
| 寄生 | 高/低顶板名义180/60 fF，各自±20%均匀变化用于敏感性研究。该分布是分析假设，**不是PDK寄生良率分布**。 |
| 真实噪声依据 | 校准观察与“现有噪声”动态用既有电路提取的比较器15.2852901 µV rms、offset σ=510.448 µV，以及每颗芯片实际电容算出的差分kT/C。采用白高斯等效，未重现闪烁谱、相关性和非高斯尾部。 |
| 观察权限 | 校准函数只接收极性/trim控制和判决字；真实权重仅在模拟plant内生成及事后评估，未传入权重估计器。采用Q16权重和现有整数重构函数。 |
| 静态 | 先带噪声校准，再关噪声；递归求20次判决树的全部可达输入区间，合并实际输出码，计算65535个转移点。INL/DNL采用端点拟合，排除端码宽度；同时检查非单调和缺码。它不包含动态参考建立/记忆效应。 |
| 完整预算情景 | 前6/次6/末8次比较器噪声100/30/9 µV；输入/参考各3 µV rms；**逐样本随机**孔径抖动0.637143 ps rms；确定性3次谐波7.1 µV rms、5次谐波2.4 µV rms。参考τ=0.35 ns、驱动2 ns、先断后通2.5 ns、DAC窗口5/7.5 ns、积分5/12.5 ns。积分误差采用单极点波形的矩形积分，不代表已实现的新比较器或参考缓冲。 |

## 结果

“现有噪声”列仅包含比较器、kT/C及列出的静态误差；“完整预算”另含上述时序、随机抖动、输入/参考噪声和失真，二者不能混用。

| 100样本方案 | 现有噪声，归一化后SNDR最小/中位/最大 dB | 静态最大\|INL\| LSB | 所有样本DNL极值 LSB | 固定M/自适应校准通过 |
|---|---|---:|---:|---:|
| 高低段均采样，134.48 fF，原细trim | 94.203 / 94.527 / 94.845 | 0.2472 | −0.2589 / +0.2606 | 100/100、100/100 |
| 仅高段采样，134.48 fF，原细trim | 94.371 / 94.547 / 94.814 | 0.1615 | −0.2589 / +0.2440 | 100/100、100/100 |
| 仅高段，134.48 fF，6位粗归零、无trim抖动 | 94.125 / 94.406 / 94.731 | 0.1603 | −0.2444 / +0.2445 | 100/100、100/100 |
| **仅高段，150 fF，6位粗归零、无trim抖动** | **94.148 / 94.450 / 94.799** | **0.1599** | **−0.2539 / +0.2480** | **100/100、100/100** |

以上静态列使用固定M=4096校准。所有方案均无非单调/缺码；不进行任何offset归零的对照中，各有4/100因校准尾段饱和而失败。

| 完整预算、随机抖动已修正 | SNDR最小/中位/最大 dB | 均值 / 样本间标准差 dB | 前12次覆盖越界事件 |
|---|---|---|---:|
| 134.48 fF，固定M | 94.013 / 94.297 / 94.569 | 94.299 / 0.117 | 0 |
| 134.48 fF，自适应M | 94.055 / 94.295 / 94.672 | 94.293 / 0.121 | 同一判决记录为0 |
| 150 fF，固定M | 94.013 / 94.341 / 94.626 | 94.345 / 0.111 | 0 |
| **150 fF，自适应M** | **94.029 / 94.341 / 94.674** | **94.344 / 0.123** | **同一判决记录为0** |

**最差样本距94 dB仅约0.01–0.03 dB，不能称作充分裕量。** 更大的电容改善了kT/C，但有限记录下的最差SNDR不必单调改善。该结果支持继续验证此架构，不支持宣布全PVT达标。

| 推荐150 fF方案的分布 | 最小 | 中位 | 最大 |
|---|---:|---:|---:|
| kT/C噪声 µV rms | 7.029 | 7.296 | 7.601 |
| 固定M后最大\|INL\| LSB | 0.1386 | 0.1469 | 0.1599 |
| 自适应M后最大\|INL\| LSB | 0.1426 | 0.1700 | 0.2047 |
| 自适应每颗最小DNL LSB | −0.2684 | −0.2362 | −0.0819 |
| 自适应每颗最大DNL LSB | +0.2318 | +0.2342 | +0.2660 |
| 自适应校准总观察帧数 | 12672 | 12672 | 15744 |
| 自适应理想停机下限 ms（2 MSPS） | 6.336 | 6.336 | 7.872 |

自适应方案同样100/100无非单调/缺码。原134.48 fF方案的kT/C范围7.424–8.028 µV，超过7.7 µV分配的样本是提出150 fF候选的原因；若增加温区要求，还需重新确定电容。

## 冗余、估计精度与实现边界

| 问题 | 本次结论 |
|---|---|
| 冗余覆盖 | 按每颗芯片实际权重计算 `Ri=Σtail−Wi`。134.48 fF的前6/次6次最小裕量32.436 mV/0.9628 mV；用积分窗口的平均建立误差约17/0.53 mV，再加7.3σ模式噪声0.73/0.219 mV，仍在覆盖内。完整预算100×4096次转换未记录前12次越界；这不能推断10⁹次转换可靠性。后8次无正冗余。 |
| 平均次数 | ABBA使用2M次观察；σobs≈17.68 µV给出M≥401。实际按8帧分组估计SEM，并用近似95%方差不确定度上界≤0.625 µV作为停止条件；M从512倍增，实测为512或1024。该上界是近似检查，不是所有相关噪声下的严格置信保证。 |
| 归零与抖动 | 6位±4 mV粗归零，6×64=384次观察。校准时使用它避免尾段饱和；转换时不需要持续噪声trim。取消人为trim抖动后仍100/100收敛，但需在晶体管样本验证自然噪声足够打散量化偏置。 |
| 增益归一化 | 高段独立采样时，仅高段11个采样权重之和归一到2³¹。未经归一化的校准增益修正量在150 fF样本为约−890…+1184 ppm；这不是外部参考绝对精度。 |
| 配对噪声 | 保留相同权重/条件的带噪声、无噪声记录。二者输出码差rms约27 µV，含量化阈值跨越和相关性，不能直接称为27 µV模拟噪声。 |
| 校准时间 | 6.3–7.9 ms是每500 ns完成一次观察的下限；现有串行接口可能约12.7–15.7 ms，待实现验证。原M4096＋12级细trim至少104448帧，即52.224 ms；已有电路M64约1.536 ms的节拍外推默认配置约100 ms，不能混用两种时基。 |
| 未覆盖 | 开关非线性、C(V)、电压相关寄生、真实参考电流/多极点恢复、回踢、记忆、闪烁噪声、PVT相关噪声、再生尾分布、版图空间相关失配、外部驱动失真。当前静态/动态通过只对表中假设有效。 |

## 文件与复现

| 内容 | 文件 |
|---|---|
| 主脚本 | [stage0b_monte_carlo.m](../tools/stage0b_monte_carlo.m) |
| 高低段均采样原始对照 | [summary](../output/stage0b/architecture_mc_summary.json)、[逐样本结果](../output/stage0b/architecture_mc_results.json) |
| 高段独立采样原始对照 | [summary](../output/stage0b/high_bank_sampling_only/architecture_mc_summary.json)、[逐样本结果](../output/stage0b/high_bank_sampling_only/architecture_mc_results.json) |
| 134.48 fF随机抖动修正版 | [summary](../output/stage0b/high_bank_sampling_only/coarse_calibration_zero/timing_aware/random_jitter_revision/architecture_mc_summary.json)、[逐样本结果](../output/stage0b/high_bank_sampling_only/coarse_calibration_zero/timing_aware/random_jitter_revision/architecture_mc_results.json)、[MAT](../output/stage0b/high_bank_sampling_only/coarse_calibration_zero/timing_aware/random_jitter_revision/architecture_mc.mat) |
| **150 fF候选，最终结果** | [summary](../output/stage0b/high_bank_sampling_only/coarse_calibration_zero/timing_aware/random_jitter_revision/cap_150ff/architecture_mc_summary.json)、[逐样本结果](../output/stage0b/high_bank_sampling_only/coarse_calibration_zero/timing_aware/random_jitter_revision/cap_150ff/architecture_mc_results.json)、[MAT](../output/stage0b/high_bank_sampling_only/coarse_calibration_zero/timing_aware/random_jitter_revision/cap_150ff/architecture_mc.mat) |
| 辅助计算 | [architecture_numbers.json](../output/stage0b/architecture_numbers.json)、[Ron一阶诊断](../output/stage0b/ron_architecture_comparison.json) |

通过MATLAB MCP、`project_path`设为上述绝对项目目录运行：

```matlab
addpath('E:/analog_Design/SAR16_2MSPS_Circuit/tools');
R = stage0b_monte_carlo('E:/analog_Design/SAR16_2MSPS_Circuit',100,false,true,true,150);
```

完整结果已存在时脚本读取该结果；新输出位置用于新版本，未覆盖旧数据。初版完整预算情景曾把抖动写成固定相位偏移、且未加入剩余2.4 µV失真；本轮已修正并重跑。**只采用 `random_jitter_revision` 中的完整预算结果；原对照的现有噪声与静态指标仍有效。**
