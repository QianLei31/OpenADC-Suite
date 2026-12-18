function model = build_dt_slx(p, name)
% Build dt_sdm3_full.slx from dt_sim_params (all values written into the
% blocks, so the saved model is self-contained and readable).
% Top level:  Input (+jitter, +sampler nonlinearity) -> Input noise ->
%   Integrator 1 (SC, two-phase one-pole OTA) -> Integrator 2 -> Integrator 3
%   -> Feedforward summer (+ direct input) -> Quantizer (7 comparators)
%   -> DWA and unit DAC -> back to Integrator 1.   Discrete, one step = Ts.
if nargin < 1, p = dt_sim_params(); end
if nargin < 2, name = 'dt_sdm3_full'; end
here = fileparts(mfilename('fullpath'));
n = p.ni; Ts = p.Ts; ts = num2str(Ts, 17);
f = @(x) mat2str(x, 17);
% ---- derived quantities ----
cfg.fs = p.fs;
ni = struct('A0dB', n.A0dB, 'GBW_Hz', n.GBW_Hz, 'GBWHold_Hz', n.GBWHold_Hz, 'CpOverCi', n.CpOverCi, ...
    'integrationTime', n.integrationTime, 'holdTime', n.holdTime, 'settlingResidual', 0, 'SRdiffVperUs', Inf);
sc = sdm_sc1_coeffs(p.ABCD, cfg, ni);         % exact two-phase SC solution (matlab/)
kB = 1.380649e-23; T = n.temperatureC + 273.15;
sigmaKTC = sqrt(2*kB*T/n.Cs)*n.ktcFactor;     % per sample, differential
sigmaIn = hypot(sigmaKTC, n.otaInbandRmsV*sqrt(p.OSR));
w = 1 + n.dacMismatchSigma*randn(RandStream('mt19937ar', 'Seed', n.seed + 1), 7, 1);
if isfield(n, 'dacWeights') && ~isempty(n.dacWeights), w = n.dacWeights(:); end   % explicit weights
w = w/mean(w);
thr = (-6:2:6)*p.Vunit + n.cmpOffset_V;
assert(all(diff(thr) > 0), 'comparator offsets reorder the thresholds');

if bdIsLoaded(name), close_system(name, 0); end
file = fullfile(here, [name '.slx']);
if exist(file, 'file'), load_system(file); Simulink.BlockDiagram.deleteContents(name); else, new_system(name); end
load_system('simulink');
set_param(name, 'Solver', 'FixedStepDiscrete', 'FixedStep', ts, ...
    'StopTime', num2str((p.N + p.warmup - 1)*Ts, 17), 'ReturnWorkspaceOutputs', 'on', ...
    'SaveOutput', 'off', 'SaveTime', 'off', 'SaveState', 'off');
L = @(a, b) add_line(name, a, b, 'autorouting', 'on');

% ---------- Input: sampled sine + clock jitter + sampler nonlinearity ----------
sub = sys(name, 'Input sampling', [40 160 190 230], 0, 1);
add_block('simulink/Sources/Sine Wave', [sub '/Sine'], 'SineType', 'Time based', 'Amplitude', f(p.amp), ...
    'Frequency', f(2*pi*p.fin), 'Phase', f(p.phase), 'SampleTime', ts, 'Position', [30 30 70 60]);
add_block('simulink/Sources/Sine Wave', [sub '/Slope du_dt'], 'SineType', 'Time based', 'Amplitude', f(p.amp*2*pi*p.fin), ...
    'Frequency', f(2*pi*p.fin), 'Phase', f(p.phase + pi/2), 'SampleTime', ts, 'Position', [30 100 70 130]);
add_block('simulink/Sources/Random Number', [sub '/Clock jitter dt'], 'Mean', '0', 'Variance', f(n.jitterRms_s^2), ...
    'Seed', num2str(n.seed + 11), 'SampleTime', ts, 'Position', [30 160 70 190]);
add_block('simulink/Math Operations/Product', [sub '/Jitter error'], 'Position', [120 110 150 180]);
add_block('simulink/Math Operations/Sum', [sub '/Jittered sample'], 'Inputs', '++', 'Position', [200 35 225 125]);
add_block('simulink/User-Defined Functions/Fcn', [sub '/Sampler nonlinearity'], ...
    'Expr', sprintf('u(1)+(%s)*u(1)^3', num2str(n.samplerA3, 17)), 'Position', [260 60 380 100]);
add_line(sub, 'Slope du_dt/1', 'Jitter error/1'); add_line(sub, 'Clock jitter dt/1', 'Jitter error/2');
add_line(sub, 'Sine/1', 'Jittered sample/1'); add_line(sub, 'Jitter error/1', 'Jittered sample/2');
add_line(sub, 'Jittered sample/1', 'Sampler nonlinearity/1'); add_line(sub, 'Sampler nonlinearity/1', 'u/1');
note(sub, sprintf('u[n] = A sin(2 pi fin n Ts + phi), A = %.5f V, fin = %.2f Hz\njitter %.3g ps rms (first order: du/dt * dt); a3 = %.3g V^-2', ...
    p.amp, p.fin, n.jitterRms_s*1e12, n.samplerA3), [20 220 400 260]);

