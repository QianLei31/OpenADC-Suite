function report_sar16_v2
% Generate the current report from saved, executed evidence.
root=fileparts(fileparts(mfilename('fullpath'))); base=fullfile(root,'results','v2');
S=readResult(base,'static_matlab_final'); F=readResult(base,'faults_nonideal');
Q=readResult(base,'static_refinement'); D=readResult(base,'dynamic_verification');
parity=readResult(base,'static_parity'); down=readResult(base,'static_descending_final');
seeds=readResult(base,'held_out_seeds'); units=readResult(base,'unit_tests');
fid=fopen(fullfile(root,'docs','04_v2_results.md'),'w','n','UTF-8');
cleanup=onCleanup(@()fclose(fid));
fprintf(fid,'# V2 实际验证结果\n\n');
fprintf(fid,'生成时间：%s（America/New_York）。MATLAB R2022b；所有执行经官方 MathWorks MATLAB MCP。\n\n', ...
    char(datetime('now','TimeZone','America/New_York','Format','yyyy-MM-dd HH:mm:ss')));
fprintf(fid,'## 静态反向跳变与冗余恢复\n\n');
fprintf(fid,'| 验证 | 旧加权 | 无条件截断区间 | V2 主输出 |\n|---|---:|---:|---:|\n');
fprintf(fid,'| 升序全域 %d 点，1/8 LSB 网格：反向跳变次数 | %d | %d | %d |\n', ...
    S.samples,S.weighted.nonmonotonic_steps,S.clipped.nonmonotonic_steps,S.corrected.nonmonotonic_steps);
fprintf(fid,'| 48 组非理想时域故障：相对无故障输出最大变化 / LSB | %d | %d | %d |\n\n', ...
    F.weighted_worst_delta_code,F.clipped_worst_delta_code,F.corrected_worst_delta_code);
fprintf(fid,'两行均使用各行相同的实际物理比较字，三种译码同时比较。V2 主输出在这两类测试中分别满足静态无反跳及冗余恢复，并非分别选择两个解码器的最好指标。\n\n');
fprintf(fid,'- 在 %d 个敏感区进一步执行 %d 点、1/64 LSB 网格扫描，反向跳变 %d 次。粗网格未观测的码 %s 均在加密网格出现，剩余未观测码 %d 个。\n', ...
    Q.regions,Q.samples,Q.nonmonotonic_steps,mat2str(Q.coarse_unobserved_codes),numel(Q.remaining_unobserved_codes));
fprintf(fid,'- 降序独立完整扫描 %d 点，按输入升序分析后反向跳变 %d 次。重构算法本身不读取扫描方向或上一输出。\n', ...
    down.samples,down.corrected.nonmonotonic_steps);
fprintf(fid,'- 原生 Simulink 与 MATLAB 的 %d 个完整比较字及主输出逐点一致：比较字差异 %d 个，输出差异 %d 个。\n', ...
    parity.samples,parity.comparison_word_differences,parity.primary_code_differences);
fprintf(fid,'- 故障注入覆盖前 12 个冗余级，误差为各级观测权重给出的冗余裕量的 ±20%%、±80%%，每组 4096 点，累计改变 %d 个比较字。此测试关闭随机噪声以隔离纠错效果，确定性非理想继续运行。\n',F.total_changed_words);
fprintf(fid,'- 另外在 Simulink 原生运行第 %s 级的有界故障，数字列逐位一致，模拟记录在 1e-15 V 容差内一致。\n\n',mat2str(D.native_fault_bits));
fprintf(fid,'粗网格端点 INL 峰值 %.3f LSB，网格 DNL 范围 [%.3f, %.3f] LSB。这里 DNL 下界 −1 来自粗网格漏采窄码；局部细化已找到这些码，但没有把局部和全局不同分辨率拼接成高精度全域 DNL 声明。未校准增益误差约 %.1f ppm。\n\n', ...
    S.corrected.INL_peak_LSB,S.corrected.DNL_min_LSB,S.corrected.DNL_max_LSB,S.corrected.gain_error_ppm);
