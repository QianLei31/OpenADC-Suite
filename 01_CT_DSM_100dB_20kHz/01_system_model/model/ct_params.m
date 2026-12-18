function p = ct_params()
% 三阶 CT CIFF；全部状态和信号为差分电压。
p.fs = 5.12e6; p.Ts = 1/p.fs; p.BW = 20e3; p.OSR = 128;
p.Vref = 0.8; p.unit = p.Vref/7;    % 8 个电平：(-7:2:7)*unit
p.amp = p.Vref*10^(-2/20);          % -2 dBFS
p.N = 32768; p.warmup = 4096;
p.bin = 29; p.fin = p.bin*p.fs/p.N; p.phase = 0.173;
p.delay = 0.1;                     % DAC 延迟，以 Ts 为单位
p.dacInitial = 0;                  % 启动复位：首个更新沿之前 DAC 输出为零
p.k = [0.5, 0.251903328870978, 0.141941114054347];
p.c = [1.389934211644933, 1.973386710828939, 2.460191738622490];
p.eld = 0.068261284314564;          % y=c*x-eld*q_previous
p.Hinf = 1.5;
p.RCscale = 1;                     % RC 时间常数比例；>1 表示积分变慢
end
