function model = build_nonideal_simulink(p,n)
% 另存一个 Simulink 模型；原理想模型不改动。
% 此模型覆盖线性 OTA/寄生/RC/固定 ELD；随机项在 MATLAB 单独验证。
folder=fileparts(mfilename('fullpath'));parent=fileparts(folder);addpath(parent);
if nargin<1,p=ct_params();end
if nargin<2,n=ni_params();n.A0_dB=[70 60 60];n.GBW_Hz=[20e6 10e6 5e6];n.CpOverCi=[.1 .1 .1];end
assert(n.dacMismatch==0 && n.jitter_ps==0 && n.edgeSkew_ps==0 && n.inputNoise_nVrtHz==0 && ...
 n.comparatorNoise_Vrms==0 && all(n.comparatorOffset_V==0),'This Simulink model currently supports deterministic linear analog items only.');
assert(all(isinf(n.gmLinearRange_V)),'Nonlinear gm is currently simulated in MATLAB phase solver.');
model='ct_dsm3_nonideal';if bdIsLoaded(model),close_system(model,0);end
load_system(fullfile(parent,'ct_dsm3.slx'));save_system('ct_dsm3',fullfile(folder,[model '.slx']));
if bdIsLoaded('ct_dsm3'),close_system('ct_dsm3',0);end
load_system(fullfile(folder,[model '.slx']));
load_system('simulink');
[k,g,a,w,cp]=ni_stage(p,n);
replace_block(model,'BlockType','Integrator','built-in/TransferFcn','noprompt');
for j=1:3
 if isinf(w(j)),den=[1+a(j),g(j)*a(j)*p.fs];
 else,den=[(1+cp(j))/(w(j)*p.fs),1+(1+cp(j))*a(j)+g(j)/w(j),g(j)*a(j)*p.fs];end
 set_param([model sprintf('/Integrator%d',j)],'Numerator','1','Denominator',mat2str(den,17));
 set_param([model sprintf('/k%d fs',j)],'Gain',num2str(k(j)*p.fs,17));
end
set_param([model '/NRZ DAC delay'],'SampleTime',mat2str([p.Ts (p.delay+n.delayError_Ts)*p.Ts],17));
set_param([model '/ELD coefficient'],'Gain',num2str(p.eld*(1+n.eldGainError),17));
set_param([model '/Input'],'Amplitude',num2str(p.amp,17),'Frequency',num2str(2*pi*p.fin,17),'Phase',num2str(p.phase,17));
set_param(model,'StopTime',num2str((p.N+p.warmup-1)*p.Ts,17));
notes=find_system(model,'FindAll','on','Type','annotation');for h=notes.',delete(get_param(h,'Object'));end
Simulink.Annotation(model,'CT nonideal: finite A0 / GBW / Cp, RC tolerance, fixed ELD. No noise/mismatch/jitter here.');
save_system(model,fullfile(folder,[model '.slx']));
end
