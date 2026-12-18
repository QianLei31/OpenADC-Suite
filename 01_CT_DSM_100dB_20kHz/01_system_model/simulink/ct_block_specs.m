function ct_block_specs()
% GBW / A0 requirements of OTA2, OTA3 and the active summer, with OTA1 = OTA1-CT v2
% behavioural model (GBW 17.6 MHz, A0 93 dB, Vlin 67 mV), Rin 5.1k, noiseless.
% Simulink ct_sdm3_full, -2 dBFS, 4375 Hz, N 8192, power average over 4 input phases.
here = fileparts(mfilename('fullpath')); out = fullfile(here, 'results');
fid = fopen(fullfile(out, 'block_specs.txt'), 'w');
lg = @(varargin) [fprintf(varargin{:}), fprintf(fid, varargin{:})];
lg('%s  OTA1 = v2 model, Rin 5.1k, noiseless, 4 phases power average\n', datestr(now));
base = ct_sim_params('circuit_v2'); base.ni.resistorNoise = false; base.ni.otaNoise_VrtHz(:) = 0;
cases = {'reference: OTA2/3 ideal, summer ideal', struct();
    'OTA2 GBW 10 MHz A0 60 dB', struct('GBW_Hz', [17.6e6 10e6 Inf], 'A0_dB', [93 60 Inf]);
    'OTA2 GBW 5 MHz A0 60 dB', struct('GBW_Hz', [17.6e6 5e6 Inf], 'A0_dB', [93 60 Inf]);
    'OTA2 GBW 2 MHz A0 60 dB', struct('GBW_Hz', [17.6e6 2e6 Inf], 'A0_dB', [93 60 Inf]);
    'OTA2 GBW 10 MHz A0 40 dB', struct('GBW_Hz', [17.6e6 10e6 Inf], 'A0_dB', [93 40 Inf]);
    'OTA3 GBW 5 MHz A0 60 dB', struct('GBW_Hz', [17.6e6 Inf 5e6], 'A0_dB', [93 Inf 60]);
    'OTA3 GBW 2 MHz A0 60 dB', struct('GBW_Hz', [17.6e6 Inf 2e6], 'A0_dB', [93 Inf 60]);
    'OTA3 GBW 1 MHz A0 60 dB', struct('GBW_Hz', [17.6e6 Inf 1e6], 'A0_dB', [93 Inf 60]);
    'OTA3 GBW 2 MHz A0 40 dB', struct('GBW_Hz', [17.6e6 Inf 2e6], 'A0_dB', [93 Inf 40]);
    'summer bandwidth 50 MHz', struct('sumBW_Hz', 50e6);
    'summer bandwidth 20 MHz', struct('sumBW_Hz', 20e6);
    'summer bandwidth 10 MHz', struct('sumBW_Hz', 10e6);
    'summer bandwidth 5 MHz', struct('sumBW_Hz', 5e6);
    'combined: OTA2 5M/60, OTA3 2M/60, summer 20 MHz', struct('GBW_Hz', [17.6e6 5e6 2e6], 'A0_dB', [93 60 60], 'sumBW_Hz', 20e6)};
phases = [0 0.7 1.4 2.1];
for k = 1:size(cases, 1)
    acc = [0 0]; s = zeros(size(phases)); ov = 0;
    for j = 1:numel(phases)
        p = base; p.phase = phases(j); f = fieldnames(cases{k, 2});
        for i = 1:numel(f), p.ni.(f{i}) = cases{k, 2}.(f{i}); end
        r = run_ct_slx(p); s(j) = r.m.SNDR; acc = acc + [r.m.signalRms^2 r.m.NDrms^2];
        ov = max(ov, max(abs(r.states(:))));
    end
    lg('%-48s avg %6.2f dB  %s  max state %.3f V\n', cases{k, 1}, 10*log10(acc(1)/acc(2)), mat2str(s, 4), ov);
end
fclose(fid);
end
