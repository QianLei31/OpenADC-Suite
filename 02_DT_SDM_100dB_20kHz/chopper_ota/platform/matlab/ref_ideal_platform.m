function ref_ideal_platform()
% Reference codes + SNDR for the all-ideal Spectre platform, using the exact
% same lowpower ABCD the circuit was built from, and the exact same FFT
% definition as run_sndr.py (hann_no_unweighted_mean_v2).
% Output: chopper_ota/platform/matlab/out/ref_*.csv / ref_sndr.json
%
% Alignment model (matches sdm3_ideal.scs + run_spectre.py testbench):
%   circuit cycle k: p1 rises at 20.25n + k*Ts, input sampled at p1l falling
%   = 100.90625n + k*Ts. rst falls at 1.001us, blocking the k=5 sample phases
%   but not its ps/pq/p2 -> one garbage cycle with u=0, code=Q(0)=4, which the
%   model reproduces exactly by starting with x=0 and u(1)=0.
%   circuit retained cycle k corresponds to model index n = k-5.

here = fileparts(mfilename('fullpath'));
addpath('E:/analog_Design/sdm_100dB_20kHz/matlab');
outdir = fullfile(here, 'out');
if ~exist(outdir, 'dir'), mkdir(outdir); end

saved = load('E:/analog_Design/sdm_100dB_20kHz/matlab/results/lowpower/lowpower_model.mat');
ABCD = saved.r.ABCD;
cfg = sdm_config();
ni = sdm_nonideal();   % all-ideal defaults: A0/GBW/Cs=Inf, no mismatch/noise
fs = cfg.fs; Ts = 1/fs;
tSample = 100.90625e-9;  % p1l falling edge within each cycle

% ---- Case A: smoke, fin=20 kHz, 64+16 cycles after garbage cycle ----
nA = 1 + (5 + 16 + 64);          % garbage + cycles 0..84 -> through k=84
n = (0:nA-1).';
t = (n+5)*Ts + tSample;           % model n <-> circuit k=n+5; k samples at k*Ts+tSample
uA = 0.4*sin(2*pi*20000*t);
uA(1) = 0;                        % garbage cycle: nothing sampled
simA = sdm_simulate(uA.', ABCD, cfg, ni);
codeA = (simA.code.' + 7)/2;      % toolbox +/-7..+7 -> 0..7
writematrix([n, codeA, simA.stateV.'], fullfile(outdir,'ref_codes_smoke_20kHz.csv'));

% ---- Case B: SNDR, fin=4375 Hz (bin 7 of 8192), 1024 warmup + 8192 kept ----
NFFT = 8192; WARM = 1024;
nB = 1 + (5 + WARM + NFFT);
n = (0:nB-1).';
t = (n+5)*Ts + tSample;
uB = 0.4*sin(2*pi*4375*t);
uB(1) = 0;
simB = sdm_simulate(uB.', ABCD, cfg, ni);
codeB = (simB.code.' + 7)/2;
writematrix([n, codeB], fullfile(outdir,'ref_codes_sndr_4375Hz.csv'));

% FFT identical to run_sndr.py spectrum(): periodic Hann, no mean subtraction,
% signal bins k-1:k+2 (0-based) around bin 7, noise = 0<f<=20kHz excl. those.
y = 0.8*(2*codeB/7 - 1);
y = y(end-NFFT+1:end);
y = y(:);
w = (0.5 - 0.5*cos(2*pi*(0:NFFT-1)/NFFT)).';
z = fft(y.*w); power = abs(z(1:NFFT/2+1)).^2/(NFFT*sum(w.^2));
power(2:end-1) = 2*power(2:end-1);
f = ((0:NFFT/2)*fs/NFFT).';
inband = (f>0) & (f<=20000);
signal = false(size(f)); signal(7-1+1:7+1+1) = true;  % bins 6..8, 0-based
nd = inband & ~signal;
ps = sum(power(signal)); pn = sum(power(nd));
sndr = 10*log10(ps/pn);

fid = fopen(fullfile(outdir,'ref_sndr.json'),'w');
fprintf(fid, ['{\n "SNDR_dB": %.6f,\n "signal_rms_V": %.9g,\n' ...
    ' "inband_noise_plus_distortion_rms_V": %.9g,\n' ...
    ' "NFFT": %d, "warmup_cycles": %d, "input_Hz": 4375,\n' ...
    ' "input_differential_peak_V": 0.4, "bandwidth_Hz": 20000,\n' ...
    ' "window": "periodic Hann", "definition": "hann_no_unweighted_mean_v2",\n' ...
    ' "model": "lowpower_model.mat ABCD, all-ideal sdm_simulate"\n}\n'], ...
    sndr, sqrt(ps), sqrt(pn), NFFT, WARM);
fclose(fid);
fprintf('smoke codes written, SNDR reference = %.4f dB\n', sndr);
fprintf('state peaks (V): %.4f %.4f %.4f\n', simB.statePeakV);
end
