function T = validate_dt_slx()
% Check dt_sdm3_full.slx against the MATLAB reference matlab/sdm_simulate.m
% (same ABCD, same first-stage SC model, same DAC weights), then report the
% nonideal cases. Stimulus: -2 dBFS, 4375 Hz, N = 8192 + 1024 warm-up.
here = fileparts(mfilename('fullpath')); out = fullfile(here, 'results');
if ~exist(out, 'dir'), mkdir(out); end
rows = {};
% ---- 1) deterministic cases: code-for-code against sdm_simulate ----
cases = {'ideal', struct(); ...
         'SC OTA1 A0 60 dB, GBW 15 MHz, Cp/Ci 0.5', struct('A0dB', 60, 'GBW_Hz', 15e6, 'CpOverCi', 0.5); ...
         'DAC mismatch 0.5 %, DWA', struct('dacMismatchSigma', 5e-3, 'DWA', true); ...
         'DAC mismatch 0.5 %, no DWA', struct('dacMismatchSigma', 5e-3, 'DWA', false)};
for k = 1:size(cases, 1)
    p = dt_sim_params(); p = setni(p, cases{k, 2});
    [ref, w] = matlab_ref(p);
    p.ni.dacWeights = w;
    r = run_dt_slx(p);
    first = find(r.code ~= ref.code, 1); if isempty(first), first = NaN; end
    mr = measure(ref.code*p.Vunit, p);
    rows(end+1, :) = {cases{k, 1}, r.m.SNDR, mr.SNDR, mean(r.code == ref.code), first, ...
        max(abs(r.states(:) - ref.stateV(:)))}; %#ok<AGROW>
    fprintf('%-42s Simulink %.3f dB | MATLAB %.3f dB | codes equal %.5f, first diff %g, max state err %.3g V\n', rows{end, :});
end
T = cell2table(rows, 'VariableNames', {'Case', 'Simulink_SNDR_dB', 'MATLAB_SNDR_dB', 'CodeEqualFraction', 'FirstDiff', 'MaxStateErr_V'});
writetable(T, fullfile(out, 'validation_deterministic.csv'));
% ---- 2) random cases: statistics over seeds (different RNGs, compare power averages) ----
rows = {};
rcases = {'kT/C Cs 20 pF only', struct('Cs', 20e-12); ...
          'kT/C 20 pF x1.04 + OTA1 2.31 uV (P12 hybrid noise)', struct('Cs', 20e-12, 'ktcFactor', 1.87/1.80, 'otaInbandRmsV', 2.31e-6)};
for k = 1:size(rcases, 1)
    ps = zeros(2, 1); pn = zeros(2, 1); s = zeros(2, 4);
    for seed = 1:4
        p = dt_sim_params(); p = setni(p, rcases{k, 2}); p.ni.seed = seed;
        r = run_dt_slx(p); ref = matlab_ref(p); mr = measure(ref.code*p.Vunit, p);
        s(:, seed) = [r.m.SNDR; mr.SNDR];
        ps = ps + [r.m.signalRms^2; mr.signalRms^2]; pn = pn + [r.m.NDrms^2; mr.NDrms^2];
    end
    avg = 10*log10(ps./pn);
    rows(end+1, :) = {rcases{k, 1}, avg(1), avg(2), mat2str(s(1, :), 4), mat2str(s(2, :), 4)}; %#ok<AGROW>
    fprintf('%-52s Simulink avg %.2f dB %s | MATLAB avg %.2f dB %s\n', rows{end, 1}, avg(1), rows{end, 4}, avg(2), rows{end, 5});
end
T2 = cell2table(rows, 'VariableNames', {'Case', 'Simulink_avg_dB', 'MATLAB_avg_dB', 'Simulink_seeds', 'MATLAB_seeds'});
writetable(T2, fullfile(out, 'validation_random.csv'));
% ---- 3) presets and the full-transistor HD3 placeholder ----
p = dt_sim_params('P12_hybrid'); r = run_dt_slx(p);
fprintf('preset P12_hybrid (noise + OTA1 SC model + 0.1%% DWA): %.2f dB, HD3 %.1f dBc\n', r.m.SNDR, r.m.HD3_dBc);
p = dt_sim_params(); p.ni.samplerA3 = 4*10^(-92.7/20)/p.amp^2; r = run_dt_slx(p);
fprintf('ideal + sampler a3 = %.3g V^-2 (reproduces the full-transistor HD3 at -2 dBFS): %.2f dB, HD3 %.1f dBc\n', ...
    p.ni.samplerA3, r.m.SNDR, r.m.HD3_dBc);
build_dt_slx(dt_sim_params()); close_system('dt_sdm3_full', 0);   % leave the ideal model on disk
end

function p = setni(p, s)
f = fieldnames(s);
for k = 1:numel(f), p.ni.(f{k}) = s.(f{k}); end
end

function [ref, w] = matlab_ref(p)
% matlab/sdm_simulate.m with the same stimulus and nonidealities
cfg = sdm_config(); cfg.N = p.N; cfg.OSR = p.OSR;
n = p.ni;
ni = sdm_nonideal(); ni.firstStageModel = 'sc_onepole';
ni.A0dB = n.A0dB; ni.GBW_Hz = n.GBW_Hz; ni.GBWHold_Hz = n.GBWHold_Hz; ni.CpOverCi = n.CpOverCi;
ni.integrationTime = n.integrationTime; ni.holdTime = n.holdTime;
ni.Cs = n.Cs/(n.ktcFactor^2); ni.temperatureC = n.temperatureC; ni.otaInbandRmsV = n.otaInbandRmsV;
ni.dacMismatchSigma = n.dacMismatchSigma; ni.DWA = n.DWA; ni.seed = n.seed;
nn = p.N + p.warmup; t = (0:nn-1)*p.Ts;
u = p.amp*sin(2*pi*p.fin*t + p.phase);
ref = sdm_simulate(u, p.ABCD, cfg, ni);
rng(ni.seed, 'twister'); randn(1, nn);                        % same draw order as sdm_simulate
w = 1 + ni.dacMismatchSigma*randn(1, 7); w = w/mean(w);
end

function m = measure(v, p)
x = v(end-p.N+1:end); N = p.N; w = 0.5 - 0.5*cos(2*pi*(0:N-1)/N);
X = fft(x.*w); P = abs(X(1:N/2+1)).^2/(N*sum(w.^2)); P(2:end-1) = 2*P(2:end-1);
sig = p.bin + (-1:1); nd = setdiff(1:floor(p.BW*N/p.fs), sig);
m.SNDR = 10*log10(sum(P(sig+1))/sum(P(nd+1))); m.signalRms = sqrt(sum(P(sig+1))); m.NDrms = sqrt(sum(P(nd+1)));
end
