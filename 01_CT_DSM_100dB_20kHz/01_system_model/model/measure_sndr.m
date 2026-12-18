function m = measure_sndr(code,p)
% 周期 Hann 窗；积分基波三格，其余 0<f<=BW 均计入噪声+失真。
v = reshape(code(end-p.N+1:end),1,[]);
w = 0.5-0.5*cos(2*pi*(0:p.N-1)/p.N);
X = fft(v.*w); P = abs(X(1:p.N/2+1)).^2/(p.N*sum(w.^2));
P(2:end-1) = 2*P(2:end-1);
signal = p.bin+(-1:1); band = 1:floor(p.BW*p.N/p.fs);
assert(all(ismember(signal,band)),'基波必须在带内。');
Ps = sum(P(signal+1)); Pn = sum(P(setdiff(band,signal)+1));
m.SNDR = 10*log10(Ps/Pn); m.signalRMS = sqrt(Ps); m.noiseRMS = sqrt(Pn);
m.freq = (0:p.N/2)*p.fs/p.N; m.power = P;
% 不先减去码流的非加权均值，避免将带外噪声的记录均值移入 Hann bin 1。
end
