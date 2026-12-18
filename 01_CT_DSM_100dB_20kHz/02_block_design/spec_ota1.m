function spec_ota1()
% OTA1 load/current requirements from the ideal CT loop (model/ct_params,
% Hinf=1.5, -2 dBFS). Active summation: OTA1 drives R2 (to int2 virtual
% ground) and Rsum1 (to the summer virtual ground). Per-side quantities.
root='E:/analog_Design/ct_dsm_100dB_20kHz/model';addpath(root);
p=ct_params();Rin=6800;C1=1/(p.fs*p.k(1)*Rin);R2=20e3;Rs1=100e3/p.c(1);RL=1/(1/R2+1/Rs1);
fprintf('C1 = %.2f pF/side, load R2||Rsum1 = %.1f kOhm/side (R2 %.0fk, Rsum1 %.1fk)\n',C1*1e12,RL/1e3,R2/1e3,Rs1/1e3);
fine=0:.02:.98;iC=[];iL=[];x1=[];
for bin=[13 29 119]
 for ph=[.173 1.1 2.3]
  c=p;c.bin=bin;c.fin=bin*c.fs/c.N;c.phase=ph;r=simulate_ct(c);
  q=r.code;old=[p.dacInitial q(1:end-1)];w=2*pi*c.fin/c.fs;
  for f=fine
   u=c.amp*sin(w*((0:numel(q)-1)+f)+c.phase);dac=old;if f>=p.delay,dac=q;end
   iC=[iC (u(p.warmup:end)-dac(p.warmup:end))/(2*Rin)]; %#ok<AGROW>
  end
  x1=[x1 r.states(1,p.warmup:end)/2]; %#ok<AGROW>
 end
end
iLoad=max(abs(x1))/RL;
fprintf('C1 current per side: rms %.1f uA, 99.9%% %.1f uA, max %.1f uA\n',rms(iC)*1e6,prctile(abs(iC),99.9)*1e6,max(abs(iC))*1e6);
fprintf('x1 per side: rms %.1f mV, max %.1f mV -> load current max %.1f uA\n',rms(x1)*1e3,max(abs(x1))*1e3,iLoad*1e6);
fprintf('OTA1 output current per side (C1 + load) worst case %.1f uA\n',(max(abs(iC))+iLoad)*1e6);
% DAC step at the virtual ground: current step per side and the implied
% virtual-ground excursion for a given unity-gain frequency (first-order).
dstep=[];for bin=[29 119],c=p;c.bin=bin;c.fin=bin*c.fs/c.N;r=simulate_ct(c);dstep=[dstep abs(diff(r.code(p.warmup:end)))];end %#ok<AGROW>
di=dstep/(2*Rin);fprintf('DAC current step per side: rms %.1f uA, max %.1f uA\n',rms(di)*1e6,max(di)*1e6);
for gbw=[10 20 40]*1e6
 fprintf('  GBW %2.0f MHz: virtual-ground excursion ~ di/(2*pi*GBW*C1) = rms %.2f mV, max %.2f mV\n',gbw/1e6,rms(di)/(2*pi*gbw*C1)*1e3,max(di)/(2*pi*gbw*C1)*1e3);
end
end
