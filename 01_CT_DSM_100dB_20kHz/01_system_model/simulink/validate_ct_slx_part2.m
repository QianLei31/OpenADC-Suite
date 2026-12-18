function validate_ct_slx_part2()
% (a) DAC mismatch with the SAME unit weights as MATLAB (MATLAB default seed 521521);
% (b) nonlinear OTA1 (tanh): chaotic loop -> compare 4-phase power averages,
%     not single code streams (Simulink RK4 h = Ts/80, MATLAB RK4 ~Ts/64 per phase);
% (c) circuit presets noiseless, 4-phase power average.
here = fileparts(mfilename('fullpath')); out = fullfile(here, 'results');
root = fileparts(here); addpath(fullfile(root, 'model')); addpath(fullfile(root, 'model', 'nonideal'));
fid = fopen(fullfile(out, 'validation.txt'), 'a'); lg = @(varargin) logboth(fid, varargin{:});
lg('\n--- part 2, %s ---\n', datestr(now));
% (a)
p = ct_sim_params(); p.ni.dacMismatchSigma = 5e-3; p.ni.DWA = true; p.ni.seed = 521521;   % same RandStream(seed+1)
r = run_ct_slx(p);
[ref, mr] = mref(p, struct('dacMismatch', 5e-3, 'DWA', true));
lg('DAC mismatch 0.5 %%, DWA, same weights: Simulink %.2f dB | MATLAB %.2f dB | codes equal %.4f\n', r.m.SNDR, mr.SNDR, ...
    mean(abs(r.code - ref.code) < 1e-9));
% (b), (c)
phases = [0 0.7 1.4 2.1];
cases = {'OTA1 tanh (GBW 17.6 MHz, A0 93 dB, Cp/C 0.05, Vlin 67 mV)', ...
         struct('GBW_Hz', [17.6e6 Inf Inf], 'A0_dB', [93 Inf Inf], 'Cp_F', [0.05*p.C(1) 0 0], 'Vlin_V', [0.067 Inf Inf]), ...
         struct('GBW_Hz', [17.6e6 Inf Inf], 'A0_dB', [93 Inf Inf], 'CpOverCi', [.05 0 0], 'gmLinearRange_V', [0.067 Inf Inf])};
for k = 1:size(cases, 1)
    acc = zeros(2, 2); s = zeros(2, numel(phases));
    for j = 1:numel(phases)
        q = ct_sim_params(); q.phase = phases(j); f = fieldnames(cases{k, 2});
        for i = 1:numel(f), q.ni.(f{i}) = cases{k, 2}.(f{i}); end
        r = run_ct_slx(q); [~, mr] = mref(q, cases{k, 3});
        s(:, j) = [r.m.SNDR; mr.SNDR]; acc = acc + [r.m.signalRms^2 r.m.NDrms^2; mr.signalRms^2 mr.NDrms^2];
    end
    avg = 10*log10(acc(:, 1)./acc(:, 2));
    lg('%s, 4 phases: Simulink avg %.2f dB %s | MATLAB avg %.2f dB %s\n', cases{k, 1}, avg(1), mat2str(s(1, :), 4), avg(2), mat2str(s(2, :), 4));
end
for pr = {'circuit_v2_r68', 'circuit_v2'}
    acc = zeros(1, 2); s = zeros(1, numel(phases));
    for j = 1:numel(phases)
        q = ct_sim_params(pr{1}); q.phase = phases(j); q.ni.resistorNoise = false; q.ni.otaNoise_VrtHz(:) = 0;
        r = run_ct_slx(q); s(j) = r.m.SNDR; acc = acc + [r.m.signalRms^2 r.m.NDrms^2];
    end
    lg('preset %s noiseless, 4 phases: avg %.2f dB %s\n', pr{1}, 10*log10(acc(1)/acc(2)), mat2str(s, 4));
end
fclose(fid);
end

function [ref, m] = mref(p, s)
c = ct_params(); c.N = p.N; c.warmup = p.warmup; c.bin = p.bin; c.fin = p.fin; c.phase = p.phase;
n = ni_params(); f = fieldnames(s);
for k = 1:numel(f), n.(f{k}) = s.(f{k}); end
ref = simulate_nonideal(c, n); ref.code = ref.code(:).';
x = ref.code(end-c.N+1:end); N = c.N; w = 0.5 - 0.5*cos(2*pi*(0:N-1)/N);
X = fft(x.*w); P = abs(X(1:N/2+1)).^2/(N*sum(w.^2)); P(2:end-1) = 2*P(2:end-1);
sig = c.bin + (-1:1); nd = setdiff(1:floor(c.BW*N/c.fs), sig);
m.SNDR = 10*log10(sum(P(sig+1))/sum(P(nd+1))); m.signalRms = sqrt(sum(P(sig+1))); m.NDrms = sqrt(sum(P(nd+1)));
end

function logboth(fid, varargin)
fprintf(varargin{:}); fprintf(fid, varargin{:});
end
