function [k,g,a,w,c] = ni_stage(p,n)
% 连续时间 OTA-RC 半电路参数，时间归一化为 tau=t/Ts。
assert(all([numel(n.A0_dB) numel(n.GBW_Hz) numel(n.CpOverCi) numel(n.RCscale)]==3),'Use three entries, one per OTA.');
k = p.k./(p.RCscale*n.RCscale);
g = k.*[2 1 1];                   % 第一级有输入及反馈两个电阻
a = 10.^(-n.A0_dB/20);            % 1/A0
w = 2*pi*n.GBW_Hz/p.fs;
c = n.CpOverCi;
assert(all(k>0) && all(a>=0) && all(c>=0) && all(w>0));
end
