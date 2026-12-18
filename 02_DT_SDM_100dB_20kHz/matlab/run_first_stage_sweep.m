function r = run_first_stage_sweep()
% Explicit first-integrator A0 / GBW characterization. No NTF re-tuning.
base=fileparts(mfilename('fullpath'));
saved=fullfile(base,'results','model_results.mat');
assert(exist(saved,'file')>0,'Run run_sdm_model first to establish the ideal design.');
s=load(saved,'results');cfg=s.results.cfg;ABCD=s.results.ABCD;
out=fullfile(base,'results','first_stage');
if ~exist(out,'dir'),mkdir(out);end
test_sc1_nonideal(cfg,ABCD);
scan=cfg;scan.N=2^17;scan.toneBin=25;
gainDB=[20 30 40 50 60 70 80 100 Inf];
bandwidthMHz=[.5 1 2 3 5 8 10 15 20 30 50 100 Inf];
bins=[25 499];
rows=[];
for ia=1:numel(gainDB)
    for ib=1:numel(bandwidthMHz)
        ni=sdm_nonideal();ni.A0dB=gainDB(ia);ni.GBW_Hz=bandwidthMHz(ib)*1e6;
        ni.seed=cfg.seed;
        sc=sdm_sc1_coeffs(ABCD,cfg,ni);
        for k=bins
            [sim,m]=run_case(ABCD,scan,ni,k);
            rows=[rows;gainDB(ia),bandwidthMHz(ib),k*scan.fs/scan.N,m.sndrDB, ...
                sim.overloadCount,sim.statePeakV(1),max(sim.statePeakV), ...
                double(sim.unstable),sc.integrationResidual, ...
                sc.staticRho,sc.staticIncrementFactor]; %#ok<AGROW>
        end
    end
    fprintf('Completed A0=%g dB sweep.\n',gainDB(ia));
end
r.sweep=array2table(rows,'VariableNames',{'A0_dB','GBW_MHz','Input_Hz','SNDR_dB', ...
    'QuantizerOverloadCount','State1Peak_V','AnyStatePeak_V','Unstable', ...
    'IntegrationResidual','StaticRho','StaticIncrementFactor'});
writetable(r.sweep,fullfile(out,'gain_bandwidth_sweep.csv'));
% Report the worse of two coherent tones, with quantizer/state checks.
worst=nan(numel(gainDB),numel(bandwidthMHz));accepted=false(size(worst));
for ia=1:numel(gainDB)
    for ib=1:numel(bandwidthMHz)
        mask=r.sweep.A0_dB==gainDB(ia) & r.sweep.GBW_MHz==bandwidthMHz(ib);
        t=r.sweep(mask,:);worst(ia,ib)=min(t.SNDR_dB);
        accepted(ia,ib)=all(t.QuantizerOverloadCount==0 & ~t.Unstable & t.AnyStatePeak_V<cfg.stateLimitV);
    end
end

% Longer-record spot checks, including ideal, gain-only and GBW-only cases.
examples=[Inf Inf;40 Inf;60 Inf;Inf 5;Inf 10;60 10;60 20;80 20];
longRows=[];
for j=1:size(examples,1)
    ni=sdm_nonideal();ni.A0dB=examples(j,1);ni.GBW_Hz=examples(j,2)*1e6;
    for k=[cfg.toneBin 997]
        [sim,m]=run_case(ABCD,cfg,ni,k);
        longRows=[longRows;ni.A0dB,ni.GBW_Hz/1e6,k*cfg.fs/cfg.N,m.sndrDB, ...
            sim.overloadCount,sim.statePeakV(1),sim.stateMaxStepV(1)]; %#ok<AGROW>
        if ni.A0dB==80 && ni.GBW_Hz==20e6 && k==cfg.toneBin
            exampleSim=sim;exampleMetric=m;exampleNI=ni;
        end
        if isinf(ni.A0dB) && isinf(ni.GBW_Hz) && k==cfg.toneBin
            idealMetric=m;
        end
    end
end
r.longCheck=array2table(longRows,'VariableNames',{'A0_dB','GBW_MHz','Input_Hz','SNDR_dB', ...
    'QuantizerOverloadCount','State1Peak_V','State1MaxStep_V'});
writetable(r.longCheck,fullfile(out,'long_record_checks.csv'));

% Add only the previously declared input-referred noise, to distinguish the
% A0/GBW effect from the thermal floor. No DAC mismatch in these comparisons.
noiseRows=[];
for pair=[0 1]
    for temperature=[27 125]
        for seed=1:3
            ni=sdm_nonideal();ni.Cs=20e-12;ni.temperatureC=temperature;
            ni.otaInbandRmsV=.8e-6;ni.seed=cfg.seed+seed;
            if pair,ni.A0dB=80;ni.GBW_Hz=20e6;end
            [sim,m]=run_case(ABCD,cfg,ni,cfg.toneBin);
            noiseRows=[noiseRows;ni.A0dB,ni.GBW_Hz/1e6,temperature,seed,m.sndrDB, ...
                sim.overloadCount,sim.statePeakV(1)]; %#ok<AGROW>
        end
    end
