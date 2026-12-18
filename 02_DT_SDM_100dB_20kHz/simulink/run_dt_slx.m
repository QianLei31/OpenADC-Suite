function r = run_dt_slx(p, keepOpen)
% Build + simulate dt_sdm3_full.slx and measure SNDR (periodic Hann, signal
% bins k-1..k+1, noise = bins 1..BW*N/fs; same definition as the Spectre runs).
if nargin < 1, p = dt_sim_params(); end
if nargin < 2, keepOpen = false; end
model = build_dt_slx(p);
tic; out = sim(model); r.elapsed_s = toc;
level = out.get('code_log'); level = level(:).';
r.level = level; r.code = 2*level - 7;             % toolbox units -7..7
r.y = out.get('y_log').'; r.states = out.get('state_log').'; r.dac = out.get('dac_log').';
r.m = dt_measure(r.code*p.Vunit, p);
if ~keepOpen, close_system(model, 0); end
end

function m = dt_measure(v, p)
x = v(end-p.N+1:end); N = p.N;
w = 0.5 - 0.5*cos(2*pi*(0:N-1)/N);
X = fft(x.*w); P = abs(X(1:N/2+1)).^2/(N*sum(w.^2)); P(2:end-1) = 2*P(2:end-1);
sig = p.bin + (-1:1); band = 1:floor(p.BW*N/p.fs); nd = setdiff(band, sig);
m.SNDR = 10*log10(sum(P(sig+1))/sum(P(nd+1)));
m.signalRms = sqrt(sum(P(sig+1))); m.NDrms = sqrt(sum(P(nd+1)));
for h = 2:4
    b = h*p.bin + (-1:1);
    if max(b) <= max(band), m.(sprintf('HD%d_dBc', h)) = 10*log10(sum(P(b+1))/sum(P(sig+1))); end
end
m.P = P;
end
