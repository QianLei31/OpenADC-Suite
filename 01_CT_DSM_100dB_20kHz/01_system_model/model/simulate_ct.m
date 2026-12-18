function r = simulate_ct(p)
% 精确积分 CT 正弦输入和矩形 NRZ DAC，不是 DT 积分器近似。
% 每拍先量化；DAC 在 delay*Ts 后切换，之前保持上一拍输出。
[A,B] = ct_matrices(p);
F = expm(A);
G = @(h) (h*eye(3)+h^2*A/2+h^3*A^2/6)*B; % 因 A^3=0，积分式精确
Gnew = G(1-p.delay); Gold = G(1)-Gnew;
w = 2*pi*p.fin/p.fs;
E = expm([A B; zeros(1,3) 1i*w]); Gsin = E(1:3,4);
n = 0:p.N+p.warmup-1;
phase = exp(1i*(w*n+p.phase));
inputIntegral = p.amp*imag(Gsin*phase);
x = zeros(3,1); old = p.dacInitial;
r.code = zeros(size(n)); r.states = zeros(3,numel(n));
r.qInput = zeros(size(n));
for j = 1:numel(n)
    y = p.c*x-p.eld*old;
    q = p.unit*min(7,max(-7,2*floor(y/(2*p.unit))+1));
    r.states(:,j) = x; r.qInput(j) = y; r.code(j) = q;
    x = F*x+inputIntegral(:,j)-Gold*old-Gnew*q;
    old = q;
end
r.time = n*p.Ts;
r.input = p.amp*imag(phase);
r.overloadsAll = sum(abs(r.qInput)>=8*p.unit);
r.overloadsRetained = sum(abs(r.qInput(p.warmup+1:end))>=8*p.unit);
r.statePeak = max(abs(r.states),[],2).';
end
