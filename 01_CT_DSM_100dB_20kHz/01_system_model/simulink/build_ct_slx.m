function model = build_ct_slx(p, name)
% Build ct_sdm3_full.slx from ct_sim_params (values written into the blocks).
% Top level: Input -> Integrator 1 (active-RC, OTA1) -> Integrator 2 -> Integrator 3
%   -> Active summer (c1 x1 + c2 x2 + c3 x3 - eld*q[n-1]) -> sample at n*Ts
%   -> Quantizer (7 comparators) -> DWA and unit DAC -> NRZ DAC (update at
%   n*Ts + 0.1 Ts, optional edge jitter) -> back to Integrator 1.
% Continuous states: fixed-step ode4, h = Ts/80 (DAC offset and noise hold
% times are integer multiples of h).
if nargin < 1, p = ct_sim_params(); end
if nargin < 2, name = 'ct_sdm3_full'; end
here = fileparts(mfilename('fullpath'));
n = p.ni; Ts = p.Ts; f = @(x) mat2str(x, 17); ts = f(Ts);
h = Ts/80; tn = Ts*n.noiseStepFraction;
assert(abs(round(tn/h)*h - tn) < 1e-20 && abs(round(p.delay*Ts/h)*h - p.delay*Ts) < 1e-20);
kB = 1.380649e-23; T = n.temperatureK;
R = p.R; C = p.C*n.RCscale;
w = 1 + n.dacMismatchSigma*randn(RandStream('mt19937ar', 'Seed', n.seed + 1), 7, 1);
if ~isempty(n.dacWeights), w = n.dacWeights(:); end
w = w/mean(w);
thr = (-6:2:6)*p.Vunit + n.cmpOffset_V; assert(all(diff(thr) > 0));
dacTs = f([Ts (p.delay + n.delayError_Ts)*Ts]);

if bdIsLoaded(name), close_system(name, 0); end
file = fullfile(here, [name '.slx']);
if exist(file, 'file'), load_system(file); Simulink.BlockDiagram.deleteContents(name); else, new_system(name); end
load_system('simulink');
set_param(name, 'Solver', 'ode4', 'FixedStep', f(h), 'StopTime', f((p.N + p.warmup - 1)*Ts), ...
    'ReturnWorkspaceOutputs', 'on', 'SaveOutput', 'off', 'SaveTime', 'off', 'SaveState', 'off');
L = @(a, b) add_line(name, a, b, 'autorouting', 'on');

% ---------- input ----------
add_block('simulink/Sources/Sine Wave', [name '/Input u'], 'SineType', 'Time based', 'Amplitude', f(p.amp), ...
    'Frequency', f(2*pi*p.fin), 'Phase', f(p.phase), 'SampleTime', '0', 'Position', [30 180 80 210]);
% ---------- thermal noise sources (one-sided PSD S -> Band-Limited White Noise power S/2) ----------
S = zeros(1, 3);
if n.resistorNoise
    S = [16*kB*T*R(1), 8*kB*T*R(2), 8*kB*T*R(3)];   % input-referred: int1 Rin+Rdac, int2 R2 pair, int3 R3 pair
end
for j = 1:3
    noiseblk(name, sprintf('Resistor noise %d', j), S(j), tn, n.seed + 10 + j, [30 260 + 70*(j-1) 80 290 + 70*(j-1)]);
    noiseblk(name, sprintf('OTA%d noise', j), n.otaNoise_VrtHz(j)^2, tn, n.seed + 20 + j, [130 260 + 70*(j-1) 180 290 + 70*(j-1)]);
end
% ---------- integrators ----------
for j = 1:3
    nm = sprintf('Integrator %d (active-RC, OTA%d)', j, j);
    sub = [name '/' nm];
    add_block('simulink/Ports & Subsystems/Subsystem', sub, 'Position', [250 + 230*(j-1) 150 400 + 230*(j-1) 240]);
    delete_line(sub, 'In1/1', 'Out1/1'); delete_block([sub '/In1']); delete_block([sub '/Out1']);
    integrator(sub, j, R(j), C(j), n, p);
