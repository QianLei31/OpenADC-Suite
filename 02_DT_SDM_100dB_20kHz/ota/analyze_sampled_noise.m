function r=analyze_sampled_noise()
% PDK-spectrum-driven LPTV reduced model, NOT transistor PSS/PNoise.
% Exact harmonic transfer within the stated two-phase one-pole OTA model.
% Keeps interphase/intercycle correlations, positive/negative alias sidebands.
root=fileparts(mfilename('fullpath'));out=fullfile(root,'results','sampled_noise');
addpath(fullfile(root,'..','matlab'));
cfg=sdm_config();s=load(fullfile(root,'..','matlab','results','model_results.mat'),'results');
ABCD=s.results.ABCD;
psd=readmatrix(fullfile(out,'ota_input_psd.csv'));
caps=jsondecode(fileread(fullfile(out,'input_capacitance.json')));
ac=jsondecode(fileread(fullfile(root,'results','ac_tt_1.80_+27','metrics.json')));
ni=sdm_nonideal();ni.A0dB=ac.gain_dB;
Cs=20e-12;Ci=Cs/ABCD(1,4);
ni.CpOverCi=.1+caps.input_C_pF_per_side_at100kHz*1e-12/Ci;
beta=1/(1+ni.CpOverCi+ABCD(1,4));
fb=unique([logspace(1,log10(20e3),360),linspace(10,20e3,360)]).';
% A one-pole reduced model cannot reproduce measured transistor multi-pole
% phase/feedthrough. Sweep effective closed-loop poles, not claim exact fit.
polesMHz=[10 20 30.7166268101 40];K=1024;
rows=[];spectra=cell(1,numel(polesMHz));
for j=1:numel(polesMHz)
    ni.GBW_Hz=polesMHz(j)*1e6/(beta+10^(-ni.A0dB/20));
    sc=sdm_sc1_coeffs(ABCD,cfg,ni);
    [thermal,flicker,baseOnly]=fold_psd(fb,K,psd,cfg,sc);
    vt=sqrt(trapz(fb,thermal));vf=sqrt(trapz(fb,flicker));
    va=hypot(vt,vf);
    basicSwitch=sqrt(2*1.380649e-23*300.15/(Cs*cfg.OSR));
    % Explicit lower-scope combination: only ONE ideal sampling kT/C term.
    total=hypot(va,basicSwitch);snr=20*log10(cfg.inputPeakV/sqrt(2)/total);
    rows=[rows;polesMHz(j),ni.GBW_Hz/1e6,vt*1e6,vf*1e6,va*1e6, ...
        sqrt(trapz(fb,baseOnly))*1e6,basicSwitch*1e6,total*1e6,snr]; %#ok<AGROW>
    spectra{j}=[fb thermal flicker baseOnly];
    fprintf('Effective pole %.3f MHz: OTA thermal %.3f uV, flicker %.3f uV, combined %.3f uV; partial SNR %.2f dB\n', ...
        polesMHz(j),vt*1e6,vf*1e6,va*1e6,snr);
end
r.table=array2table(rows,'VariableNames',{'AssumedClosedPole_MHz','CorrespondingGBW_MHz', ...
    'OTA_nonflicker_uVrms','OTA_flicker_uVrms','OTA_total_uVrms','OTA_baseband_only_uVrms', ...
    'BasicSampling_uVrms','PartialCombined_uVrms','PartialNoiseOnlySNR_dB'});
writetable(r.table,fullfile(out,'reduced_model_estimates.csv'));

ni.GBW_Hz=polesMHz(3)*1e6/(beta+10^(-ni.A0dB/20));
sc=sdm_sc1_coeffs(ABCD,cfg,ni);
conv=[];
for k=[16 32 64 128 256 512 1024]
    [th,fl]=fold_psd(fb,k,psd,cfg,sc);
    conv=[conv;k,k*cfg.fs/1e9,sqrt(trapz(fb,th))*1e6,sqrt(trapz(fb,fl))*1e6]; %#ok<AGROW>
end
r.convergence=array2table(conv,'VariableNames',{'AliasOrder','ApproxMaxFrequency_GHz','Thermal_uVrms','Flicker_uVrms'});
writetable(r.convergence,fullfile(out,'alias_convergence.csv'));
assert(abs(conv(end,3)/conv(end-1,3)-1)<.01,'Alias sum has not converged to 1 percent RMS.');

% Independent normalization check: sampled OU low-pass process. Exact alias
% sum must agree with the covariance-derived discrete PSD and total variance.
fcheck=linspace(0,cfg.fs/2,20001).';fp=2e6;S0=1e-16;
sumAlias=zeros(size(fcheck));
for k=-1024:1024
    sumAlias=sumAlias+S0./(1+((fcheck+k*cfg.fs)/fp).^2);
