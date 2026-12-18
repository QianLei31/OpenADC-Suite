function validation = validate_simulink()
% 先检验线性 CT 积分与 DAC 时序，再比较闭环多相位平均噪声功率。
folder=fileparts(mfilename('fullpath'));out=fullfile(folder,'results');p=ct_params();
short=p;short.N=1024;short.warmup=0;ref=simulate_ct(short);
model=build_simulink(short,true);
% Open-loop triple integration magnifies even tiny bias errors: use a tighter
% solver for this diagnostic instead of treating drift as a circuit effect.
set_param(model,'RelTol','1e-12','AbsTol','1e-15','MaxStep',num2str(p.Ts/32,17));
input=Simulink.SimulationInput(model);input=input.setVariable('replayCode',[ref.time' ref.code']);
result=sim(input);x=result.get('state_log');err=max(abs(x.Data-ref.states'),[],1);
fprintf('Fixed-code replay state errors (V): %s\n',mat2str(err,8));
replayStates=x.Data;replayTimes=x.Time;save(fullfile(out,'replay_check.mat'),'err','ref','replayStates','replayTimes');
assert(all(err<1e-5),'CT integrator or NRZ timing mismatch in fixed-code replay.');
close_system(model,0);rows=[];
for phase=[.173 .7 1.1 1.7 2.3 2.9]
 c=p;c.phase=phase;ref=simulate_ct(c);a=measure_sndr(ref.code,c);
 model=build_simulink(c);result=sim(model);q=result.get('code_log');b=measure_sndr(q.Data,c);
 rows=[rows;phase a.SNDR b.SNDR a.signalRMS^2 a.noiseRMS^2 b.signalRMS^2 b.noiseRMS^2]; %#ok<AGROW>
 fprintf('phase %.3f: MATLAB %.3f dB, Simulink %.3f dB\n',phase,a.SNDR,b.SNDR);close_system(model,0);
end
T=array2table(rows,'VariableNames',{'phase','MATLAB_SNDR','Simulink_SNDR','MATLAB_signalPower','MATLAB_NDpower','Simulink_signalPower','Simulink_NDpower'});
avgA=10*log10(sum(rows(:,4))/sum(rows(:,5)));avgB=10*log10(sum(rows(:,6))/sum(rows(:,7)));
validation=struct('replay_peak_error_V',err,'MATLAB_powerAverage_SNDR_dB',avgA,'Simulink_powerAverage_SNDR_dB',avgB,...
 'powerAverage_difference_dB',avgB-avgA,'phases',rows(:,1).','scope','Ideal loop numerical comparison, not transistor accuracy');
writetable(T,fullfile(out,'simulink_validation.csv'));save(fullfile(out,'simulink_validation.mat'),'T','validation');
fid=fopen(fullfile(out,'validation.json'),'w');fprintf(fid,'%s',jsonencode(validation,PrettyPrint=true));fclose(fid);
build_simulink(p);close_system('ct_dsm3',0);disp(validation);
end