end
% int1 input: u + resistor noise - DAC (Rin = Rdac)
add_block('simulink/Math Operations/Sum', [name '/u + noise - dac'], 'Inputs', '++-', 'Position', [170 160 195 230]);
L('Input u/1', 'u + noise - dac/1'); L('Resistor noise 1/1', 'u + noise - dac/2');
L('u + noise - dac/1', 'Integrator 1 (active-RC, OTA1)/1');
for j = 2:3
    add_block('simulink/Math Operations/Sum', [name sprintf('/x%d + noise', j-1)], 'Inputs', '++', ...
        'Position', [210 + 230*(j-1) 160 225 + 230*(j-1) 200]);
    L(sprintf('Integrator %d (active-RC, OTA%d)/1', j-1, j-1), sprintf('x%d + noise/1', j-1));
    L(sprintf('Resistor noise %d/1', j), sprintf('x%d + noise/2', j-1));
    L(sprintf('x%d + noise/1', j-1), sprintf('Integrator %d (active-RC, OTA%d)/1', j, j));
end
for j = 1:3, L(sprintf('OTA%d noise/1', j), sprintf('Integrator %d (active-RC, OTA%d)/2', j, j)); end
% ---------- active summer ----------
sub = [name '/Active summer'];
add_block('simulink/Ports & Subsystems/Subsystem', sub, 'Position', [960 150 1090 260]);
delete_line(sub, 'In1/1', 'Out1/1'); delete_block([sub '/In1']); delete_block([sub '/Out1']);
names = {'x1', 'x2', 'x3', 'q_prev'};
for k = 1:4, add_block('built-in/Inport', sprintf('%s/%s', sub, names{k}), 'Position', [20 40 + 60*(k-1) 50 54 + 60*(k-1)]); end
add_block('built-in/Outport', [sub '/y'], 'Position', [560 130 590 144]);
gains = [p.c -p.eld*(1 + n.eldGainError)]; gnames = {'c1', 'c2', 'c3', '-eld'};
add_block('simulink/Math Operations/Sum', [sub '/sum'], 'Inputs', '++++', 'Position', [250 40 280 240]);
for k = 1:4
    add_block('simulink/Math Operations/Gain', [sub '/' gnames{k}], 'Gain', f(gains(k)), 'Position', [110 35 + 60*(k-1) 170 65 + 60*(k-1)]);
    add_line(sub, [names{k} '/1'], [gnames{k} '/1']); add_line(sub, [gnames{k} '/1'], sprintf('sum/%d', k));
end
if isfinite(n.sumBW_Hz)
    add_block('simulink/Continuous/Transfer Fcn', [sub '/summer bandwidth'], 'Numerator', '1', ...
        'Denominator', f([1/(2*pi*n.sumBW_Hz) 1]), 'Position', [360 120 460 150]);
    add_line(sub, 'sum/1', 'summer bandwidth/1'); add_line(sub, 'summer bandwidth/1', 'y/1');
else
    add_line(sub, 'sum/1', 'y/1');
end
note(sub, sprintf('Active summation, full scale into the quantizer (no attenuation).\ny = %.6g x1 + %.6g x2 + %.6g x3 - %.6g q[n-1]; bandwidth %s', ...
    p.c, gains(4)*-1, bw(n.sumBW_Hz)), [20 290 560 320]);
for j = 1:3, L(sprintf('Integrator %d (active-RC, OTA%d)/1', j, j), sprintf('Active summer/%d', j)); end
% ---------- sampling + quantizer ----------
add_block('simulink/Discrete/Zero-Order Hold', [name '/Sample at n Ts'], 'SampleTime', ts, 'Position', [1130 185 1170 220]);
L('Active summer/1', 'Sample at n Ts/1');
sub = [name '/Quantizer (7 comparators)'];
add_block('simulink/Ports & Subsystems/Subsystem', sub, 'Position', [1210 175 1340 230]);
delete_line(sub, 'In1/1', 'Out1/1'); set_param([sub '/In1'], 'Name', 'y'); set_param([sub '/Out1'], 'Name', 'level');
add_block('built-in/Outport', [sub '/q'], 'Position', [720 200 750 214]);
add_block('simulink/Sources/Random Number', [sub '/comparator noise'], 'Mean', '0', 'Variance', f(n.cmpNoiseRms_V^2), ...
    'Seed', num2str(n.seed + 5), 'SampleTime', ts, 'Position', [30 110 70 140]);
