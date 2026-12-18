function p = ct_sim_params(preset)
% CT 3rd-order CIFF SDM (active-RC, 3-bit NRZ DAC, ELD 0.1 Ts, ACTIVE summation)
% parameters for ct_sdm3_full.slx. All voltages are DIFFERENTIAL volts, all
% component values are per side (differential integrator, R and C per half).
%
% Loop coefficients come from model/ct_params.m (Hinf 1.5, verified MATLAB /
% Simulink / Spectre baseline). Physical values = current circuit:
%   int1: Rin = Rdac_eq = R1 (DAC = 7 units of 7*R1), C1 = 1/(fs*k1*R1)
%   int2: R2 = 20k, int3: R3 = 400k, C = 1/(fs*k*R)
%   y = c1*x1 + c2*x2 + c3*x3 - eld*q[n-1] (active summer, full scale into the
%   quantizer), NRZ DAC update at n*Ts + 0.1*Ts.
% Integrator model (per stage, exact circuit equations of an active-RC
% integrator with a one-pole OTA, virtual node E and output V):
%   (C+Cp) dE/dt = in/R - E*sum(1/R_i) - C dV/dt
%   dV/dt = 2*pi*GBW * f(E + en - V/A0),  f(x) = Vlin*tanh(x/Vlin) (or x)
%
% presets: 'ideal' | 'circuit_v2' (Rin 5.1k, OTA1-CT v2, thermal noise) |
%          'circuit_v2_r68' (same with Rin 6.8k, the Spectre hybrid baseline)
if nargin < 1, preset = 'ideal'; end
here = fileparts(mfilename('fullpath'));
addpath(fullfile(fileparts(here), 'model'));
b = ct_params();
p.fs = b.fs; p.Ts = b.Ts; p.OSR = b.OSR; p.BW = b.BW;
p.Vref = b.Vref; p.Vunit = b.unit;
p.k = b.k; p.c = b.c; p.eld = b.eld; p.delay = b.delay; p.dacInitial = b.dacInitial;
p.R = [5100 20e3 400e3];                     % per side
% stimulus / FFT (same as the Spectre CT hybrid runs)
p.N = 8192; p.warmup = 1024; p.bin = 7; p.fin = p.bin*p.fs/p.N; p.amp = b.amp; p.phase = 0;
% ---- nonidealities (defaults = ideal loop) ----
n.GBW_Hz = [Inf Inf Inf]; n.A0_dB = [Inf Inf Inf]; n.Cp_F = [0 0 0];
n.Vlin_V = [Inf Inf Inf];                    % OTA input-stage tanh range (differential)
n.otaNoise_VrtHz = [0 0 0];                  % OTA input noise, one-sided ASD, differential
n.resistorNoise = false; n.temperatureK = 300.15;
n.RCscale = 1;                               % all R*C time constants x RCscale
n.delayError_Ts = 0; n.eldGainError = 0;
n.sumBW_Hz = Inf;                            % active summer closed-loop bandwidth (first order)
n.dacMismatchSigma = 0; n.DWA = true; n.dacWeights = [];
n.jitterRms_s = 0;                           % DAC update-edge jitter
n.cmpOffset_V = zeros(1,7); n.cmpNoiseRms_V = 0;   % at the quantizer input y (full scale)
n.noiseStepFraction = 1/16;                  % noise sources held for Ts/16
n.seed = 1;
switch preset
    case 'ideal'
    case {'circuit_v2', 'circuit_v2_r68'}
        if strcmp(preset, 'circuit_v2_r68'), p.R(1) = 6800; end
        % OTA1-CT v2 (ota1/OTA1_CT_DESIGN.md): UGB 17.6 MHz, A0 93 dB, input pair in
        % weak inversion (2nUT ~ 67 mV), noise ~6 nV/rtHz (chopped estimate).
        n.GBW_Hz(1) = 17.6e6; n.A0_dB(1) = 93; n.Cp_F(1) = 2e-12; n.Vlin_V(1) = 0.067;
        n.otaNoise_VrtHz(1) = 6e-9; n.resistorNoise = true;
    otherwise
        error('unknown preset %s', preset);
end
p.C = 1./(p.fs*p.k.*p.R);
p.ni = n; p.preset = preset;
end
