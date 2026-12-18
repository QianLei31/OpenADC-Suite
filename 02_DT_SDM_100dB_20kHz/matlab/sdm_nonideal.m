function ni = sdm_nonideal()
% Explicit behavioral approximations; not a replacement for switched noise.
ni.Cs = Inf;                    % per-side sampling capacitance [F]
ni.temperatureC = 27;
ni.otaInbandRmsV = 0;           % imposed equivalent white input noise
ni.firstStageModel = 'sc_onepole'; % two-phase charge-conserving one-pole OTA
ni.A0dB = Inf;                  % OTA open-loop DC gain, dB
ni.GBW_Hz = Inf;                % A0*fp, effective loaded OTA gain-bandwidth
ni.GBWHold_Hz = NaN;            % NaN: same GBW as integration phase
ni.CpOverCi = 0.1;              % virtual-node parasitic / integrating capacitor
ni.holdTime = NaN;              % NaN: 1/fs - integrationTime
ni.beta = 0.6;                 % legacy_proxy only; SC model computes both betas
ni.settlingResidual = 0;        % legacy_proxy only; avoid double-counting GBW
ni.SRdiffVperUs = Inf;
ni.integrationTime = 85e-9;
ni.stateLimitV = Inf;
ni.dacMismatchSigma = 0;
ni.DWA = false;
ni.seed = 1;
end