add_block('simulink/Math Operations/Sum', [sub '/y + noise'], 'Inputs', '++', 'Position', [110 40 135 120]);
add_block('simulink/Sources/Constant', [sub '/thresholds + offsets'], 'Value', f(thr(:)), 'Position', [100 170 230 200]);
add_block('simulink/Logic and Bit Operations/Relational Operator', [sub '/7 comparators'], 'Operator', '>=', 'Position', [270 60 310 190]);
add_block('simulink/Signal Attributes/Data Type Conversion', [sub '/to double'], 'OutDataTypeStr', 'double', 'Position', [340 110 390 140]);
add_block('simulink/Math Operations/Sum', [sub '/thermometer count'], 'Inputs', '+', 'Position', [420 110 450 140]);
add_block('simulink/Math Operations/Gain', [sub '/x2'], 'Gain', '2', 'Position', [490 190 530 220]);
add_block('simulink/Math Operations/Bias', [sub '/-7'], 'Bias', '-7', 'Position', [560 190 600 220]);
add_block('simulink/Math Operations/Gain', [sub '/Vunit'], 'Gain', f(p.Vunit), 'Position', [630 190 690 220]);
add_line(sub, 'y/1', 'y + noise/1'); add_line(sub, 'comparator noise/1', 'y + noise/2');
add_line(sub, 'y + noise/1', '7 comparators/1'); add_line(sub, 'thresholds + offsets/1', '7 comparators/2');
add_line(sub, '7 comparators/1', 'to double/1'); add_line(sub, 'to double/1', 'thermometer count/1');
add_line(sub, 'thermometer count/1', 'level/1'); add_line(sub, 'thermometer count/1', 'x2/1');
add_line(sub, 'x2/1', '-7/1'); add_line(sub, '-7/1', 'Vunit/1'); add_line(sub, 'Vunit/1', 'q/1');
note(sub, sprintf('Sampled at n*Ts. Thresholds at y (V): %s; comparator noise %.3g mV rms', mat2str(thr, 4), n.cmpNoiseRms_V*1e3), [20 250 700 270]);
L('Sample at n Ts/1', 'Quantizer (7 comparators)/1');
% ELD path: previous nominal code
add_block('simulink/Discrete/Unit Delay', [name '/q[n-1] (ELD DAC)'], 'SampleTime', ts, 'InitialCondition', f(p.dacInitial), ...
    'Orientation', 'left', 'Position', [1150 300 1200 330]);
L('Quantizer (7 comparators)/2', 'q[n-1] (ELD DAC)/1'); L('q[n-1] (ELD DAC)/1', 'Active summer/4');
% ---------- DWA + unit DAC + NRZ ----------
sub = [name '/DWA and unit DAC'];
add_block('simulink/Ports & Subsystems/Subsystem', sub, 'Position', [1210 380 1340 430]);
delete_line(sub, 'In1/1', 'Out1/1'); set_param([sub '/In1'], 'Name', 'level'); set_param([sub '/Out1'], 'Name', 'dac');
dwa(sub, w, n.DWA, p.Vunit);
L('Quantizer (7 comparators)/1', 'DWA and unit DAC/1');
sub = [name '/NRZ DAC (update n Ts + ELD)'];
add_block('simulink/Ports & Subsystems/Subsystem', sub, 'Position', [900 380 1060 430], 'Orientation', 'left');
delete_line(sub, 'In1/1', 'Out1/1'); set_param([sub '/In1'], 'Name', 'dac code value'); set_param([sub '/Out1'], 'Name', 'dac(t)');
add_block('simulink/Discrete/Zero-Order Hold', [sub '/update at n Ts + delay'], 'SampleTime', dacTs, 'Position', [100 40 160 70]);
add_block('simulink/Discrete/Unit Delay', [sub '/previous level'], 'SampleTime', dacTs, 'InitialCondition', f(p.dacInitial), 'Position', [200 110 250 140]);
add_block('simulink/Sources/Random Number', [sub '/edge jitter dt'], 'Mean', '0', 'Variance', f(n.jitterRms_s^2), ...
    'Seed', num2str(n.seed + 2), 'SampleTime', dacTs, 'Position', [200 180 250 210]);
