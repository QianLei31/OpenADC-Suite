function run_ota_realism_diagnosis()
% Screening, not extracted transistor equivalence. Original files unchanged.
base=fileparts(mfilename('fullpath'));out=fullfile(base,'results','ota_realism');if ~exist(out,'dir'),mkdir(out);end
z=jsondecode(fileread(fullfile(base,'..','typhoon_transfer','deploy','project','spectre','model_targets.json')));M=z.ABCD;
cfg=sdm_config();cfg.N=8192;cfg.warmup=1024;cfg.toneBin=7;cfg.phase=2*pi*4375*1.1215625e-6;
cfg.stateLimitV=Inf;cfg.inputPeakV=.4;
n=0:cfg.N+cfg.warmup-1;u=.4*sin(2*pi*cfg.toneBin*n/cfg.N+cfg.phase);
% Parameter identity + explicit mapping to first-stage SC dynamics.
cases={};
for gain=[Inf 120 90 80 70.855318196 60]
 cases(end+1,:)={sprintf('gain_%g',gain),gain,Inf,Inf,0,0}; %#ok<AGROW>
end
for bw=[5 8 10 12.834877 20 40]
 cases(end+1,:)={sprintf('bw_%g',bw),Inf,bw*1e6,Inf,0,0}; %#ok<AGROW>
end
for bw=[8 10 12.834877 20 40]
 cases(end+1,:)={sprintf('realA_bw_%g',bw),70.855318196,bw*1e6,Inf,0,0}; %#ok<AGROW>
end
% Fit inverse cubic static law to measured LOCAL gain ratio at output .20834 V.
cubic=(1/.9833799903360934-1)/(3*.2083423415252^2);
for sr=[.5 1 2 5 10]
 cases(end+1,:)={sprintf('SR_%g',sr),70.855318196,12.834877e6,sr,0,0}; %#ok<AGROW>
end
for scale=[.5 1 2 5]
 cases(end+1,:)={sprintf('gainNonlinear_x%g',scale),70.855318196,12.834877e6,Inf,cubic*scale,0}; %#ok<AGROW>
end
% Hypothetical bandwidth loss at |vout|=.2 V; not extracted from transistor data.
for loss=[.05 .15 .3]
 cases(end+1,:)={sprintf('dynamicLoss_%g',loss),70.855318196,12.834877e6,Inf,0,loss/(1-loss)/.2^2}; %#ok<AGROW>
end
rows={};
for geometry=1:2
 matrix=M;
 if geometry==2,matrix(1,4)=20/36.578;matrix(1,5)=-matrix(1,4);end
 for j=1:size(cases,1)
  ni=sdm_nonideal();ni.A0dB=cases{j,2};ni.GBW_Hz=cases{j,3};ni.integrationTime=84.46e-9;ni.CpOverCi=.1;ni.stateLimitV=Inf;
  sr=cases{j,4};c3=cases{j,5};g2=cases{j,6};nonlinear=isfinite(sr)||c3~=0||g2~=0;
  if nonlinear
   [v,pk,over]=phase_sim(u,matrix,cfg,ni,sr,c3,g2,32);
  else
   sim=sdm_simulate(u,matrix,cfg,ni);v=sim.outputV;pk=max(sim.statePeakV);over=sim.overloadCount;
  end
  m=sdm_measure(v,cfg,7);p=m.binPowerV2;signal=sum(p(7:9));hd3=10*log10(sum(p(21:23))/signal);
  rows(end+1,:)={geometry,cases{j,1},ni.A0dB,ni.GBW_Hz/1e6,sr,c3,g2,m.sndrDB,hd3,pk,over,NaN}; %#ok<AGROW>
  fprintf('geometry=%d %-24s SNDR=%9.3f HD3=%9.3f\n',geometry,cases{j,1},m.sndrDB,hd3);
 end
end
% Solver check: linear phase ODE vs exact two-phase linear map.
ni=sdm_nonideal();ni.A0dB=70.855318196;ni.GBW_Hz=12.834877e6;ni.integrationTime=84.46e-9;
[v,~,~]=phase_sim(u,M,cfg,ni,Inf,0,0,32);ref=sdm_simulate(u,M,cfg,ni);
linearAgreement=mean(v==ref.outputV);assert(linearAgreement>.999,'Nonlinear solver does not reproduce linear model.');
% Re-run representative nonlinear cases with 64 steps/phase; compare SNDR.
for j=1:size(rows,1)
 if any(strcmp(rows{j,2},{'SR_2','gainNonlinear_x1','dynamicLoss_0.15'}))
  matrix=M;if rows{j,1}==2,matrix(1,4)=20/36.578;matrix(1,5)=-matrix(1,4);end
  ni.A0dB=rows{j,3};ni.GBW_Hz=rows{j,4}*1e6;
  [v,~,~]=phase_sim(u,matrix,cfg,ni,rows{j,5},rows{j,6},rows{j,7},64);
  m=sdm_measure(v,cfg,7);rows{j,12}=m.sndrDB-rows{j,8};
 end
