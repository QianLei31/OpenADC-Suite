function T=run_gm_sweep()
% 虚地软饱和敏感度；参数均为假设，不当作 OTA 的实测 SR。
folder=fileparts(mfilename('fullpath'));addpath(fileparts(folder));out=fullfile(folder,'results');p=ct_params();rows=[];
for range=[Inf .2 .1 .05 .02 .01]
 n=ni_params();n.A0_dB=[70 Inf Inf];n.GBW_Hz=[20e6 Inf Inf];n.CpOverCi=[.1 0 0];n.gmLinearRange_V=[range Inf Inf];
 r=simulate_nonideal(p,n);m=measure_sndr(r.code,p);
 rows=[rows;range 2*pi*20*range m.SNDR m.noiseRMS*1e6 r.overloadsRetained max(r.statePeak)]; %#ok<AGROW>
 fprintf('gm range=%g V, SNDR=%.3f dB\n',range,m.SNDR);
end
T=array2table(rows,'VariableNames',{'gmLinearRange_V','AsymptoticSlew_VperUs','SNDR_dB','ND_uVrms','OverloadsRetained','StatePeak_V'});
writetable(T,fullfile(out,'gm_sweep.csv'));save(fullfile(out,'gm_sweep.mat'),'p','T');
% Fixed-input/DAC segment convergence check avoids closed-loop code divergence.
n.gmLinearRange_V=[.05 Inf Inf];[A,B]=ni_matrices(p,n);x=zeros(size(A,1),1);
n.phaseSteps=64;a=ni_advance(x,0,1,.5,A,B,p,n);n.phaseSteps=128;b=ni_advance(x,0,1,.5,A,B,p,n);
err=max(abs(a-b));assert(err<1e-7,'Nonlinear phase solver needs refinement.');
fid=fopen(fullfile(out,'gm_solver_check.txt'),'w');fprintf(fid,'64 vs 128 steps, fixed input/DAC: max state difference %.9g V\n',err);fclose(fid);fprintf('gm solver difference %.3g V\n',err);
end
