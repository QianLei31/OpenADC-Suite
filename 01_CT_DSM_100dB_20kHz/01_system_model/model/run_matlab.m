function report = run_matlab()
% 主入口：理想模型、幅频扫描、FFT 能量校验和 NTF 三阶检查。
out=fullfile(fileparts(mfilename('fullpath')),'results');if ~exist(out,'dir'),mkdir(out);end
p=ct_params(); r=simulate_ct(p); m=measure_sndr(r.code,p);
u=p.amp*sin(2*pi*p.bin*(0:p.N-1)/p.N+p.phase);
test=measure_sndr(u,p);assert(abs(test.signalRMS-p.amp/sqrt(2))<1e-10);
% 环路 sampled-pulse 的 z 域 NTF，不依赖外部 Delta-Sigma Toolbox。
[A,B]=ct_matrices(p);F=expm(A);G=@(h)(h*eye(3)+h^2*A/2+h^3*A^2/6)*B;
Ad=[F -(G(1)-G(1-p.delay));zeros(1,4)];Bd=[-G(1-p.delay);1];C=[p.c -p.eld];
f=logspace(log10(200),log10(2000),100);ntf=zeros(size(f));
for j=1:numel(f),z=exp(2i*pi*f(j)/p.fs);ntf(j)=1/(1-C*((z*eye(4)-Ad)\Bd));end
slope=polyfit(log10(f),20*log10(abs(ntf)),1);assert(abs(slope(1)-60)<.5);
rows=[];
for bin=[13 29 119]
 for phase=[.173 1.1 2.3]
  c=p;c.bin=bin;c.fin=bin*c.fs/c.N;c.phase=phase;
  s=simulate_ct(c);v=measure_sndr(s.code,c);
  rows=[rows; c.fin phase v.SNDR s.overloadsAll s.overloadsRetained s.statePeak]; %#ok<AGROW>
 end
end
T=array2table(rows,'VariableNames',{'fin_Hz','phase_rad','SNDR_dB','OverloadsAll','OverloadsAfterWarmup','x1peak_V','x2peak_V','x3peak_V'});
writetable(T,fullfile(out,'matlab_sweep.csv'));
report=struct('nominal_SNDR_dB',m.SNDR,'NTF_slope_dB_per_dec',slope(1),'state_peak_V',r.statePeak,...
 'input_peak_V',p.amp,'Hinf',p.Hinf,'noise_enabled',false,'scope','Ideal CT loop only; no OTA noise/nonlinearity, DAC mismatch or clock jitter.');
save(fullfile(out,'matlab_baseline.mat'),'p','r','m','T','report');
fid=fopen(fullfile(out,'matlab_summary.json'),'w');fprintf(fid,'%s',jsonencode(report,PrettyPrint=true));fclose(fid);
fprintf('Ideal MATLAB SNDR %.3f dB; NTF slope %.3f dB/dec\n',m.SNDR,slope(1));disp(T);
end