% ---------- Input-referred sampled noise (kT/C + OTA1) ----------
add_block('simulink/Sources/Random Number', [name '/kTC + OTA1 noise'], 'Mean', '0', 'Variance', f(sigmaIn^2), ...
    'Seed', num2str(n.seed + 3), 'SampleTime', ts, 'Position', [40 290 120 330]);

% ---------- Integrator 1: SC, two-phase one-pole OTA ----------
sub = sys(name, 'Integrator 1 (SC, OTA1)', [260 170 420 250], 3, 1);
set_param([sub '/in1'], 'Name', 'u'); set_param([sub '/in2'], 'Name', 'noise'); set_param([sub '/in3'], 'Name', 'dac');
add_block('simulink/Math Operations/Sum', [sub '/u + noise - dac'], 'Inputs', '++-', 'Position', [100 40 125 140]);
add_block('simulink/Math Operations/Gain', [sub '/a1 = Cs over Ci'], 'Gain', f(p.a1), 'Position', [160 75 220 105]);
add_block('simulink/Discrete/Discrete State-Space', [sub '/Two-phase SC transfer'], 'A', f(sc.F), 'B', f(sc.G), ...
    'C', '[1 0]', 'D', '0', 'InitialCondition', '[0;0]', 'SampleTime', ts, 'Position', [260 65 380 115]);
add_line(sub, 'u/1', 'u + noise - dac/1'); add_line(sub, 'noise/1', 'u + noise - dac/2'); add_line(sub, 'dac/1', 'u + noise - dac/3');
add_line(sub, 'u + noise - dac/1', 'a1 = Cs over Ci/1'); add_line(sub, 'a1 = Cs over Ci/1', 'Two-phase SC transfer/1');
add_line(sub, 'Two-phase SC transfer/1', 'x1/1');
note(sub, sprintf(['State [x1; vx]: x1 = integrator output, vx = unsettled virtual node (charge memory).\n' ...
    'Exact two-phase one-pole OTA solution (matlab/sdm_sc1_coeffs.m): A0 = %g dB, GBW = %.3g MHz, Cp/Ci = %g,\n' ...
    't_int = %g ns. Ideal OTA -> x1[n+1] = x1 + a1*(u - dac).'], n.A0dB, n.GBW_Hz/1e6, n.CpOverCi, n.integrationTime*1e9), [20 160 560 210]);

% ---------- Integrators 2 and 3 (delaying accumulators) ----------
coef = [p.a21 p.a32]; leak = [n.leak2 n.leak3];
for j = 2:3
    sub = sys(name, sprintf('Integrator %d', j), [290 + 190*(j-1) 170 430 + 190*(j-1) 230], 1, 1);
    set_param([sub '/in1'], 'Name', 'x_prev'); set_param([sub '/out1'], 'Name', sprintf('x%d', j));
    add_block('simulink/Math Operations/Gain', [sub '/coefficient'], 'Gain', f(coef(j-1)), 'Position', [90 40 150 70]);
    add_block('simulink/Math Operations/Sum', [sub '/accumulate'], 'Inputs', '++', 'Position', [190 45 215 95]);
    add_block('simulink/Discrete/Unit Delay', [sub '/z^-1'], 'InitialCondition', '0', 'SampleTime', ts, 'Position', [250 55 290 85]);
    add_block('simulink/Math Operations/Gain', [sub '/1 - leak'], 'Gain', f(1 - leak(j-1)), 'Orientation', 'left', 'Position', [200 120 250 150]);
    add_line(sub, 'x_prev/1', 'coefficient/1'); add_line(sub, 'coefficient/1', 'accumulate/1');
    add_line(sub, 'accumulate/1', 'z^-1/1'); add_line(sub, 'z^-1/1', sprintf('x%d/1', j));
    add_line(sub, 'z^-1/1', '1 - leak/1', 'autorouting', 'on'); add_line(sub, '1 - leak/1', 'accumulate/2', 'autorouting', 'on');
    note(sub, sprintf('x%d[n+1] = (1-leak) x%d[n] + %.6g x%d[n]', j, j, coef(j-1), j-1), [20 170 330 190]);
end

% ---------- Feedforward summer ----------
add_block('simulink/Math Operations/Gain', [name '/c1'], 'Gain', f(p.c(1)), 'Position', [470 290 520 320]);
add_block('simulink/Math Operations/Gain', [name '/c2'], 'Gain', f(p.c(2)), 'Position', [660 290 710 320]);
add_block('simulink/Math Operations/Gain', [name '/c3'], 'Gain', f(p.c(3)), 'Position', [850 290 900 320]);
add_block('simulink/Math Operations/Gain', [name '/d0 direct input'], 'Gain', f(p.d0), 'Position', [240 380 300 410]);
add_block('simulink/Math Operations/Sum', [name '/Feedforward summer'], 'Inputs', '++++', 'Position', [950 330 980 430]);

