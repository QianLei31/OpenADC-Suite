function P = sar16_config(profile,chipSeed)
%SAR16_CONFIG Physical parameters and explicit, unverified design assumptions.
% Profiles: 'original' preserves Ron quadratic=0.35; 'target' assumes 0.001;
% 'ideal' removes mismatch/nonidealities for verification, not performance claims.
if nargin == 0, profile = 'target'; end
if nargin < 2, chipSeed=20261019; end
P.bits=16; P.fs=2e6; P.peak=2; P.vref=2.048; P.q=4/65536;
P.dt=1e-9; P.acquire=130e-9; P.overhead=20e-9;
P.settle=[ones(1,6)*10 ones(1,6)*7 ones(1,8)*4]*1e-9;
P.integrate=[ones(1,6)*2 ones(1,6)*4 ones(1,8)*10]*1e-9;
P.regen=4e-9; P.logic=1e-9;
P.calSettle=100e-9; P.calIntegrate=10e-9;
P.calM=4096; P.trimN=512; P.trimBits=12; P.trimRange=4e-3;
P.calMaxSEM=.01; P.algorithmVersion=2;
P.trimLSB=2e-6; P.calEnable=true; P.frac=16;
P.N=1024; P.warmup=32; P.toneBin=461; P.amplitude=P.peak*10^(-1/20);
P.source=0; P.dc=0; P.stepTime=2e-6; P.stepLow=-1; P.stepHigh=1;
P.rampStart=-2.02; P.rampStep=P.q/8; P.rampOrigin=0;
P.logDecimation=1; P.logMaxPoints=60000; P.seed=uint32(19781019);
P.Cu=60e-15; P.units=[512 256 128 64 32 16 16 8 4 2 1 128 128 64 32 16 8 4 2 1];
P.bank=[ones(1,11) ones(1,9)*2];
old=rng; rng(chipSeed,'twister');
P.caps=repmat(P.units,2,1)+.005*randn(2,20).*sqrt(P.units);
P.caps=P.caps.*(1+30e-6*[1;-.8]*linspace(-1,1,20));
P.dummy=1+.005*randn(2,1); P.cb=384/255*(1+.003*randn(2,1));
P.cpH=3*(1+.12*randn(2,1)); P.cpL=1*(1+.20*randn(2,1)); rng(old);
P.nominalW=int64(round(P.vref*[131072 65536 32768 16384 8192 4096 4096 2048 1024 512 256 128 128 64 32 16 8 4 2 1]/266368/P.q*2^P.frac));
P.loadCalibration=false; P.loadedW=P.nominalW; P.loadedTrim=0;
P.ron=100; P.ronQuad=.001; P.temperature=300;
P.c1=5e-6*[1.25;.75]; P.c2=15e-6;
P.noise=true; P.ktc=true; P.driverNoise=4e-6; P.jitter=.7e-12;
P.inj2=1e-6; P.inj3=1e-6; P.leak=100e-12;
P.daFraction=.4e-6; P.daTau=6/P.fs;
P.dacTau=.7e-9; P.dacTauQuad=.12;
P.refC=100e-9; P.refTau=12e-9; P.refLoadQuad=.18;
P.refCommonPPM=2; P.refBitPPM=.35; P.refRho=.35;
P.cmpNoise=12e-6; P.cmpCommonNoise=2e-6; P.cmpOffset=450e-6;
P.cmGain=.002; P.hysteresis=.5e-6; P.kick=1e-6; P.kickTau=1e-9;
P.preampGain=60; P.preampLeak=1e-6; P.preampSaturation=.8;
P.latchTau=.3e-9; P.latchValid=.2; P.latchSaturation=1;
P.supplyRipple=5e-3; P.psrr=76; P.supplyHz=125e3;
P.injectBit=0; P.injectError=0; % Verification-only bounded comparison error.
P.profile=1;
if strcmp(profile,'original'), P.ronQuad=.35; P.profile=0;
elseif strcmp(profile,'ideal')
    P.profile=2; P.caps=repmat(P.units,2,1); P.dummy=ones(2,1);
    P.cb=ones(2,1)*384/255; P.cpH=zeros(2,1); P.cpL=zeros(2,1);
    P.ronQuad=0; P.c1=zeros(2,1); P.c2=0;
    P.noise=false; P.ktc=false; P.jitter=0; P.inj2=0; P.inj3=0;
    P.leak=0; P.daFraction=0; P.dacTau=0; P.refC=Inf;
    P.cmpOffset=0; P.cmGain=0; P.hysteresis=0; P.kick=0;
    P.supplyRipple=0; P.calEnable=false;
elseif ~strcmp(profile,'target'), error('Unknown profile');
end
P.ch=sum(P.caps(:,1:11),2); P.cl=sum(P.caps(:,12:20),2)+P.dummy;
P.alpha=P.cb./(P.cl+P.cpL+P.cb);
P.ceff=(P.ch+P.cpH+P.cb.*(1-P.alpha))*P.Cu;
assert(abs(P.overhead+P.acquire+sum(P.settle+P.integrate+P.regen+P.logic)-1/P.fs)<1e-18);
end