end
T=cell2table(rows,'VariableNames',{'Geometry','Case','A0_dB','GBW_MHz','SR_VperUs','InverseCubic_perV2','GBWQuadratic_perV2','SNDR_dB','HD3_dBc','StatePeak_V','Overloads','SNDR_delta_64steps_dB'});
writetable(T,fullfile(out,'sweep.csv'));save(fullfile(out,'results.mat'),'T','cfg','M','cubic','linearAgreement');
fid=fopen(fullfile(out,'MODEL_SCOPE.md'),'w','n','UTF-8');fprintf(fid,['# MATLAB OTA realism screening\n\nOnly first integrator nonideal; later stages, quantizer and DAC ideal. ', ...
'Geometry 1 uses target a1=0.5; geometry 2 uses physical Cs/Ci=20/36.578, without retuning other coefficients. ', ...
'Cp/Ci=0.1 is an assumption, not an extracted capacitance.\n\n', ...
'Linear A0/GBW uses existing exact two-phase charge-conserving model, with persistent virtual-node memory. ', ...
'Nonlinear model solves dvo/dt=-2*pi*GBW/(1+g2*vo^2)*(vx+vo/A0*(1+c3*vo^2)), clips derivative by SR, and conserves q=m*vx-vo within each phase. ', ...
'32-step RK4 per phase; selected 64-step checks recorded. DC cubic is based on one measured local-gain point; SR and dynamic gain loss are hypothetical sweeps. ', ...
'No CMFB, extra poles, switch nonlinearity, nonlinear capacitance, noise or extracted load dependence. Results are sensitivity studies, not fitted replication of the 75.2 dB transistor result.\n\n', ...
'Linear solver code agreement: %.8f. FFT N=8192, warmup=1024, fin=4375 Hz, fs=5.12 MHz, input peak=.4 V; original periodic-Hann estimator, no unweighted mean subtraction.\n'],linearAgreement);fclose(fid);
fprintf('DONE: %s\n',out);
end

function [v,peak,over]=phase_sim(input,M,cfg,ni,sr,c3,g2,steps)
% Differential volts throughout; no independent output low-pass filter.
unit=cfg.Vunit;N=numel(input);x=zeros(3,1);vx=0;v=zeros(1,N);peak=0;over=0;
invA=10^(-ni.A0dB/20);omega=2*pi*ni.GBW_Hz;mH=1+ni.CpOverCi;mI=mH+M(1,4);
tH=1/cfg.fs-ni.integrationTime;tI=ni.integrationTime;
for n=1:N
 y=(M(4,1:3)*x+input(n))/unit;q=unit*min(7,max(-7,2*floor(y/2)+1));over=over+(abs(y)>=8);
 xn=M(1:3,1:3)*x+M(1:3,4)*input(n)+M(1:3,5)*q;
 qH=mH*vx-x(1);vo=advance(x(1),qH,mH,tH,steps,omega,invA,sr,c3,g2);
 qI=qH-M(1,4)*(input(n)-q);vo=advance(vo,qI,mI,tI,steps,omega,invA,sr,c3,g2);
 vx=(qI+vo)/mI;xn(1)=vo;x=xn;v(n)=q;peak=max(peak,max(abs(x)));
 if any(~isfinite(x))||peak>10,v(n:end)=NaN;break;end
end
end
function v=advance(v,q,m,t,steps,omega,invA,sr,c3,g2)
h=t/steps;
for k=1:steps
 a=rhs(v,q,m,omega,invA,sr,c3,g2);b=rhs(v+h*a/2,q,m,omega,invA,sr,c3,g2);
 c=rhs(v+h*b/2,q,m,omega,invA,sr,c3,g2);d=rhs(v+h*c,q,m,omega,invA,sr,c3,g2);v=v+h*(a+2*b+2*c+d)/6;
end
end
function d=rhs(v,q,m,omega,invA,sr,c3,g2)
d=-omega/(1+g2*v*v)*((q+v)/m+invA*v*(1+c3*v*v));d=min(sr*1e6,max(-sr*1e6,d));
end
