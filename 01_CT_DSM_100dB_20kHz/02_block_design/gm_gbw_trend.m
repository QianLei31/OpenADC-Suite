function gm_gbw_trend()
% Trend check for the OTA1 in-band distortion hypothesis: first-stage tanh
% (weak-inversion pair, Vlin ~ 2nUT ~ 67 mV differential) driven by the
% high-frequency virtual-ground error; OTA2/3 ideal. Same stimulus as the
% Spectre hybrid N=8192 runs (bin 7, phase 0, -2 dBFS). MATLAB nonideal model.
root='E:/analog_Design/ct_dsm_100dB_20kHz/model';addpath(root);addpath(fullfile(root,'nonideal'));
p=ct_params();p.N=8192;p.warmup=1024;p.bin=7;p.fin=p.bin*p.fs/p.N;p.phase=0;
fprintf('GBW MHz | Vlin mV | SNDR dB | HD3 dBc\n');
for gbw=[13 17.6 26.5]
 for vlin=[Inf 67 134]
  n=ni_params();n.A0_dB=[93 Inf Inf];n.GBW_Hz=[gbw*1e6 Inf Inf];n.CpOverCi=[.05 0 0];n.gmLinearRange_V=[vlin*1e-3 Inf Inf];
  r=simulate_nonideal(p,n);m=measure_sndr(r.code,p);
  Ps=sum(m.power(p.bin+(0:2)));h3=10*log10(sum(m.power(3*p.bin+(0:2)))/Ps);
  fprintf('%7.1f | %7.0f | %7.2f | %7.1f\n',gbw,vlin,m.SNDR,h3);
 end
end
end