add_block('simulink/User-Defined Functions/Fcn', [sub '/area error'], 'Expr', sprintf('u(1)+(u(2)-u(1))*u(3)/(%s)', num2str(Ts, 17)), ...
    'Position', [360 60 520 100]);
add_block('simulink/Signal Routing/Mux', [sub '/mux'], 'Inputs', '3', 'Position', [310 40 315 200]);
add_line(sub, 'dac code value/1', 'update at n Ts + delay/1'); add_line(sub, 'update at n Ts + delay/1', 'previous level/1');
add_line(sub, 'update at n Ts + delay/1', 'mux/1'); add_line(sub, 'previous level/1', 'mux/2'); add_line(sub, 'edge jitter dt/1', 'mux/3');
add_line(sub, 'mux/1', 'area error/1'); add_line(sub, 'area error/1', 'dac(t)/1');
note(sub, sprintf(['NRZ level changes at n*Ts + %.3g Ts (sampling at n*Ts). Edge jitter %.3g ps rms is applied\n' ...
    'as the same pulse-area error spread over the next period: d + (d_prev - d)*dt/Ts.'], p.delay + n.delayError_Ts, n.jitterRms_s*1e12), [20 240 620 280]);
L('DWA and unit DAC/1', 'NRZ DAC (update n Ts + ELD)/1'); L('NRZ DAC (update n Ts + ELD)/1', 'u + noise - dac/3');
% ---------- logging ----------
add_block('simulink/Sinks/To Workspace', [name '/code_log'], 'VariableName', 'code_log', 'SaveFormat', 'Array', ...
    'SampleTime', ts, 'Position', [1400 180 1470 200]);
L('Quantizer (7 comparators)/1', 'code_log/1');
add_block('simulink/Signal Routing/Mux', [name '/states'], 'Inputs', '3', 'Position', [1400 250 1405 320]);
add_block('simulink/Discrete/Zero-Order Hold', [name '/sample states'], 'SampleTime', ts, 'Position', [1430 270 1470 300]);
add_block('simulink/Sinks/To Workspace', [name '/state_log'], 'VariableName', 'state_log', 'SaveFormat', 'Array', ...
    'SampleTime', ts, 'Position', [1500 275 1570 295]);
for j = 1:3, L(sprintf('Integrator %d (active-RC, OTA%d)/1', j, j), sprintf('states/%d', j)); end
L('states/1', 'sample states/1'); L('sample states/1', 'state_log/1');
note(name, sprintf(['CT 3rd-order CIFF SDM | active-RC | 3-bit NRZ DAC | fs %.2f MHz | OSR %d | ELD %.2f Ts | active summation | preset: %s\n' ...
    'R = [%.4g %.4g %.4g] ohm, C = [%.4g %.4g %.4g] pF per side (x RCscale %g); k = [%.4g %.4g %.4g], c = [%.4g %.4g %.4g], eld %.4g\n' ...
    'OTA GBW [%s] MHz, A0 [%s] dB, Cp [%s] pF, Vlin [%s] mV, noise [%s] nV/rtHz | resistor noise %d | DWA %d, mismatch %.3g | jitter %.3g ps'], ...
    p.fs/1e6, p.OSR, p.delay, p.preset, R, p.C*1e12, n.RCscale, p.k, p.c, p.eld, num2str(n.GBW_Hz/1e6), num2str(n.A0_dB), ...
    num2str(n.Cp_F*1e12), num2str(n.Vlin_V*1e3), num2str(n.otaNoise_VrtHz*1e9), n.resistorNoise, n.DWA, n.dacMismatchSigma, ...
    n.jitterRms_s*1e12), [30 20 1200 80]);
save_system(name, file);
model = name;
end

