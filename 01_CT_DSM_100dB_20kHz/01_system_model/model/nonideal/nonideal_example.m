function n = nonideal_example()
% 示例预算，不是 PDK 提取结果；使用前先跑单项扫描。
n=ni_params();
n.A0_dB=[70 60 60];n.GBW_Hz=[20e6 10e6 5e6];
n.CpOverCi=[.1 .1 .1];
n.dacMismatch=.001;n.DWA=true;n.jitter_ps=5;
n.inputNoise_nVrtHz=25;             % 平坦 20 kHz 积分约 3.54 uVrms
end