% ---------- Quantizer: 7 comparators ----------
sub = sys(name, 'Quantizer (7 comparators)', [1030 350 1170 410], 1, 2);
set_param([sub '/in1'], 'Name', 'y'); set_param([sub '/out1'], 'Name', 'level'); set_param([sub '/out2'], 'Name', 'q');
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
note(sub, sprintf('Thresholds (V, at y): %s\ncomparator noise %.3g uV rms', mat2str(thr, 4), n.cmpNoiseRms_V*1e6), [20 250 600 280]);

% ---------- DWA and unit DAC ----------
sub = sys(name, 'DWA and unit DAC', [1030 470 1170 530], 1, 1);
set_param([sub '/in1'], 'Name', 'level'); set_param([sub '/out1'], 'Name', 'dac');
dwa(sub, w, n.DWA, p.Vunit);

% ---------- wiring ----------
L('Input sampling/1', 'Integrator 1 (SC, OTA1)/1'); L('kTC + OTA1 noise/1', 'Integrator 1 (SC, OTA1)/2');
L('DWA and unit DAC/1', 'Integrator 1 (SC, OTA1)/3');
L('Integrator 1 (SC, OTA1)/1', 'Integrator 2/1'); L('Integrator 2/1', 'Integrator 3/1');
L('Integrator 1 (SC, OTA1)/1', 'c1/1'); L('Integrator 2/1', 'c2/1'); L('Integrator 3/1', 'c3/1');
L('Input sampling/1', 'd0 direct input/1');
L('c1/1', 'Feedforward summer/1'); L('c2/1', 'Feedforward summer/2'); L('c3/1', 'Feedforward summer/3');
L('d0 direct input/1', 'Feedforward summer/4');
L('Feedforward summer/1', 'Quantizer (7 comparators)/1'); L('Quantizer (7 comparators)/1', 'DWA and unit DAC/1');
% ---------- logging ----------
logs = {'code_log', 'Quantizer (7 comparators)/1', [1250 350 1320 370]; 'y_log', 'Feedforward summer/1', [1250 420 1320 440]; ...
    'dac_log', 'DWA and unit DAC/1', [1250 480 1320 500]};
for k = 1:size(logs, 1)
    add_block('simulink/Sinks/To Workspace', [name '/' logs{k,1}], 'VariableName', logs{k,1}, 'SaveFormat', 'Array', ...
        'SampleTime', ts, 'Position', logs{k,3});
    L(logs{k,2}, [logs{k,1} '/1']);
end
add_block('simulink/Signal Routing/Mux', [name '/states'], 'Inputs', '3', 'Position', [1250 540 1255 600]);
add_block('simulink/Sinks/To Workspace', [name '/state_log'], 'VariableName', 'state_log', 'SaveFormat', 'Array', ...
    'SampleTime', ts, 'Position', [1290 555 1360 585]);
L('Integrator 1 (SC, OTA1)/1', 'states/1'); L('Integrator 2/1', 'states/2'); L('Integrator 3/1', 'states/3');
L('states/1', 'state_log/1');
note(name, sprintf(['DT 3rd-order CIFF SC SDM | 3-bit | OSR %d | fs %.2f MHz | Vref +/-%.1f V diff | preset: %s\n' ...
    'ABCD = lowpower_model.mat (circuit): a1 %.3g, a21 %.4g, a32 %.4g, c = [%.4g %.4g %.4g], d0 %g | Cs/Ci = %g/%g pF\n' ...
    'Input noise per sample %.3g uV (kT/C %.3g uV + OTA1); DAC mismatch %.3g, DWA %d; jitter %.3g ps'], ...
    p.OSR, p.fs/1e6, p.Vref, p.preset, p.a1, p.a21, p.a32, p.c, p.d0, p.Cs_pF, p.Ci_pF, sigmaIn*1e6, sigmaKTC*1e6, ...
    n.dacMismatchSigma, n.DWA, n.jitterRms_s*1e12), [40 20 900 80]);
save_system(name, fullfile(here, [name '.slx']));
model = name;
end

function sub = sys(model, nm, pos, nin, nout)
% empty subsystem with nin inports / nout outports (named in1.., out1..)
sub = [model '/' nm];
add_block('simulink/Ports & Subsystems/Subsystem', sub, 'Position', pos);
delete_line(sub, 'In1/1', 'Out1/1'); delete_block([sub '/In1']); delete_block([sub '/Out1']);
names = {'u'};
for k = 1:nin
    add_block('built-in/Inport', sprintf('%s/in%d', sub, k), 'Position', [20 40 + 60*(k-1) 50 54 + 60*(k-1)]);
end
for k = 1:nout
    add_block('built-in/Outport', sprintf('%s/out%d', sub, k), 'Position', [720 60 + 60*(k-1) 750 74 + 60*(k-1)]);
end
if nin == 0 && nout == 1
    set_param([sub '/out1'], 'Name', names{1});
elseif nout == 1 && nin == 3
    set_param([sub '/out1'], 'Name', 'x1');
end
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