function integrator(sub, j, R, C, n, p)
f = @(x) mat2str(x, 17);
add_block('built-in/Inport', [sub '/in'], 'Position', [20 43 50 57]);
add_block('built-in/Inport', [sub '/OTA noise en'], 'Position', [20 223 50 237]);
add_block('built-in/Outport', [sub '/V'], 'Position', [820 103 850 117]);
if j == 1, G = 2/R; else, G = 1/R; end          % resistors on the virtual node (int1: Rin and Rdac)
if isinf(n.GBW_Hz(j))
    % ideal OTA: virtual node held, C dV/dt = in/R
    add_block('simulink/Math Operations/Gain', [sub '/inv(R C)'], 'Gain', f(1/(R*C)), 'Position', [300 35 380 65]);
    add_block('simulink/Continuous/Integrator', [sub '/V (output)'], 'Position', [560 95 600 125]);
    add_block('simulink/Sinks/Terminator', [sub '/unused en'], 'Position', [120 220 140 240]);
    add_line(sub, 'in/1', 'inv(R C)/1'); add_line(sub, 'inv(R C)/1', 'V (output)/1', 'autorouting', 'on');
    add_line(sub, 'V (output)/1', 'V/1'); add_line(sub, 'OTA noise en/1', 'unused en/1');
    txt = sprintf('Ideal OTA: C dV/dt = in/R | R = %.5g ohm, C = %.5g pF', R, C*1e12);
else
    wu = 2*pi*n.GBW_Hz(j); cp = n.Cp_F(j); invA = 10^(-n.A0_dB(j)/20);
    add_block('simulink/Math Operations/Gain', [sub '/inv R'], 'Gain', f(1/R), 'Position', [100 35 160 65]);
    add_block('simulink/Math Operations/Gain', [sub '/-sum(G_i)'], 'Gain', f(-G), 'Orientation', 'left', 'Position', [280 150 340 180]);
    add_block('simulink/Math Operations/Gain', [sub '/-C'], 'Gain', f(-C), 'Orientation', 'left', 'Position', [280 290 330 320]);
    add_block('simulink/Math Operations/Sum', [sub '/KCL at virtual node'], 'Inputs', '+++', 'Position', [200 30 225 130]);
    add_block('simulink/Math Operations/Gain', [sub '/inv(C+Cp)'], 'Gain', f(1/(C + cp)), 'Position', [250 65 310 95]);
    add_block('simulink/Continuous/Integrator', [sub '/E (virtual node)'], 'Position', [340 65 380 95]);
    add_block('simulink/Math Operations/Gain', [sub '/inv A0'], 'Gain', f(invA), 'Orientation', 'left', 'Position', [600 180 650 210]);
    add_block('simulink/Math Operations/Sum', [sub '/E + en - V over A0'], 'Inputs', '++-', 'Position', [420 60 445 250]);
    if isfinite(n.Vlin_V(j))
        add_block('simulink/User-Defined Functions/Fcn', [sub '/input stage tanh'], ...
            'Expr', sprintf('%s*tanh(u(1)/%s)', num2str(n.Vlin_V(j), 17), num2str(n.Vlin_V(j), 17)), 'Position', [470 90 570 130]);
    else
        add_block('simulink/Math Operations/Gain', [sub '/input stage tanh'], 'Gain', '1', 'Position', [470 90 570 130]);
    end
    add_block('simulink/Math Operations/Gain', [sub '/2 pi GBW'], 'Gain', f(wu), 'Position', [600 95 660 125]);
    add_block('simulink/Continuous/Integrator', [sub '/V (output)'], 'Position', [700 95 740 125]);
    add_line(sub, 'in/1', 'inv R/1'); add_line(sub, 'inv R/1', 'KCL at virtual node/1');
    add_line(sub, 'KCL at virtual node/1', 'inv(C+Cp)/1'); add_line(sub, 'inv(C+Cp)/1', 'E (virtual node)/1');
    add_line(sub, 'E (virtual node)/1', 'E + en - V over A0/1'); add_line(sub, 'OTA noise en/1', 'E + en - V over A0/2', 'autorouting', 'on');
    add_line(sub, 'E + en - V over A0/1', 'input stage tanh/1'); add_line(sub, 'input stage tanh/1', '2 pi GBW/1');
    add_line(sub, '2 pi GBW/1', 'V (output)/1'); add_line(sub, 'V (output)/1', 'V/1');
    add_line(sub, 'V (output)/1', 'inv A0/1', 'autorouting', 'on'); add_line(sub, 'inv A0/1', 'E + en - V over A0/3', 'autorouting', 'on');
    add_line(sub, 'E (virtual node)/1', '-sum(G_i)/1', 'autorouting', 'on'); add_line(sub, '-sum(G_i)/1', 'KCL at virtual node/2', 'autorouting', 'on');
    add_line(sub, '2 pi GBW/1', '-C/1', 'autorouting', 'on'); add_line(sub, '-C/1', 'KCL at virtual node/3', 'autorouting', 'on');
    txt = sprintf(['(C+Cp) dE/dt = in/R - E*sum(1/R_i) - C dV/dt ;  dV/dt = 2 pi GBW * f(E + en - V over A0)\n' ...
        'R = %.5g ohm, C = %.5g pF, Cp = %.3g pF, sum(1/R_i) = %.4g S, GBW = %.4g MHz, A0 = %g dB, Vlin = %.4g mV'], ...
        R, C*1e12, cp*1e12, G, n.GBW_Hz(j)/1e6, n.A0_dB(j), n.Vlin_V(j)*1e3);