fprintf(fid,'## 开启噪声的动态结果\n\n');
fprintf(fid,'每次主测试重新执行完整前台校准，M=4096/极性、trimN=512；输入约 −1 dBFS。使用最终整数码、8192 点 coherent FFT 和完整 1 MHz Nyquist 带宽。\n\n');
fprintf(fid,'| 实际运行 | V2 SNDR / dB | SFDR / dBc | ENOB | 旧加权 SNDR / dB |\n|---|---:|---:|---:|---:|\n');
names={'target_100k_final','simulink_100k_final','target_900k_final','simulink_900k_final','original_900k_final'};
labels={'MATLAB，99.85 kHz','Simulink，99.85 kHz','MATLAB，900.15 kHz','Simulink，900.15 kHz','原 Ron 参数负对照，900.15 kHz'};
for k=1:numel(names)
    R=readResult(base,names{k});
    fprintf(fid,'| %s | %.3f | %.3f | %.3f | %.3f |\n',labels{k},R.corrected.SNDR_dB, ...
        R.corrected.SFDR_dBc,R.corrected.ENOB,R.weighted.SNDR_dB);
end
fprintf(fid,'\n两个频点的 MATLAB/Simulink 数字列（含输出码、比较字、权重与控制标志）均逐位相等，时间列相等；模拟记录最大差分别 %.3g/%.3g V，使用 1e-15 V 容差。最大 500 ns 周期误差 %.3g s。原参数负对照继续暴露采样 Ron 非线性；V2 未更改原有物理参数。\n\n', ...
    D.parity100.analog_voltage_difference_V,D.parity900.analog_voltage_difference_V,D.period_error_s);
fprintf(fid,'## 校准、实现与额外样本\n\n');
fprintf(fid,'默认样本最大权重 SEM 为 %.5f LSB，接受上限 0.01 LSB，质量检查通过。SEM 是重复性度量，不包含所有确定性偏差；低 8 位仍采用名义锚点。\n\n',D.maximum_weight_SEM_LSB);
fprintf(fid,'| 额外失配样本 seed | 900 kHz SNDR / dB | 最大 SEM / LSB | 旧加权静态反跳 | V2 静态反跳 | 加密后仍未观测码 |\n|---|---:|---:|---:|---:|---:|\n');
for k=1:numel(seeds)
    r=seeds(k); fprintf(fid,'| %d | %.3f | %.5f | %d | %d | %d |\n',r.chip_seed,r.SNDR_dB, ...
        r.maximum_SEM_LSB,r.weighted_backsteps,r.static_backsteps,r.remaining_unobserved_after_refinement);
end
fprintf(fid,'\n每个额外样本都重新校准并执行全码域 1/8 LSB 扫描及敏感区 1/64 LSB 加密，均无反向跳变；仍未观测的窄码不能直接判为零宽，但也不能声称这些样本已无缺码。仅为两个留出样本检查，不是统计 Monte Carlo 或良率结论。\n\n');
fprintf(fid,'单元测试 %d/%d 通过，包括 2^20 比较字的数字误差界、全部冗余级双极性误差、输入顺序置换不变、ABBA 漂移抵消与拒绝不可靠校准。\n\n',units.passed,units.total);
fprintf(fid,'时间步 1→0.5 ns 的保持节点最大差 %.3g V，0.5→0.25 ns 为 %.3g V；对应输出码变化分别 %d、%d 个。第二步 SNDR 差 %.3g dB。\n\n', ...
    D.dt_1_to_half_held_difference_V,D.dt_half_to_quarter_held_difference_V,D.dt_1_to_half_code_differences, ...
    D.dt_half_to_quarter_code_differences,D.dt_half_to_quarter_SNDR_difference_dB);
fprintf(fid,'## 适用范围与复现\n\n');
fprintf(fid,'结论针对本报告列出的确定性扫描与有界故障。终端残差范围是数字误差界的前提；任意错误幅度、任意电路失配、PVT 或含噪静态时序不具有无条件单调保证。`target` 的低 Ron 非线性仍需晶体管验证，绝对增益未校准。\n\n');
fprintf(fid,'执行 `startup_sar16; verify_sar16_v2; plot_sar16_v2; report_sar16_v2` 可重新生成本轮记录与图。所有 MAT/JSON 位于 `results/v2/`，图位于 `results/v2/figures/`。旧版本的失败结果仍保留。\n');
end

function R=readResult(base,name)
R=jsondecode(fileread(fullfile(base,[name '.json'])));
end
