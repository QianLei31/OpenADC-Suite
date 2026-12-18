function sim = sdm_simulate(inputV, ABCD, cfg, ni)
% CIFF sample convention, exactly matching simulateDSM:
% y[n]=C*x[n]+D1*u[n]; v[n]=Q(y[n]);
% x[n+1]=A*x[n]+B1*u[n]+B2*dac(v[n]).
% All three states update SIMULTANEOUSLY from x[n]. No extra DAC delay.
% Matrix quantities use Delta-Sigma Toolbox units: levels -7,-5,...,+7.
% Physical state/input/output voltages = toolbox value * cfg.Vunit.
assert(isequal(size(ABCD), [4 5]) && ABCD(4,5)==0);
inputV = inputV(:).';
N = numel(inputV);
rng(ni.seed, 'twister');
kB = 1.380649e-23;
sampleSigma = sqrt(2*kB*(ni.temperatureC+273.15)/ni.Cs);
noiseV = hypot(sampleSigma, ni.otaInbandRmsV*sqrt(cfg.OSR))*randn(1,N);
% DAC mismatch: seven unit weights; mean removal separates gain from INL.
weights = 1 + ni.dacMismatchSigma*randn(1,cfg.nlev-1);
weights = weights/mean(weights);
assert(all(weights>0));
weightSum = sum(weights);
A = ABCD(1:3,1:3); B = ABCD(1:3,4:5);
C = ABCD(4,1:3); D1 = ABCD(4,4);
useSC=strcmp(ni.firstStageModel,'sc_onepole');
assert(useSC || strcmp(ni.firstStageModel,'legacy_proxy'));
if useSC
    sc=sdm_sc1_coeffs(ABCD,cfg,ni);
else
    assert(isinf(ni.GBW_Hz), 'Explicit GBW is available in sc_onepole mode only.');
end
u = inputV/cfg.Vunit;
noise = noiseV/cfg.Vunit;
gain = 10^(ni.A0dB/20);
% Small-error SC proxies. Actual leakage/coefficient errors depend on topology.
leak = abs(B(1,1))/gain;
coeffError = 1/(ni.beta*gain);
maxDelta = ni.SRdiffVperUs*1e6*ni.integrationTime/cfg.Vunit;
stateLimit = ni.stateLimitV/cfg.Vunit;
modifyFirst = isfinite(ni.A0dB) || isfinite(ni.GBW_Hz) || ...
    (useSC && isfinite(ni.GBWHold_Hz)) || isfinite(ni.Cs) || ni.otaInbandRmsV>0 || ...
    ni.settlingResidual~=0 || isfinite(ni.SRdiffVperUs);
x = zeros(3,1); virtualNode=0;
v = zeros(1,N); states = zeros(3,N); ytrace = zeros(1,N);
virtualTrace=zeros(1,N);
overload = 0; clips = 0; slews = 0; pointer = 0; unstable = false;
for n=1:N
    y = C*x+D1*u(n);
    q = 2*floor(0.5*y)+1;     % even number of levels: midrise quantizer
    q = min(cfg.nlev-1, max(-(cfg.nlev-1), q));
    overload = overload + (abs(y)>=cfg.nlev);
    if ni.dacMismatchSigma>0
        count = round((q+cfg.nlev-1)/2);
        if ni.DWA
            selected = mod(pointer+(0:count-1),cfg.nlev-1)+1;
            pointer = mod(pointer+count,cfg.nlev-1);
        else
            selected = 1:count;
        end
        dac = 2*sum(weights(selected))-weightSum;
    else
        dac = q;
    end
    xn = A*x+B*[u(n);dac];
    if modifyFirst
        if useSC
            % Full inter-phase memory. Noise enters as sampled input charge.
            delta=B(1,1)*(u(n)-dac+noise(n));
            output=sc.F(1,1)*x(1)+sc.F(1,2)*virtualNode+sc.G(1)*delta;
            virtualNext=sc.F(2,1)*x(1)+sc.F(2,2)*virtualNode+sc.G(2)*delta;
            xn(1)=output;
        else
            delta = xn(1)-x(1);
            delta = (1-coeffError)*delta-leak*x(1)+B(1,1)*noise(n);
            delta = delta*(1-ni.settlingResidual);
            if abs(delta)>maxDelta
                delta = sign(delta)*maxDelta;
                slews = slews+1;
            end
            xn(1) = x(1)+delta;
        end
    end
    clips = clips+any(abs(xn)>stateLimit);
    if useSC && modifyFirst
        % Hard output clipping is a behavioral bound, not an OTA rail model.
        virtualNext=virtualNext+(min(stateLimit,max(-stateLimit,xn(1)))-xn(1))/sc.mI;
    end
    xn = min(stateLimit,max(-stateLimit,xn));
    v(n)=q; states(:,n)=x; ytrace(n)=y;
    virtualTrace(n)=virtualNode;
    if useSC && modifyFirst, virtualNode=virtualNext; end
    x=xn;
    if any(~isfinite(x)) || max(abs(x))>1e8
        unstable=true;
        v(n+1:end)=NaN; states(:,n+1:end)=NaN; ytrace(n+1:end)=NaN;
        virtualTrace(n+1:end)=NaN;
        break
    end
end
sim.code = v;
sim.outputV = v*cfg.Vunit;
sim.stateV = states*cfg.Vunit;
sim.quantizerInputV = ytrace*cfg.Vunit;
sim.overloadCount = overload;
sim.stateClipCount = clips;
sim.slewCount = slews;
sim.unstable = unstable;
sim.dacWeights = weights;
sim.statePeakV = max(abs(sim.stateV),[],2).';
sim.stateMaxStepV = max(abs(diff(sim.stateV,1,2)),[],2).';
sim.virtualNodeV=virtualTrace*cfg.Vunit;
if useSC, sim.firstStage=sc; end
end