end
r.noiseComparison=array2table(noiseRows,'VariableNames',{'A0_dB','GBW_MHz','Temperature_C', ...
    'Seed','SNDR_dB','QuantizerOverloadCount','State1Peak_V'});
writetable(r.noiseComparison,fullfile(out,'noise_floor_comparison.csv'));
r.cfg=cfg;r.ABCD=ABCD;r.gainDB=gainDB;r.bandwidthMHz=bandwidthMHz;
r.worstSNDR=worst;r.stateAndQuantizerChecks=accepted;
r.exampleNI=exampleNI;r.exampleSC=exampleSim.firstStage;
r.exampleMetric=exampleMetric;r.idealMetric=idealMetric;
save(fullfile(out,'first_stage_results.mat'),'r','exampleSim','-v7');
write_report(r,out);
plot_first_stage_sweep(r,out);
fprintf('DONE: %s\n',out);
end

function [sim,m]=run_case(ABCD,cfg,ni,bin)
n=0:cfg.N+cfg.warmup-1;
u=cfg.inputPeakV*sin(2*pi*bin*n/cfg.N+cfg.phase);
sim=sdm_simulate(u,ABCD,cfg,ni);
m=sdm_measure(sim.outputV,cfg,bin);
end

function write_report(r,out)
fid=fopen(fullfile(out,'RESULTS.md'),'w','n','UTF-8');cleanup=onCleanup(@()fclose(fid));
fprintf(fid,'# First-integrator finite A0 / GBW results\n\nGenerated %s.\n\n',datestr(now,31));
fprintf(fid,'Only the first integrator is changed. Same third-order, 3-bit CIFF coefficients and state scaling as the baseline.\n\n');
fprintf(fid,'Model: linear one-pole OTA, two-phase SC charge conservation, persistent virtual-node voltage. Cp/Ci=%.3f; Cs/Ci=%.6f.\n\n', ...
    r.exampleSC.p,r.exampleSC.a);
fprintf(fid,'Integration phase %.3f ns; hold/sample phase %.3f ns; betaI=%.6f; betaH=%.6f. GBW=A0*fp, assumed same in both phases unless overridden.\n\n', ...
    r.exampleSC.integrationTime*1e9,r.exampleSC.holdTime*1e9,r.exampleSC.betaIntegration,r.exampleSC.betaHold);
fprintf(fid,'Grid: N=131072, tones 976.5625 and 19492.1875 Hz. All points at 0.4 V differential peak.\n\n');
fprintf(fid,'## Longer-record checks (N=262144)\n\n|A0 / dB|GBW / MHz|Input / Hz|SNDR / dB|quantizer overloads|\n|---|---|---|---|---|\n');
for j=1:height(r.longCheck)
    t=r.longCheck(j,:);
    fprintf(fid,'|%g|%g|%.3f|%.3f|%d|\n',t.A0_dB,t.GBW_MHz,t.Input_Hz,t.SNDR_dB,t.QuantizerOverloadCount);
end
fprintf(fid,'\n## Thermal-noise comparison (three seeds; 20 pF/side + assumed OTA 0.8 uVrms)\n\n|A0 / dB|GBW / MHz|T / C|mean SNDR / dB|minimum / dB|\n|---|---|---|---|---|\n');
for gain=[Inf 80]
    for temperature=[27 125]
        t=r.noiseComparison(r.noiseComparison.A0_dB==gain & r.noiseComparison.Temperature_C==temperature,:);
        fprintf(fid,'|%g|%g|%g|%.3f|%.3f|\n',gain,t.GBW_MHz(1),temperature,mean(t.SNDR_dB),min(t.SNDR_dB));
    end
end
fprintf(fid,'\n## Screening grid, not transistor minima\n\n|A0 / dB|smallest sampled GBW with >=113 dB at both tones and state/quantizer checks / MHz|\n|---|---|\n');
for j=1:numel(r.gainDB)
    index=find(r.worstSNDR(j,:)>=113 & r.stateAndQuantizerChecks(j,:),1);
    if isempty(index),v=NaN;else,v=r.bandwidthMHz(index);end
    fprintf(fid,'|%g|%g|\n',r.gainDB(j),v);
end
fprintf(fid,['\nThis is an isolated linear finite-gain/finite-bandwidth study. ', ...
    'A0 and GBW are constant, independent of signal and output state. No slew, nonlinear gm/ro, extra poles, ', ...
    'finite switch resistance, reference settling, phase-dependent extracted OTA loading, or comparator delay is added. ', ...
    'Remaining two integrators, quantizer and DAC are ideal. Linear-model tolerances are not physical OTA requirements. ', ...
    'Finite-record tone/phase dependence remains; this is not a stability proof or yield estimate. ', ...
    'Thermal-noise rows use the prior simplified charge-noise model, not a transistor noise simulation.\n']);
end
