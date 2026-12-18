function results = run_sdm_model()
% RUN_SDM_MODEL Reproducible system model, requires installed Delta-Sigma
% Toolbox + Control System Toolbox. Run from this folder or add it to path.
cfg=sdm_config();
assert(exist('synthesizeNTF','file')>0 && exist('realizeNTF','file')>0, ...
    'Delta-Sigma Toolbox must be on the MATLAB path.');
if ~exist(cfg.outputDir,'dir'), mkdir(cfg.outputDir); end
fprintf('MATLAB %s; %d-bit, order %d, OSR %d, fs %.3f MHz\n', ...
    version,cfg.bits,cfg.order,cfg.OSR,cfg.fs/1e6);
ni=sdm_nonideal(); ni.seed=cfg.seed;
% Reproduce the original baseline/proxy report. For explicit A0/GBW use
% run_first_stage_sweep, whose default model is sc_onepole.
ni.firstStageModel='legacy_proxy';
scan=cfg; scan.N=2^17; scan.toneBin=25;
rows=[]; candidates=cell(size(cfg.HinfCandidates));
for j=1:numel(cfg.HinfCandidates)
    H=cfg.HinfCandidates(j);
    ntf=synthesizeNTF(cfg.order,cfg.OSR,0,H,0); % all zeros exactly at DC
    [a,g,b,c]=realizeNTF(ntf,'CIFF');
    ABCD=stuffABCD(a,g,b,c,'CIFF');
    [realized,stf]=calculateTF(ABCD);
    z=exp(2i*pi*linspace(0.0001,0.5,2000));
    assert(max(abs(evalTF(realized,z)-evalTF(ntf,z)))<1e-7);
    assert(max(abs(evalTF(stf,z)-1))<1e-7);
    [s,m]=one_run(ABCD,scan,ni,cfg.inputPeakV,scan.toneBin);
    [sh,mh]=one_run(ABCD,scan,ni,0.56,scan.toneBin);
    rows=[rows; H,m.sndrDB,mh.sndrDB,s.overloadCount,sh.overloadCount, ...
        max(s.statePeakV),max(sh.statePeakV)]; %#ok<AGROW>
    candidates{j}=ABCD;
    fprintf('Hinf=%.2f: target %.2f dB, 0.56V %.2f dB, overflows %d/%d\n', ...
        H,m.sndrDB,mh.sndrDB,s.overloadCount,sh.overloadCount);
end
candidateTable=array2table(rows,'VariableNames',{'Hinf','SNDR_0p4V_dB', ...
    'SNDR_0p56V_dB','Overload_0p4V','Overload_0p56V','StateMax_0p4V_V','StateMax_0p56V_V'});
writetable(candidateTable,fullfile(cfg.outputDir,'ntf_candidates.csv'));
eligible=find(rows(:,2)>=cfg.designSQNR & rows(:,3)>=cfg.designSQNR & ...
    rows(:,4)==0 & rows(:,5)==0,1,'first');
assert(~isempty(eligible),'No candidate passes SQNR and headroom screening.');
ABCD0=candidates{eligible}; cfg.selectedHinf=rows(eligible,1);
test_sdm_model(cfg,ABCD0);

% State scaling by a diagonal similarity transform, including warm-up peaks.
% Calibrate on multiple frequencies/amplitudes and DC, not only the target sine.
peak=zeros(1,3);
for amplitude=[0.04 0.2 0.4 0.56]
    for bin=[25 249 499]
        [s,~]=one_run(ABCD0,scan,ni,amplitude,bin);
        assert(~s.unstable && s.overloadCount==0);
        peak=max(peak,s.statePeakV);
    end
end
for dc=[-0.4 0 0.4]
    s=sdm_simulate(dc*ones(1,scan.N),ABCD0,cfg,ni);
    assert(~s.unstable && s.overloadCount==0);
    peak=max(peak,s.statePeakV);
end
S=diag(cfg.stateDesignPeakV./peak);
ABCD=blkdiag(S,1)*ABCD0*blkdiag(inv(S),eye(2));
[ntf,stf]=calculateTF(ABCD);
assert(max(abs(evalTF(ntf,z)-evalTF(calculateTF(ABCD0),z)))<1e-7);
[a,g,b,c]=mapABCD(ABCD,'CIFF');
fprintf('Selected Hinf %.2f; scaled CIFF a=%s g=%s b=%s c=%s\n', ...
    cfg.selectedHinf,mat2str(a,8),mat2str(g,8),mat2str(b,8),mat2str(c,8));

