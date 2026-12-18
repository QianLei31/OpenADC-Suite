function test_sdm_model(cfg,ABCD)
% Meaningful checks: FFT normalization/harmonics, known OSR noise power,
% native Delta-Sigma Toolbox agreement, and state-space NTF/STF identity.
c=cfg; c.N=2^16; c.toneBin=13;
n=0:c.N-1;
s=0.4*sin(2*pi*c.toneBin*n/c.N+0.173);
m=sdm_measure(s,c,c.toneBin);
assert(abs(m.signalRmsV-0.4/sqrt(2))<1e-10);
h=s+0.4*10^(-90/20)*sin(2*pi*3*c.toneBin*n/c.N+0.7);
mh=sdm_measure(h,c,c.toneBin);
assert(abs(mh.sndrDB-90)<0.01,'Harmonic must be counted in SNDR.');
rng(12); powers=zeros(1,32);
for j=1:numel(powers)
    z=sdm_measure(1e-3*randn(1,c.N),c,c.toneBin);
    % Sum all in-band bins, no artificial fundamental exclusion for this test.
    powers(j)=sum(z.binPowerV2(z.bandBins+1));
end
assert(abs(mean(powers)/(1e-6/c.OSR)-1)<0.1,'OSR/FFT normalization mismatch.');
% Guard against artificial low-bin noise from pre-window mean subtraction.
rng(19); e=1e-3*randn(1,c.N+3); shaped=diff(e,3);
ms=sdm_measure(shaped,c,c.toneBin);
assert(sum(ms.binPowerV2(ms.bandBins+1))<1e-16, ...
    'Spurious low-frequency leakage in shaped-noise FFT.');
u=0.23*sin(2*pi*(0:2047)/137+0.173);
ni=sdm_nonideal();
ours=sdm_simulate(u*cfg.Vunit,ABCD,cfg,ni);
[reference,xref]=simulateDSM((u*cfg.Vunit)/cfg.Vunit,ABCD,cfg.nlev,zeros(3,1));
assert(isequal(ours.code,reference),'Mismatch with toolbox simulateDSM.');
% Toolbox xn stores x[n+1], our trace stores x[n].
assert(max(abs(ours.stateV(:,2:end)/cfg.Vunit-xref(:,1:end-1)),[],'all')<1e-10);
A=ABCD(1:3,1:3);B1=ABCD(1:3,4);B2=ABCD(1:3,5);C=ABCD(4,1:3);D=ABCD(4,4);
[ntf,stf]=calculateTF(ABCD);
for f=[0.001 0.02 0.2 0.49]
    z=exp(2i*pi*f); Hn=1+C*((z*eye(3)-A-B2*C)\B2);
    Hs=D+C*((z*eye(3)-A-B2*C)\(B1+B2*D));
    assert(abs(Hn-evalTF(ntf,z))<1e-7);
    assert(abs(Hs-evalTF(stf,z))<1e-7 && abs(Hs-1)<1e-7);
end
fprintf('PASS: FFT amplitude, harmonic inclusion, OSR noise power, toolbox simulation, NTF/STF.\n');
end
