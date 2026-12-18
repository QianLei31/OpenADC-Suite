function p = dt_sim_params(preset)
% DT 3rd-order CIFF SC SDM, 3-bit, OSR 128, fs 5.12 MHz: parameters for
% dt_sdm3_full.slx.  All voltages are DIFFERENTIAL volts.
%
% Loop coefficients = the ABCD the circuit was built from
% (matlab/results/lowpower/lowpower_model.mat, same as ota/repaired/configuration.json):
%   x1[n+1] = x1 + a1*(u - dac)             a1 = 0.5   (Cs/Ci = 20/40 pF)
%   x2[n+1] = x2 + a21*x1                    a21 = 1.9181
%   x3[n+1] = x3 + a32*x2                    a32 = 0.5020
%   y[n]    = c1*x1 + c2*x2 + c3*x3 + d0*u    c = 2.6609 0.7734 0.3358, d0 = 1
%   q[n] = 8-level mid-rise quantizer of y[n]; dac[n] = DWA/unit-DAC(q[n])
% First integrator nonidealities use the exact two-phase one-pole SC model of
% matlab/sdm_sc1_coeffs.m (state [x1; virtual node]).
%
% preset: 'ideal' (default) | 'P12_hybrid' (values measured/estimated for the
% chopped OTA1 P12 in the Spectre hybrid: see chopper_ota notes)
if nargin < 1, preset = 'ideal'; end
here = fileparts(mfilename('fullpath'));
addpath(fullfile(fileparts(here), 'matlab'));
s = load(fullfile(fileparts(here), 'matlab', 'results', 'lowpower', 'lowpower_model.mat'));
p.ABCD = s.r.ABCD;
p.fs = 5.12e6; p.Ts = 1/p.fs; p.OSR = 128; p.BW = 20e3;
p.Vref = 0.8; p.Vunit = p.Vref/7;              % levels (-7:2:7)*Vunit
p.a1 = p.ABCD(1,4); p.a21 = p.ABCD(2,1); p.a32 = p.ABCD(3,2);
p.c = p.ABCD(4,1:3); p.d0 = p.ABCD(4,4);
p.Cs_pF = s.r.Cs_pF; p.Ci_pF = s.r.Ci_pF;
% stimulus / FFT (same as the Spectre full-transistor and hybrid runs)
p.N = 8192; p.warmup = 1024; p.bin = 7; p.fin = p.bin*p.fs/p.N;   % 4375 Hz
p.amp = 0.8*10^(-2/20);                      % -2 dBFS = 0.63546 V peak
p.phase = 0;
% ---- nonidealities (all off = ideal loop) ----
n.A0dB = Inf; n.GBW_Hz = Inf; n.GBWHold_Hz = NaN; n.CpOverCi = 0;   % OTA1 (SC one-pole)
n.integrationTime = 85e-9; n.holdTime = NaN;
n.leak2 = 0; n.leak3 = 0;                    % int2/int3 finite-gain leak per sample (~a/A0)
n.Cs = Inf; n.temperatureC = 27; n.ktcFactor = 1; % sampled kT/C: sigma = sqrt(2kT/Cs)*factor per sample
n.otaInbandRmsV = 0;                         % OTA1 noise, in-band rms at the input (V)
n.jitterRms_s = 0;                           % input sampling-clock jitter (s rms)
n.dacMismatchSigma = 0; n.DWA = true;        % 7 unit elements, relative sigma
n.cmpOffset_V = zeros(1,7); n.cmpNoiseRms_V = 0;   % referred to the quantizer input y
n.samplerA3 = 0;                             % u -> u + a3*u^3 (V^-2); placeholder for the
                                             % full-transistor HD3 (source being located)
n.seed = 1;
switch preset
    case 'ideal'
    case 'P12_hybrid'
        % OTA1 P12: A0 73 dB, UGB 26.7 MHz (17 pF/side load, ngspice); CpOverCi
        % ~0.1 (input pair + gate chopper); kT/C with Cs = 20 pF, measured
        % switch-noise factor 1.87/1.80; OTA noise in-band 2.31 uV (hybrid K4).
        n.A0dB = 73; n.GBW_Hz = 26.7e6; n.CpOverCi = 0.1;
        n.Cs = 20e-12; n.ktcFactor = 1.87/1.80; n.otaInbandRmsV = 2.31e-6;
        n.dacMismatchSigma = 1e-3; n.DWA = true;
    otherwise
        error('unknown preset %s', preset);
end
p.ni = n; p.preset = preset;
end