[nominal,metrics]=one_run(ABCD,cfg,ni,cfg.inputPeakV,cfg.toneBin);
assert(~nominal.unstable && nominal.overloadCount==0);
assert(metrics.sndrDB>=cfg.designSQNR);
assert(all(nominal.statePeakV<cfg.stateLimitV));
f=linspace(0,cfg.BW,10001);
ntfResponse=evalTF(ntf,exp(2i*pi*f/cfg.fs));
quantVariance=(2*cfg.Vunit)^2/12;
predictedNoise=quantVariance*2/cfg.fs*trapz(f,abs(ntfResponse).^2);
predictedSQNR=10*log10((cfg.inputPeakV^2/2)/predictedNoise);
fprintf('Nominal ideal SQNR %.2f dB; white-error prediction %.2f dB\n', ...
    metrics.sndrDB,predictedSQNR);

% Amplitude sweep. Bounded states alone are not a proof of stability.
ampRows=[];
for dbfs=[-80 -60 -40 -30 -20 -12 -9 -6.020599913 -4 -3 -2 -1 0]
    amp=cfg.Vref*10^(dbfs/20);
    [s,m]=one_run(ABCD,scan,ni,amp,scan.toneBin);
    ampRows=[ampRows; dbfs,amp,m.sndrDB,s.overloadCount,s.statePeakV, ...
        double(s.unstable)]; %#ok<AGROW>
end
amplitudeTable=array2table(ampRows,'VariableNames',{'Input_dBFS','InputPeak_V', ...
    'SNDR_dB','OverloadCount','State1Peak_V','State2Peak_V','State3Peak_V','Unstable'});
writetable(amplitudeTable,fullfile(cfg.outputDir,'amplitude_sweep.csv'));
freqRows=[];
for bin=[5 51 257 509 997]
    [s,m]=one_run(ABCD,cfg,ni,cfg.inputPeakV,bin);
    freqRows=[freqRows; bin*cfg.fs/cfg.N,m.sndrDB,s.overloadCount,s.statePeakV]; %#ok<AGROW>
end
frequencyTable=array2table(freqRows,'VariableNames',{'Input_Hz','SNDR_dB', ...
    'OverloadCount','State1Peak_V','State2Peak_V','State3Peak_V'});
writetable(frequencyTable,fullfile(cfg.outputDir,'frequency_sweep.csv'));

% First-stage finite-gain/leakage proxy and linear incomplete settling.
gainRows=[];
for gainDB=[40 50 60 70 80 90 100 Inf]
    p=ni; p.A0dB=gainDB;
    [s,m]=one_run(ABCD,cfg,p,cfg.inputPeakV,cfg.toneBin);
    gainRows=[gainRows;gainDB,m.sndrDB,s.overloadCount]; %#ok<AGROW>
end
gainTable=array2table(gainRows,'VariableNames',{'A0_proxy_dB','SNDR_dB','OverloadCount'});
writetable(gainTable,fullfile(cfg.outputDir,'first_stage_gain_proxy.csv'));
settleRows=[];
for residual=[0 .1 .03 .01 .003 .001 .0001 .00001 .000001]
    p=ni;p.settlingResidual=residual;
    [s,m]=one_run(ABCD,cfg,p,cfg.inputPeakV,cfg.toneBin);
    settleRows=[settleRows;residual,m.sndrDB,s.overloadCount]; %#ok<AGROW>
end
settlingTable=array2table(settleRows,'VariableNames',{'LinearResidual','SNDR_dB','OverloadCount'});
writetable(settlingTable,fullfile(cfg.outputDir,'first_stage_linear_settling.csv'));

% Inject full-Nyquist sampled kT/C noise, NOT an already-OSR-reduced noise.
noiseRows=[];
for CsPF=[10 20 40 64]
    for temperature=[27 125]
        for seed=1:3
            p=ni;p.Cs=CsPF*1e-12;p.temperatureC=temperature;p.seed=cfg.seed+seed;
            [s,m]=one_run(ABCD,cfg,p,cfg.inputPeakV,cfg.toneBin);
            analytic=sqrt(2*1.380649e-23*(temperature+273.15)/(p.Cs*cfg.OSR));
            noiseRows=[noiseRows;CsPF,temperature,seed,m.sndrDB, ...
                m.noiseDistortionRmsV*1e6,analytic*1e6,s.overloadCount]; %#ok<AGROW>
        end
    end
