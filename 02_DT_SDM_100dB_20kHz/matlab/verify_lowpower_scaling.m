function r=verify_lowpower_scaling()
% Keep ideal STF/NTF by state similarity; use actual input capacitance in
% finite-bandwidth model. Noise and transistor nonlinearities are not included.
root=fileparts(mfilename('fullpath'));s=load(fullfile(root,'results','model_results.mat'),'results');
cfg=s.results.cfg;old=s.results.ABCD;
scale=.5/old(1,4);S=diag([scale 1 1]);
ABCD=blkdiag(S,1)*old*blkdiag(inv(S),eye(2));
[ntf,stf]=calculateTF(ABCD);[ntf0,stf0]=calculateTF(old);
z=exp(2i*pi*logspace(-5,log10(.49),1000));
assert(max(abs(evalTF(ntf,z)-evalTF(ntf0,z)))<1e-7);
assert(max(abs(evalTF(stf,z)-evalTF(stf0,z)))<1e-7);
caps=jsondecode(fileread(fullfile(root,'..','ota','results','sampled_noise','input_capacitance.json')));
CpOverCi=.1+caps.input_C_pF_per_side_at100kHz/40;
rows=[];
for fu=[5 8 10 12 15]
    ni=sdm_nonideal();ni.A0dB=70;ni.GBW_Hz=fu*1e6;ni.CpOverCi=CpOverCi;
    for bin=[51 997]
        n=0:cfg.N+cfg.warmup-1;u=.4*sin(2*pi*bin*n/cfg.N+cfg.phase);
        sim=sdm_simulate(u,ABCD,cfg,ni);m=sdm_measure(sim.outputV,cfg,bin);
        rows=[rows;fu,bin*cfg.fs/cfg.N,m.sndrDB,sim.statePeakV,sim.overloadCount]; %#ok<AGROW>
    end
end
r.table=array2table(rows,'VariableNames',{'OTA_GBW_MHz','Input_Hz','IdealQuantizationSNDR_dB', ...
    'FirstStatePeak_V','SecondStatePeak_V','ThirdStatePeak_V','Overloads'});
r.ABCD=ABCD;r.stateScale=S;r.Cs_pF=20;r.Ci_pF=40;r.CpOverCi=CpOverCi;
out=fullfile(root,'results','lowpower');if ~exist(out,'dir'),mkdir(out);end
writetable(r.table,fullfile(out,'scaling_bandwidth_scan.csv'));
save(fullfile(out,'lowpower_model.mat'),'r');disp(r.table);
end
