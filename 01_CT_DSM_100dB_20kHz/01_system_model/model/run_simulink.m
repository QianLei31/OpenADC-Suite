function result = run_simulink()
% 与 MATLAB 使用同一参数、输入相位、启动周期及 FFT 口径。
p=ct_params();folder=fileparts(mfilename('fullpath'));out=fullfile(folder,'results');if ~exist(out,'dir'),mkdir(out);end
model=build_simulink(p);tic;simout=sim(model);elapsed=toc;
log=simout.get('code_log');code=reshape(log.Data,1,[]);
assert(numel(code)==p.N+p.warmup,'Simulink code count mismatch.');
m=measure_sndr(code,p);r=simulate_ct(p);ref=measure_sndr(r.code,p);
first=find(code~=r.code,1);if isempty(first),first=NaN;end
result=struct('SNDR_dB',m.SNDR,'MATLAB_SNDR_dB',ref.SNDR,'delta_dB',m.SNDR-ref.SNDR,...
 'first_different_sample',first,'code_equal_fraction',mean(code==r.code),'elapsed_s',elapsed,'samples',numel(code));
save(fullfile(out,'simulink_baseline.mat'),'p','code','m','result');
fid=fopen(fullfile(out,'simulink_summary.json'),'w');fprintf(fid,'%s',jsonencode(result,PrettyPrint=true));fclose(fid);
disp(result);close_system(model,0);
end