end
samplingTable=array2table(noiseRows,'VariableNames',{'Cs_per_side_pF','Temperature_C', ...
    'Seed','SNDR_dB','MeasuredND_uVrms','BasicSampling_uVrms','OverloadCount'});
writetable(samplingTable,fullfile(cfg.outputDir,'sampling_noise_sweep.csv'));

% Unit-DAC mismatch and ideal DWA. This does not model switching glitches.
dacRows=[];
for sigma=[.001 .005 .01]
    for dwa=[false true]
        for seed=1:3
            p=ni;p.dacMismatchSigma=sigma;p.DWA=dwa;p.seed=cfg.seed+seed;
            [s,m]=one_run(ABCD,cfg,p,cfg.inputPeakV,cfg.toneBin);
            dacRows=[dacRows;sigma,double(dwa),seed,m.sndrDB,s.overloadCount]; %#ok<AGROW>
        end
    end
end
dacTable=array2table(dacRows,'VariableNames',{'UnitMismatchSigma','DWA','Seed','SNDR_dB','OverloadCount'});
writetable(dacTable,fullfile(cfg.outputDir,'dac_mismatch_sweep.csv'));

% Illustrative combination; fixed assumed OTA noise is NOT a device result.
combinedRows=[];
for CsPF=[20 40]
    for temperature=[27 125]
        for seed=1:3
            p=ni;p.Cs=CsPF*1e-12;p.temperatureC=temperature;
            p.otaInbandRmsV=0.8e-6;p.A0dB=80;p.settlingResidual=1e-4;
            p.dacMismatchSigma=.001;p.DWA=true;p.seed=cfg.seed+seed;
            p.stateLimitV=cfg.stateLimitV;
            [s,m]=one_run(ABCD,cfg,p,cfg.inputPeakV,cfg.toneBin);
            combinedRows=[combinedRows;CsPF,temperature,seed,m.sndrDB,s.stateClipCount,s.overloadCount]; %#ok<AGROW>
            if CsPF==20 && temperature==27 && seed==1
                combinedExample=s; combinedMetrics=m;
            end
        end
    end
end
combinedTable=array2table(combinedRows,'VariableNames',{'Cs_per_side_pF','Temperature_C', ...
    'Seed','SNDR_dB','StateClipCount','OverloadCount'});
writetable(combinedTable,fullfile(cfg.outputDir,'illustrative_combined_sweep.csv'));

results.cfg=cfg;results.ABCD=ABCD;results.ABCD_unscaled=ABCD0;
results.stateScaling=S;results.a=a;results.g=g;results.b=b;results.c=c;
results.idealSNDR=metrics.sndrDB;results.predictedSQNR=predictedSQNR;
results.statePeakV=nominal.statePeakV;results.stateMaxStepV=nominal.stateMaxStepV;
results.quantizerInputPeakV=max(abs(nominal.quantizerInputV));
results.candidateTable=candidateTable;results.amplitudeTable=amplitudeTable;
results.frequencyTable=frequencyTable;results.gainTable=gainTable;
results.settlingTable=settlingTable;results.samplingTable=samplingTable;
results.dacTable=dacTable;results.combinedTable=combinedTable;
save(fullfile(cfg.outputDir,'model_results.mat'),'results','nominal','metrics', ...
    'ntf','stf','combinedExample','combinedMetrics','-v7');
write_report(results);
plot_sdm_results(results,metrics,combinedMetrics,nominal);
fprintf('DONE: %s\n',cfg.outputDir);
end

function [sim,m]=one_run(ABCD,cfg,ni,amplitude,bin)
n=0:cfg.N+cfg.warmup-1;
u=amplitude*sin(2*pi*bin*n/cfg.N+cfg.phase);
sim=sdm_simulate(u,ABCD,cfg,ni);
m=sdm_measure(sim.outputV,cfg,bin);
end

