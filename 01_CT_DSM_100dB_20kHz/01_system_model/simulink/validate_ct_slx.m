function validate_ct_slx()
% Check ct_sdm3_full.slx against the verified MATLAB models (model/simulate_ct,
% model/nonideal/simulate_nonideal) and report the circuit presets.
% Stimulus: -2 dBFS, 4375 Hz, phase 0, N = 8192 + 1024 warm-up.
here = fileparts(mfilename('fullpath')); out = fullfile(here, 'results');
if ~exist(out, 'dir'), mkdir(out); end
root = fileparts(here); addpath(fullfile(root, 'model')); addpath(fullfile(root, 'model', 'nonideal'));
fid = fopen(fullfile(out, 'validation.txt'), 'w'); lg = @(varargin) logboth(fid, varargin{:});
lg('Simulink ct_sdm3_full vs MATLAB (model/, verified exact CT integration). %s\n', datestr(now));
% ---- deterministic cases ----
p0 = ct_sim_params();
C = p0.C;
cases = {
 'ideal loop', struct(), struct();
 'linear OTAs: GBW 20/10/5 MHz, A0 70/60/60 dB, Cp/C 0.1', ...
    struct('GBW_Hz', [20e6 10e6 5e6], 'A0_dB', [70 60 60], 'Cp_F', 0.1*C), ...
    struct('GBW_Hz', [20e6 10e6 5e6], 'A0_dB', [70 60 60], 'CpOverCi', [.1 .1 .1]);
 'OTA1 tanh: GBW 17.6 MHz, A0 93 dB, Cp/C 0.05, Vlin 67 mV', ...
    struct('GBW_Hz', [17.6e6 Inf Inf], 'A0_dB', [93 Inf Inf], 'Cp_F', [0.05*C(1) 0 0], 'Vlin_V', [0.067 Inf Inf]), ...
    struct('GBW_Hz', [17.6e6 Inf Inf], 'A0_dB', [93 Inf Inf], 'CpOverCi', [.05 0 0], 'gmLinearRange_V', [0.067 Inf Inf]);
 'DAC mismatch 0.5 %, DWA', struct('dacMismatchSigma', 5e-3, 'DWA', true), struct('dacMismatch', 5e-3, 'DWA', true);
 'comparator offsets [-30 20 -10 0 10 -20 30] mV', struct('cmpOffset_V', [-30 20 -10 0 10 -20 30]*1e-3), ...
    struct('comparatorOffset_V', [-30 20 -10 0 10 -20 30]*1e-3);
 'RC time constants x1.2', struct('RCscale', 1.2), struct('RCscale', [1.2 1.2 1.2])};
for k = 1:size(cases, 1)
    p = setn(ct_sim_params(), cases{k, 2}); r = run_ct_slx(p);
    [ref, mr] = mref(p, cases{k, 3});
    first = find(abs(r.code - ref.code) > 1e-9, 1); if isempty(first), first = NaN; end
    lg('%-58s Simulink %7.2f dB | MATLAB %7.2f dB | codes equal %.4f (first diff %g) | %.1f s\n', cases{k, 1}, r.m.SNDR, mr.SNDR, ...
        mean(abs(r.code - ref.code) < 1e-9), first, r.elapsed_s);
end
% ---- random cases (statistics, 4 seeds, power average) ----
kB = 1.380649e-23; T = 300.15;
rc = {'Rin+Rdac thermal noise (Rin 5.1k)', struct('resistorNoise', true), struct('inputNoise_nVrtHz', sqrt(16*kB*T*5100)*1e9);
      'DAC edge jitter 20 ps', struct('jitterRms_s', 20e-12), struct('jitter_ps', 20)};
for k = 1:size(rc, 1)
    acc = zeros(2, 2); s = zeros(2, 4);
    for seed = 1:4
        p = setn(ct_sim_params(), rc{k, 2}); p.ni.seed = seed; r = run_ct_slx(p);
        c3 = rc{k, 3}; c3.seed = seed; [~, mr] = mref(p, c3);
        s(:, seed) = [r.m.SNDR; mr.SNDR];
        acc = acc + [r.m.signalRms^2 r.m.NDrms^2; mr.signalRms^2 mr.NDrms^2];
    end
    avg = 10*log10(acc(:, 1)./acc(:, 2));
    lg('%-40s Simulink avg %6.2f dB %s | MATLAB avg %6.2f dB %s\n', rc{k, 1}, avg(1), mat2str(s(1, :), 4), avg(2), mat2str(s(2, :), 4));
end
% ---- circuit presets vs the Spectre CT hybrid (transistor OTA1, same seeds 2..5 are different RNGs) ----
for pr = {'circuit_v2_r68', 'circuit_v2'}
    acc = zeros(1, 2); s = zeros(1, 4);
    for seed = 1:4
        p = ct_sim_params(pr{1}); p.ni.seed = seed; r = run_ct_slx(p);
        s(seed) = r.m.SNDR; acc = acc + [r.m.signalRms^2 r.m.NDrms^2];
    end
    p = ct_sim_params(pr{1}); p.ni.resistorNoise = false; p.ni.otaNoise_VrtHz(:) = 0; r0 = run_ct_slx(p);
    lg('preset %-15s (Rin %.1fk): noiseless %.2f dB (HD3 %.1f dBc); with noise avg %.2f dB %s\n', pr{1}, p.R(1)/1e3, ...
        r0.m.SNDR, r0.m.HD3_dBc, 10*log10(acc(1)/acc(2)), mat2str(s, 4));
end
lg('Spectre CT hybrid (OTA1-CT v2 transistor, N=8192, 4 seeds): Rin 6.8k 102.1 dB, Rin 5.1k 103.05 dB; noiseless 115.6 dB.\n');
fclose(fid);
build_ct_slx(ct_sim_params('circuit_v2')); close_system('ct_sdm3_full', 0);   % leave the circuit model on disk
end

function p = setn(p, s)
f = fieldnames(s);
for k = 1:numel(f), p.ni.(f{k}) = s.(f{k}); end
end

function [ref, m] = mref(p, s)
% MATLAB reference with the same stimulus
c = ct_params(); c.N = p.N; c.warmup = p.warmup; c.bin = p.bin; c.fin = p.fin; c.phase = p.phase;
n = ni_params(); f = fieldnames(s);
for k = 1:numel(f), n.(f{k}) = s.(f{k}); end
if isequal(n, ni_params()), ref = simulate_ct(c); else, ref = simulate_nonideal(c, n); end
ref.code = ref.code(:).';
x = ref.code(end-c.N+1:end); N = c.N; w = 0.5 - 0.5*cos(2*pi*(0:N-1)/N);
X = fft(x.*w); P = abs(X(1:N/2+1)).^2/(N*sum(w.^2)); P(2:end-1) = 2*P(2:end-1);
sig = c.bin + (-1:1); nd = setdiff(1:floor(c.BW*N/c.fs), sig);
m.SNDR = 10*log10(sum(P(sig+1))/sum(P(nd+1))); m.signalRms = sqrt(sum(P(sig+1))); m.NDrms = sqrt(sum(P(nd+1)));
end

function logboth(fid, varargin)
fprintf(varargin{:}); fprintf(fid, varargin{:});
end