end
variance=S0*pi*fp/2;rho=exp(-2*pi*fp/cfg.fs);
exact=2*variance/cfg.fs*(1-rho^2)./(1+rho^2-2*rho*cos(2*pi*fcheck/cfg.fs));
assert(max(abs(sumAlias./exact-1))<.002);
assert(abs(trapz(fcheck,sumAlias)/variance-1)<.002);
% The low-frequency noise transfer must approach unity for this SC topology,
% not the static capacitive amplifier's noise gain divided by signal gain.
h=relative_noise_transfer(10,10,cfg,sc);
assert(abs(abs(h)-1)<.01);
fprintf('PASS: alias PSD normalization, full-band variance, low-frequency unity transfer, high-frequency convergence.\n');
r.spectra=spectra;r.cfg=cfg;r.sc=sc;r.inputCapacitance=caps;
sidefile=fullfile(out,'sideband_checks','sideband_results.json');
if exist(sidefile,'file')
    raw=jsondecode(fileread(sidefile));freqs=[];targets=[];
    if ~iscell(raw),raw=num2cell(raw);end
    for j=1:numel(raw)
        item=raw{j};
        if isfield(item,'SC_input_equivalent_transfer_magnitude') && ~contains(item.case,'halfstep')
            freqs(end+1)=item.injection_frequency_Hz; %#ok<AGROW>
            targets(end+1)=item.SC_input_equivalent_transfer_magnitude; %#ok<AGROW>
        end
    end
    [freqs,ix]=sort(freqs);targets=targets(ix);
    fitPole=fminbnd(@(p)fit_error(p,freqs,targets,cfg,ABCD,ni,beta),5e6,60e6);
    ni.GBW_Hz=fitPole/(beta+10^(-ni.A0dB/20));
    calibrated=sdm_sc1_coeffs(ABCD,cfg,ni);
    predictions=abs(relative_noise_transfer(20e3*ones(size(freqs)),freqs,cfg,calibrated));
    [th,fl]=fold_psd(fb,K,psd,cfg,calibrated);
    thRms=sqrt(trapz(fb,th));flRms=sqrt(trapz(fb,fl));totalRms=hypot(thRms,flRms);
    sampleRms=sqrt(2*1.380649e-23*300.15/(Cs*cfg.OSR));
    r.calibrated=struct('effective_closed_pole_MHz',fitPole/1e6, ...
        'corresponding_GBW_MHz',ni.GBW_Hz/1e6,'OTA_nonflicker_uVrms',thRms*1e6, ...
        'OTA_flicker_uVrms',flRms*1e6,'OTA_total_uVrms',totalRms*1e6, ...
        'partial_combined_uVrms',hypot(totalRms,sampleRms)*1e6, ...
        'partial_noise_only_SNR_dB',20*log10(cfg.inputPeakV/sqrt(2)/hypot(totalRms,sampleRms)), ...
        'max_sideband_amplitude_fit_error_percent',max(abs(predictions./targets-1))*100);
    r.sidebandComparison=table(freqs.',targets.',predictions.', ...
        'VariableNames',{'Injection_Hz','PDK_transfer','Reduced_model_transfer'});
    r.calibratedSpectrum=[fb th fl];
    writetable(r.sidebandComparison,fullfile(out,'sideband_model_comparison.csv'));
    fid=fopen(fullfile(out,'calibrated_estimate.json'),'w');
    fprintf(fid,'%s\n',jsonencode(r.calibrated,'PrettyPrint',true));fclose(fid);
    fprintf('Calibrated to PDK sideband injections: effective pole %.3f MHz, max amplitude error %.2f percent.\n', ...
        fitPole/1e6,r.calibrated.max_sideband_amplitude_fit_error_percent);
    disp(r.calibrated);
end
r.status='PDK-spectrum-driven reduced-model estimate; not transistor sampled-noise signoff';
save(fullfile(out,'sampled_noise_analysis.mat'),'r');
plot_sampled_noise(r,out);
end

function err=fit_error(pole,freqs,targets,cfg,ABCD,ni,beta)
ni.GBW_Hz=pole/(beta+10^(-ni.A0dB/20));sc=sdm_sc1_coeffs(ABCD,cfg,ni);
prediction=abs(relative_noise_transfer(20e3*ones(size(freqs)),freqs,cfg,sc));
err=sum(log(prediction./targets).^2);
end

function [th,fl,base]=fold_psd(fb,K,psd,cfg,sc)
th=zeros(size(fb));fl=th;base=th;
for k=-K:K
    fin=fb+k*cfg.fs;
    assert(max(abs(fin))<=max(psd(:,1)), 'Do not extrapolate beyond measured noise spectrum.');
    h=relative_noise_transfer(fb,fin,cfg,sc);
    pth=exp(interp1(log(psd(:,1)),log(max(psd(:,2),realmin)),log(abs(fin)),'linear'));
    pfl=exp(interp1(log(psd(:,1)),log(max(psd(:,3),realmin)),log(abs(fin)),'linear'));
    th=th+abs(h).^2.*pth;
    fl=fl+abs(h).^2.*pfl;
    if k==0,base=abs(h).^2.*(pth+pfl);end
end
end

function h=relative_noise_transfer(fb,fin,cfg,sc)
% Continuous input-equivalent OTA noise e(t): vo'=-wt*(vx+vo/A0-e).
% Phase charge remains fixed. Both phases see the SAME coherent noise source.
w=2*pi*fin;wtI=2*pi*sc.GBW_Hz;wtH=2*pi*sc.GBWHold_Hz;
lamH=wtH*(sc.betaHold+sc.invA);lamI=wtI*(sc.betaIntegration+sc.invA);
jH=wtH*(exp(1i*w*sc.holdTime)-sc.holdResidual)./(lamH+1i*w);
jI=wtI*(exp(1i*w*sc.integrationTime)-sc.integrationResidual)./(lamI+1i*w);
j=sc.integrationResidual*jH+exp(1i*w*sc.holdTime).*jI;
% First row of (zI-F)^-1 times the two possible source vectors. Determinant
% cancels in the ratio between OTA noise and sampled input-signal transfers.
z=exp(2i*pi*fb/cfg.fs);
hn=(z-sc.F(2,2)).*j+sc.F(1,2)*j/sc.mI;
hs=(z-sc.F(2,2))*sc.G(1)*sc.a+sc.F(1,2)*sc.G(2)*sc.a;
h=hn./hs;
end
