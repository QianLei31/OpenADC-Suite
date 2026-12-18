function ref_ct_hybrid()
% MATLAB references for the Spectre CT hybrid runs (ideal loop, model/),
% same stimulus: -2 dBFS, phase 0, (N, bin) = (8192, 7) and (32768, 29).
% Also the expected thermal-noise floor from the assumed densities.
root='E:/analog_Design/ct_dsm_100dB_20kHz/model';addpath(root);addpath(fullfile(root,'nonideal'));
p=ct_params();
for cfg=[8192 1024 7; 32768 4096 29].'
 c=p;c.N=cfg(1);c.warmup=cfg(2);c.bin=cfg(3);c.fin=c.bin*c.fs/c.N;c.phase=0;
 r=simulate_ct(c);m=measure_sndr(r.code,c);
 fprintf('ideal loop N=%d bin %d (%.2f Hz), phase 0: SNDR %.2f dB, ND %.3f uV\n',c.N,c.bin,c.fin,m.SNDR,m.noiseRMS*1e6);
 for asd=[21.2 23.5 25]
  n=ni_params();n.inputNoise_nVrtHz=asd;s=[];
  for seed=1:3,n.seed=seed;q=simulate_nonideal(c,n);mm=measure_sndr(q.code,c);s(end+1)=mm.SNDR;end %#ok<AGROW>
  fprintf('   + white input noise %.1f nV/rtHz (3 seeds): %s dB\n',asd,mat2str(s,4));
 end
end
kB=1.380649e-23;T=300.15;fprintf('resistor floor 8kT(Rin+Rdac): %.2f nV/rtHz, %.2f uV in 20 kHz\n',sqrt(8*kB*T*13600)*1e9,sqrt(8*kB*T*13600*20e3)*1e6);
end