end
if j == 1, txt = [txt sprintf('\nin = u + (Rin+Rdac noise) - dac(t); Rin = Rdac = %.5g ohm (DAC: 7 units of %.5g ohm)', R, 7*R)]; end
note(sub, txt, [20 340 820 390]);
end

function noiseblk(model, nm, S1, tn, seed, pos)
% one-sided PSD S1 (V^2/Hz) -> Band-Limited White Noise 'noise power' S1/2, held for tn
add_block('simulink/Sources/Band-Limited White Noise', [model '/' nm], 'Cov', mat2str(S1/2, 17), ...
    'Ts', mat2str(tn, 17), 'seed', num2str(seed), 'Position', pos);
end

function s = bw(x)
if isinf(x), s = 'ideal'; else, s = sprintf('%.3g MHz', x/1e6); end
end

function note(sys, txt, pos)
a = Simulink.Annotation(sys, txt); a.Position = pos; a.FontSize = 11;
end

function dwa(sub, w, useDWA, vunit)
add_block('simulink/Sources/Constant', [sub '/unit weights w'], 'Value', mat2str(w(:), 17), 'Position', [30 110 150 140]);
add_block('simulink/Sources/Constant', [sub '/DWA on'], 'Value', num2str(double(useDWA)), 'Position', [30 170 80 200]);
add_block('simulink/Sources/Constant', [sub '/Vunit'], 'Value', num2str(vunit, 17), 'Position', [30 230 80 260]);
blk = [sub '/DWA pointer + unit selection'];
add_block('simulink/User-Defined Functions/MATLAB Function', blk, 'Position', [220 40 400 260]);
ch = sfroot().find('-isa', 'Stateflow.EMChart', 'Path', blk);
ch.Script = sprintf(['function [dac, sel] = f(level, w, dwaOn, vunit)\n' ...
    '%% 7 unit elements, each +1 (selected) or -1. DWA: rotate a pointer by the code.\n' ...
    'persistent ptr\nif isempty(ptr), ptr = 0; end\nsel = -ones(7,1);\nk = round(level);\n' ...
    'for i = 0:k-1\n  if dwaOn > 0, idx = mod(ptr + i, 7) + 1; else, idx = i + 1; end\n  sel(idx) = 1;\nend\n' ...
    'if dwaOn > 0, ptr = mod(ptr + k, 7); end\n' ...
    'dac = vunit*sum(w .* sel);   %% w normalised to mean 1 -> ideal levels (-7:2:7)*vunit\nend\n']);
add_line(sub, 'level/1', 'DWA pointer + unit selection/1');
add_line(sub, 'unit weights w/1', 'DWA pointer + unit selection/2');
add_line(sub, 'DWA on/1', 'DWA pointer + unit selection/3');
add_line(sub, 'Vunit/1', 'DWA pointer + unit selection/4');
add_line(sub, 'DWA pointer + unit selection/1', 'dac/1');
add_block('simulink/Sinks/Terminator', [sub '/unit states'], 'Position', [460 150 480 170]);
add_line(sub, 'DWA pointer + unit selection/2', 'unit states/1');
note(sub, sprintf('Unit weights (mean 1): %s', mat2str(w(:).', 5)), [20 290 600 310]);
end
