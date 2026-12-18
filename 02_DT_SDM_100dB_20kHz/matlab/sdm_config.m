function cfg = sdm_config()
% Project conventions: all reported analog voltages are DIFFERENTIAL.
cfg.order = 3;
cfg.bits = 3;
cfg.nlev = 2^cfg.bits;
cfg.OSR = 128;
cfg.BW = 20e3;
cfg.fs = 2*cfg.OSR*cfg.BW;
cfg.Vref = 0.8;                 % outer feedback DAC level, +/- Vref
cfg.Vunit = cfg.Vref/(cfg.nlev-1); % native toolbox code unit -> volts
cfg.inputPeakV = 0.4;
cfg.N = 2^18;
cfg.warmup = 2^14;
cfg.toneBin = 51;               % 996.09375 Hz; exact coherent tone
cfg.phase = 0.173;
cfg.HinfCandidates = [1.5 2 2.5 3 4];
cfg.designSQNR = 113;
cfg.stateDesignPeakV = 0.35;     % scaling target, not a device guarantee
cfg.stateLimitV = 0.45;         % provisional differential state clip limit
cfg.seed = 521521;
cfg.outputDir = fullfile(fileparts(mfilename('fullpath')), 'results');
end
