function report_sar16_results
% Regenerate the historical v1 report; use report_sar16_v2 for current results.
root=fileparts(fileparts(mfilename('fullpath')));
names={'target_M4096_100k_8192','target_M4096_900k_8192','original_M256_900k_8192','simulink_M256_900k_4096','demo_target'};
labels={'MATLAB target 100 kHz','MATLAB target 900 kHz','MATLAB original Ron 900 kHz','Simulink target M256','Simulink target M64'};
fid=fopen(fullfile(root,'docs','02_results.md'),'w','n','UTF-8'); cleanup=onCleanup(@()fclose(fid));
fprintf(fid,'# V1 历史结果与未通过项\n\nV2 结果见 [04_v2_results.md](04_v2_results.md)。\n\n');
fprintf(fid,'以下数据来自工程中的 MAT/JSON 文件。所有 MATLAB/Simulink 执行通过官方 MathWorks MCP；版本为 MATLAB R2022b。仅验证当前失配样本与列出的参数，没有用单芯片结果推断 PVT/Monte Carlo 良率。\n\n');
fprintf(fid,'## 动态结果\n\n| 案例 | N | 加权 SNDR / dB | SFDR / dBc | 加权 ENOB | 截断区间 SNDR / dB |\n|---|---:|---:|---:|---:|---:|\n');
for k=1:numel(names)
    A=load(fullfile(root,'results',[names{k} '.mat']),'R'); R=A.R; m=R.metrics.weighted;
    clipped='未记录'; if isfield(R.metrics,'clipped_interval'), clipped=sprintf('%.3f',R.metrics.clipped_interval.SNDR_dB); end
    fprintf(fid,'| %s | %d | %.3f | %.3f | %.3f | %s |\n',labels{k},R.parameters.N,m.SNDR_dB,m.SFDR_dBc,m.ENOB,clipped);
end
fprintf(fid,'\n输入约 −1 dBFS；FFT 使用最终 16-bit 整数码和完整 1 MHz 带宽。100/900 kHz 长记录的 coherent 频率分别为 99.853515625/900.146484375 kHz。未校准参考列只替换权重，仍使用已经执行的模拟失调修调。\n\n');
fprintf(fid,'`target` 需要 Ron 二次系数 0.001 的设计假设。`original` 的 0.35 在 900 kHz 下只有约 52 dB，清楚说明片上电容权重校准不能修复这个采样跟踪非线性。\n\n');
fprintf(fid,'截断区间的长记录数值由保存的实际比较字重构，不重新拟合理想输入；同一算法也在 Simulink 内执行，并通过原生模型与 MATLAB 的逐码对照。M256 的主模拟记录早于额外截断对照日志添加，其表中空值不代表失败。\n\n');
fprintf(fid,'## 全码域静态检查\n\n');
A=load(fullfile(root,'results','static_full_range.mat'),'S'); S=A.S;
fprintf(fid,'同一个 1 ns 时域引擎执行 %d 次台阶输入；每台阶保持 500 ns，网格为 0.125 LSB。先加载带噪声 M4096 前台校准得到的系数，再关闭随机噪声和随机亚稳态选择。模拟状态持续推进。\n\n',S.samples);
fprintf(fid,'| 解码 | 反向跳变数 | 最大回退 / LSB | 网格未观测码 | 常规 DNL / LSB | 端点 INL 峰值 / LSB |\n|---|---:|---:|---:|---|---|\n');
fields={'weighted','interval','clipped_interval'}; labels2={'加权','严格区间＋显式回退','截断区间对照'};
for k=1:3
    m=S.(fields{k}).summary;
    if m.nonmonotonic_steps>0, dnl='因非单调，不报告'; inl='因非单调，不报告';
    else, dnl=sprintf('[%.3f, %.3f]',m.DNL_min_LSB,m.DNL_max_LSB); inl=sprintf('%.3f',m.INL_peak_LSB); end
    fprintf(fid,'| %s | %d | %d | %d | %s | %s |\n',labels2{k},m.nonmonotonic_steps,m.max_backward_LSB,m.unobserved_interior_codes_at_grid,dnl,inl);
end
m=S.clipped_interval.summary;
fprintf(fid,'\n截断区间在该扫描中单调、全部码被观测；端点仿射增益误差为 %.1f ppm，等效零点偏移为 %.3f µV。此增益没有被片上比值校准消除。DNL/INL 有约 0.125 LSB 网格量化的不确定度，不能将有限网格上的未观测码直接等同于物理零宽码。\n\n',m.gain_error_ppm,m.offset_equivalent_V*1e6);
fprintf(fid,'**不能将不同解码器的优点合并。** 加权路径的冗余纠错测试通过，但静态仍有反向跳变；截断区间的静态更好，却会把早期错误比较变成不可撤回边界。一次位 6 的 −10 mV 注入（仍在约 32 mV 冗余裕量内）可由加权输出恢复，截断区间则产生几十 LSB 误差。这项取舍被保留为明确的设计问题。\n\n');
fprintf(fid,'## 数值、时序与接口验证\n\n');
A=load(fullfile(root,'results','verification.mat'),'checks'); c=A.checks;
fprintf(fid,'- 独立 MATLAB 测试：%d 通过、%d 失败。覆盖计时、连续采样解析解、非线性步长细化、两极点 ODE、逐电容电荷守恒、校准符号与固定点、冗余故障注入。\n',c.unit_tests_passed,c.unit_tests_failed);
fprintf(fid,'- 含前台校准的 1024 码对照中，MATLAB 与 Simulink 的完整记录最大差为 %.0f；截断解码额外通道也逐码一致。\n',c.Simulink_MATLAB_max_record_difference);
fprintf(fid,'- 4096 码原生 Simulink 运行完成校准，500 ns 周期最大数值误差 %.3g s。\n',c.Simulink_period_error_s);
fprintf(fid,'- 固定已测系数、关闭随机噪声后，1→0.5 ns 的采样节点最大差 %.3g V；0.5→0.25 ns 为 %.3g V，后两者 4096 个输出码全部一致。\n',c.dt_1_to_half_sample_difference_V,c.dt_half_to_quarter_sample_difference_V);
fprintf(fid,'- 校准数字函数没有物理电容/真实权重/模拟残差参数。MEX 使用同一时域内核，修改物理源文件后会检测并重新生成，防止误用旧二进制。\n\n');
fprintf(fid,'## 图与下一步\n\n');
fprintf(fid,'[Simulink 模型](../results/figures/simulink_model.png) · [节点时域](../results/figures/time_domain.png) · [动态对比](../results/figures/dynamic_comparison.png) · [校准轨迹](../results/figures/calibration.png) · [静态对比](../results/figures/static_decoder_comparison.png)\n\n');
fprintf(fid,'下一步先用开关电路确认高频输入下的 Ron(V) 预算，再验证低位权重误差、非线性与比较器判决边界。需要明确优先的静态/冗余指标并实现对应重构策略。之后再做 PDK/PVT/Monte Carlo/PEX、数字硬件时序及功耗面积；这些尚未由本工程完成。\n');
end
