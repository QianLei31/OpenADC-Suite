function ref_scatter()
% SNDR scatter of the lowpower MATLAB model across perturbed trajectories:
% same input as ref_ideal_platform Case B, but the initial state (garbage
% cycle exit) is perturbed by +/-100 uV on each integrator state in turn.
% Purpose: the all-ideal Spectre platform matches the model only to ~1e-4 V
% state accuracy, and the 3rd-order loop diverges; this measures how much
% SNDR then scatters, i.e. the tolerance band for the platform comparison.

here = fileparts(mfilename('fullpath'));
addpath('E:/analog_Design/sdm_100dB_20kHz/matlab');
outdir = fullfile(here, 'out');

saved = load('E:/analog_Design/sdm_100dB_20kHz/matlab/results/lowpower/lowpower_model.mat');
ABCD = saved.r.ABCD;
cfg = sdm_config();
ni = sdm_nonideal();
fs = cfg.fs; Ts = 1/fs;
tSample = 100.90625e-9;

NFFT = 8192; WARM = 1024;
nB = 1 + (5 + WARM + NFFT);
n = (0:nB-1).';
t = (n+5)*Ts + tSample;
uB = 0.4*sin(2*pi*4375*t);
uB(1) = 0;

w = (0.5 - 0.5*cos(2*pi*(0:NFFT-1)/NFFT)).';

perts = [0; 1e-4; -1e-4; 3e-4; -3e-4; 1e-3; -1e-3; 3e-3; -3e-3];
res = zeros(size(perts,1), 1);
codes = cell(size(perts,1),1);
for k = 1:size(perts,1)
    uP = uB; uP(1) = perts(k);   % garbage-cycle kick ~= initial state offset
    simB = sdm_simulate(uP.', ABCD, cfg, ni);
    codeB = (simB.code.' + 7)/2;
    codes{k} = codeB;
    y = 0.8*(2*codeB/7 - 1);
    y = y(end-NFFT+1:end); y = y(:);
    z = fft(y.*w); power = abs(z(1:NFFT/2+1)).^2/(NFFT*sum(w.^2));
    power(2:end-1) = 2*power(2:end-1);
    f = ((0:NFFT/2)*fs/NFFT).';
    inband = (f>0) & (f<=20000);
    sig = false(size(f)); sig(7-1+1:7+1+1) = true;
    nd = inband & ~sig;
    res(k) = 10*log10(sum(power(sig))/sum(power(nd)));
    fprintf('pert %+.0e SNDR = %.4f dB\n', perts(k), res(k));
end
fprintf('scatter: min %.4f max %.4f spread %.4f dB\n', min(res), max(res), max(res)-min(res));
% first code divergence vs unperturbed run
for k = 2:size(perts,1)
    d = find(codes{k} ~= codes{1}, 1);
    fprintf('pert %+.0e first code divergence at n=%d\n', perts(k), d-1);
end
writematrix([perts res], fullfile(outdir,'ref_scatter.csv'));
end
