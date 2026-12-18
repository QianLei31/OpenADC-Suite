function tableOut = run_nonideal()
% 一项一项改变参数，最后跑明确标注的组合预算。
folder=fileparts(mfilename('fullpath'));addpath(fileparts(folder));out=fullfile(folder,'results');if ~exist(out,'dir'),mkdir(out);end
test_nonideal();p=ct_params();cases={};
add('ideal',ni_params());
for gain=[40 50 60 70 80]
 n=ni_params();n.A0_dB=[gain Inf Inf];add(sprintf('A0_%gdB',gain),n);
end
for bw=[2 5 10 20]
 n=ni_params();n.GBW_Hz=[bw*1e6 Inf Inf];add(sprintf('GBW_%gMHz',bw),n);
end
for cp=[0 .1 .5 1]
 n=ni_params();n.A0_dB=[70 Inf Inf];n.GBW_Hz=[20e6 Inf Inf];n.CpOverCi=[cp 0 0];add(sprintf('Cp_Ci_%g',cp),n);
end
for rc=[.7 .8 1.2 1.3]
 n=ni_params();n.RCscale=[rc rc rc];add(sprintf('RCtime_x%g',rc),n);
end
for delta=[-.05 -.02 .02 .1]
 n=ni_params();n.delayError_Ts=delta;add(sprintf('ELDerror_%gTs',delta),n);
end
for sigma=[.001 .005]
 for dwa=[false true]
  n=ni_params();n.dacMismatch=sigma;n.DWA=dwa;add(sprintf('DACsigma_%g_DWA%d',sigma,dwa),n);
 end
end
for ps=[5 10 20 50]
 n=ni_params();n.jitter_ps=ps;add(sprintf('jitter_%gps',ps),n);
end
for ps=[10 50 200]
 n=ni_params();n.edgeSkew_ps=ps;add(sprintf('edgeSkew_%gps',ps),n);
end
for asd=[10 20 25 30]
 n=ni_params();n.inputNoise_nVrtHz=asd;add(sprintf('inputNoise_%gnVrtHz',asd),n);
end
n=ni_params();n.comparatorOffset_V=[-3 2 -1 0 1 -2 3]*1e-3;add('comparator_offsets_mV',n);
n=ni_params();n.comparatorNoise_Vrms=.001;add('comparator_noise_1mV',n);
add('combined_assumed',nonideal_example());
rows={};details=cell(size(cases));
for j=1:size(cases,1)
 name=cases{j,1};n=cases{j,2};details{j}=n;
 for bin=[29 119]
  for seed=1:3
   c=p;c.bin=bin;c.fin=bin*c.fs/c.N;n.seed=seed;
   r=simulate_nonideal(c,n);m=measure_sndr(r.code,c);
   rows(end+1,:)={name,c.fin,seed,m.SNDR,m.signalRMS,m.noiseRMS*1e6,r.overloadsAll,r.overloadsRetained,max(r.statePeak)}; %#ok<AGROW>
  end
 end
 fprintf('%-28s done\n',name);
end
tableOut=cell2table(rows,'VariableNames',{'Case','fin_Hz','Seed','SNDR_dB','Signal_Vrms','ND_uVrms','OverloadsAll','OverloadsRetained','StatePeak_V'});
writetable(tableOut,fullfile(out,'sweep.csv'));save(fullfile(out,'sweep.mat'),'tableOut','p','cases','details');
summary={};
for j=1:size(cases,1)
 for f=[29 119]*p.fs/p.N
  ix=strcmp(tableOut.Case,cases{j,1}) & tableOut.fin_Hz==f;t=tableOut(ix,:);
  avg=10*log10(sum(t.Signal_Vrms.^2)/sum((t.ND_uVrms*1e-6).^2));
  summary(end+1,:)={cases{j,1},f,avg,min(t.SNDR_dB),max(t.SNDR_dB),max(t.OverloadsRetained)}; %#ok<AGROW>
 end
end
S=cell2table(summary,'VariableNames',{'Case','fin_Hz','PowerAverage_SNDR_dB','Min_SNDR_dB','Max_SNDR_dB','MaxRetainedOverloads'});writetable(S,fullfile(out,'summary.csv'));
disp(S(strcmp(S.Case,'combined_assumed'),:));fprintf('DONE %s\n',out);
    function add(name,n)
        cases(end+1,:)={name,n};
    end
end