function write_report(r)
path=fullfile(r.cfg.outputDir,'RESULTS.md');
fid=fopen(path,'w','n','UTF-8'); cleanup=onCleanup(@() fclose(fid));
fprintf(fid,'# MATLAB behavioral model results\n\n');
fprintf(fid,'Generated %s, MATLAB %s. Simulation, not transistor signoff.\n\n',datestr(now,31),version);
fprintf(fid,'- Third-order CIFF; 3 bit / 8 levels; OSR128; fs=5.12 MHz; BW=20 kHz.\n');
fprintf(fid,'- Input %.3f V differential peak; outer DAC levels +/-%.3f V.\n',r.cfg.inputPeakV,r.cfg.Vref);
fprintf(fid,'- Selected Hinf=%.2f; NTF zeros at DC; ideal STF=1.\n',r.cfg.selectedHinf);
fprintf(fid,'- Ideal measured SNDR/SQNR: %.2f dB; white quantization prediction: %.2f dB.\n',r.idealSNDR,r.predictedSQNR);
fprintf(fid,'- First/second/third state peak including warmup [V differential]: %s.\n',mat2str(r.statePeakV,6));
fprintf(fid,'- Maximum sample-to-sample state changes [V differential]: %s.\n',mat2str(r.stateMaxStepV,6));
fprintf(fid,'- Quantizer summing-node peak: %.6f V differential; separate from integrator state range.\n',r.quantizerInputPeakV);
fprintf(fid,'- N=%d; discarded warmup=%d; coherent input %.8f Hz; resolution %.8f Hz.\n', ...
    r.cfg.N,r.cfg.warmup,r.cfg.toneBin*r.cfg.fs/r.cfg.N,r.cfg.fs/r.cfg.N);
fprintf(fid,'- Periodic Hann; fundamental exact three-bin lobe only; DC excluded; all other in-band bins including harmonics count.\n\n');
fprintf(fid,'## Reproducible state equations\n\n');
fprintf(fid,'Native code levels -7,-5,-3,-1,1,3,5,7. Multiply all native voltages by %.12g V.\n\n',r.cfg.Vunit);
fprintf(fid,'y[n] = C*x[n] + D1*u[n]; v[n] = Q(y[n]); x[n+1] = A*x[n] + B1*u[n] + B2*v[n].\n\n');
fprintf(fid,'ABCD = [A B1 B2; C D1 0]:\n\n```text\n%s\n```\n\n',mat2str(r.ABCD,12));
fprintf(fid,'CIFF a=%s; g=%s; b=%s; c=%s.\n\n',mat2str(r.a,10),mat2str(r.g,10),mat2str(r.b,10),mat2str(r.c,10));
fprintf(fid,'First-state input coefficient %.6f is the Cs/Ci candidate only for the documented SC mapping; no capacitor layout has been selected.\n\n',r.ABCD(1,4));
fprintf(fid,'## Sampling noise (three seeds per point)\n\n|Cs per side / pF|T / C|SNDR mean / dB|minimum / dB|\n|---|---|---|---|\n');
for cs=unique(r.samplingTable.Cs_per_side_pF).'
    for t=[27 125]
        v=r.samplingTable.SNDR_dB(r.samplingTable.Cs_per_side_pF==cs & r.samplingTable.Temperature_C==t);
        fprintf(fid,'|%g|%g|%.2f|%.2f|\n',cs,t,mean(v),min(v));
    end
end
fprintf(fid,'\n## Illustrative combined errors\n\nCs thermal noise + assumed OTA input noise 0.8 uVrms + A0 proxy 80 dB + constant linear settling residual 1e-4 + 0.1%% unit-DAC mismatch with ideal DWA.\n\n');
fprintf(fid,'|Cs per side / pF|T / C|SNDR mean / dB|minimum / dB|\n|---|---|---|---|\n');
for cs=[20 40]
    for t=[27 125]
        v=r.combinedTable.SNDR_dB(r.combinedTable.Cs_per_side_pF==cs & r.combinedTable.Temperature_C==t);
        fprintf(fid,'|%g|%g|%.2f|%.2f|\n',cs,t,mean(v),min(v));
    end
end
fprintf(fid,'\n## Limits\n\n');
fprintf(fid,['A0 leakage/coefficient error is a stated topology-dependent proxy, not a transistor-derived requirement. ', ...
    'Constant linear settling error does not predict nonlinear slew or incomplete switch/DAC settling. ', ...
    'kT/C is injected at full sample variance 2kT/C, so OSR filtering occurs once in the model. ', ...
    'OTA noise is assumed white and input referred; no extracted flicker or cyclostationary model. ', ...
    'DWA models static element mismatch only. No reference noise/glitches, switch nonlinearity, comparator offsets/noise, ', ...
    'clock jitter, actual CMFB, transistor PVT, capacitor parasitics, or physical front-end feedforward timing. ', ...
    'The model assumes same-cycle DAC availability; hardware latency must preserve these state equations. ', ...
    'Amplitude scans and three noise seeds are finite tests, not a global stability or statistical yield proof.\n']);
end
