function result = run_nonideal_simulink()
folder=fileparts(mfilename('fullpath'));addpath(fileparts(folder));out=fullfile(folder,'results');if ~exist(out,'dir'),mkdir(out);end
p=ct_params();n=ni_params();n.A0_dB=[70 60 60];n.GBW_Hz=[20e6 10e6 5e6];n.CpOverCi=[.1 .1 .1];
model=build_nonideal_simulink(p,n);tic;simout=sim(model);elapsed=toc;
log=simout.get('code_log');ref=simulate_nonideal(p,n);a=measure_sndr(ref.code,p);b=measure_sndr(log.Data,p);
result=struct('MATLAB_SNDR_dB',a.SNDR,'Simulink_SNDR_dB',b.SNDR,'delta_dB',b.SNDR-a.SNDR,'elapsed_s',elapsed,'parameters',n);
save(fullfile(out,'simulink_comparison.mat'),'result','ref','simout');
fid=fopen(fullfile(out,'simulink_comparison.json'),'w');fprintf(fid,'%s',jsonencode(result,PrettyPrint=true));fclose(fid);
disp(result);close_system(model,0);
end
