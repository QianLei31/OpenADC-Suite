function [s,y,words,W] = sar16_step(s,u,t,P)
%#codegen
% One physical time step; no precomputed code stream or per-frame ADC oracle.
% phase 0 reset, 1 track, 2 DAC settle, 3 integrate, 4 regenerate, 5 logic.
s.valid=false; s.bitEvent=false; s.cal.update=false;
if s.started
    h=P.dt; s.ticks=s.ticks+1;
    if s.phase==0 || s.phase==1
        s.refDrop=s.refDrop*exp(-h/P.refTau);
        if s.phase==1
            if s.cal.mode<2, actual=zeros(1,3); else, actual=u; end
            s.sh=sar16_track(s.sh,actual,P);
        end
    else
        [s.dac,avg]=sar16_pole(s.dac,s.base,-s.sensitivity*s.refDrop,s.tau,P.refTau,h);
        s.refDrop=s.refDrop*exp(-h/P.refTau); s.holdTime=s.holdTime+h; s.bitAge=s.bitAge+h;
        if s.phase==3
            leak=P.leak/mean(P.ceff)*(s.holdTime-h/2)*s.held/P.peak;
            ripple=P.supplyRipple*10^(-P.psrr/20)*sin(2*pi*P.supplyHz*(t-h/2));
            memory=P.hysteresis*s.lastBit+P.kick*s.lastBit*exp(-(s.bitAge-h/2)/P.kickTau);
            input=s.held-avg-leak+P.cmpOffset-s.cal.trim+s.cmpCommon+P.cmGain*s.cm+memory+ripple;
            a=exp(-h/P.preampLeak);
            s.preamp=a*s.preamp+(P.preampGain/10e-9)*P.preampLeak*(1-a)*input;
            s.preamp=max(-P.preampSaturation,min(P.preampSaturation,s.preamp));
        elseif s.phase==4
            s.latch=max(-P.latchSaturation,min(P.latchSaturation,s.latch*exp(h/P.latchTau)));
        end
    end
    if s.ticks>=s.duration
        s.ticks=0;
        if s.phase==0
            s.phase=1; s.duration=round(P.acquire/P.dt);
            s.active=zeros(2,2); s.tally=zeros(2,2); s.bits=zeros(1,20);
            s.dac=0; s.preamp=0; s.latch=0; s.lastBit=0;
        elseif s.phase==1
            s.held=s.sh(1)-s.sh(2); s.sampleTime=t;
            error=0;
            if P.noise
                [s.seed,z]=sar16_random(s.seed);
                if P.ktc, error=error+z*sqrt(1.380649e-23*P.temperature*sum(1./P.ceff)); end
                [s.seed,z]=sar16_random(s.seed); error=error+z*P.driverNoise;
                [s.seed,z]=sar16_random(s.seed);
                if s.cal.mode==2, error=error+z*P.jitter*(u(3)-u(1))/h; end
                [s.seed,z]=sar16_random(s.seed); s.cmpCommon=z*P.cmpCommonNoise;
                [s.seed,z]=sar16_random(s.seed);
                s.refCommon=P.refRho*s.refCommon+sqrt(1-P.refRho^2)*z*P.refCommonPPM*1e-6;
            end
            a=s.held/P.peak;
            error=error+P.inj2*(2*a^2-1)+P.inj3*(4*a^3-3*a)+P.daFraction*(s.da-s.held);
            s.da=s.da+(1-exp(-1/P.fs/P.daTau))*(s.held-s.da);
            s.held=s.held+error;
            sampled=s.sh+[error;-error]/2;
            s.qm=sar16_sample_charge(sampled,P); s.holdTime=0; s.bitAge=0;
            if s.cal.mode==0
                s.bit=20;
            elseif s.cal.mode==1
                s=sar16_switch(s,s.cal.target,s.cal.polarity,P); s.bit=s.cal.target+1;
            else, s.bit=1;
            end
            s=sar16_refresh(s,P); s.phase=2;
            if s.cal.mode<2, s.duration=round(P.calSettle/h); else, s.duration=round(P.settle(s.bit)/h); end
        elseif s.phase==2
            s.phase=3; s.preamp=0;
            if s.cal.mode<2, s.duration=round(P.calIntegrate/h); else, s.duration=round(P.integrate(s.bit)/h); end
        elseif s.phase==3
            if s.cal.mode<2, ti=P.calIntegrate; else, ti=P.integrate(s.bit); end
            gain=P.preampGain/10e-9*P.preampLeak*(1-exp(-ti/P.preampLeak));
            if P.noise
                [s.seed,z]=sar16_random(s.seed);
                s.preamp=s.preamp+gain*z*P.cmpNoise*sqrt(10e-9/ti)*sqrt(P.temperature/300);
            end
            if s.cal.mode==2 && s.bit==P.injectBit, s.preamp=s.preamp+gain*P.injectError; end
            s.latch=s.preamp; s.phase=4; s.duration=round(P.regen/h);
        elseif s.phase==4
            if abs(s.latch)<P.latchValid && P.noise
                [s.seed,z]=sar16_random(s.seed); s.cmpBit=2*double(z>=0)-1;
                s.metaCount=s.metaCount+1;
            else
                s.cmpBit=2*double(s.latch>=0)-1;
            end
            s.bits(s.bit)=s.cmpBit; s.bitEvent=true;
            s.phase=5; s.duration=round(P.logic/h);
        else
            if s.bit==20
                if s.cal.mode<2
                    s.cal=sar16_cal_accept(s.cal,s.bits,P.calM,P.trimN,P.trimBits,P.trimLSB,P.calMaxSEM);
                else
                    s.finishedBits=s.bits; s.valid=true; s.frame=s.frame+1;
                end
                s.phase=0; s.duration=round(P.overhead/h);
            else
                s=sar16_switch(s,s.bit,s.cmpBit,P); s.lastBit=s.cmpBit;
                s.bit=s.bit+1; s=sar16_refresh(s,P); s.phase=2;
                if s.cal.mode<2, s.duration=round(P.calSettle/h); else, s.duration=round(P.settle(s.bit)/h); end
            end
        end
    end
else, s.started=true;
end
residue=s.held-s.dac-P.leak/mean(P.ceff)*s.holdTime*s.held/P.peak;
vin=u(3); if s.cal.mode<2, vin=0; end
node=s.held; if s.phase==1, node=s.sh(1)-s.sh(2); end
y=[vin node residue s.dac P.vref*(1+s.refCommon+s.refBit)-s.refDrop s.preamp s.latch s.phase s.bit s.cal.mode double(s.valid) double(s.cal.done) double(s.cal.fail) s.frame s.cal.trim s.cal.target s.cmpBit s.refDrop double(s.cal.update) double(s.bitEvent) s.sampleTime double(s.metaCount)];
words=s.finishedBits; W=s.cal.W;
end
