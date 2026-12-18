function sc = sdm_sc1_coeffs(ABCD,cfg,ni)
% Exact phase solution within a SIMPLE, LINEAR SC half-circuit model.
% Cs is isolated/sampled in hold phase, then injects charge and connects to
% the virtual node during integration. Ci feedback and Cp shunt stay attached.
% OTA: dvo/dt = -2*pi*GBW*(vx + vo/A0). vo is continuous at clock edges.
% q = Q/Ci = m*vx-vo, m=1+Cp/Ci (+Cs/Ci in integration).
% Charge is conserved in each phase. Switching Cs resets its sampled charge.
% Memory vector z=[vo;vx] retains an incompletely settled virtual node.
assert(norm(ABCD(1,1:3)-[1 0 0])<1e-12, 'SC mapping needs an uncoupled first integrator.');
assert(ABCD(1,4)>0 && abs(ABCD(1,4)+ABCD(1,5))<1e-12, ...
    'SC mapping needs equal and opposite signal/DAC capacitor coefficients.');
assert(isreal(ni.A0dB) && isscalar(ni.A0dB) && ni.A0dB>0);
assert(isscalar(ni.GBW_Hz) && ni.GBW_Hz>=0);
assert(isscalar(ni.CpOverCi) && isfinite(ni.CpOverCi) && ni.CpOverCi>=0);
assert(ni.integrationTime>0 && ni.integrationTime<1/cfg.fs);
assert(ni.settlingResidual==0, 'Use GBW_Hz, not an additional settlingResidual, for sc_onepole.');
assert(isinf(ni.SRdiffVperUs), 'sc_onepole is linear; finite SR requires a nonlinear phase solver.');
a=ABCD(1,4); p=ni.CpOverCi;
invA=10^(-ni.A0dB/20);
tH=ni.holdTime;
if isnan(tH), tH=1/cfg.fs-ni.integrationTime; end
assert(isfinite(tH) && tH>=0 && tH+ni.integrationTime<=1/cfg.fs*(1+1e-12));
fuH=ni.GBWHold_Hz;
if isnan(fuH), fuH=ni.GBW_Hz; end
assert(isscalar(fuH) && fuH>=0);
mH=1+p; mI=1+p+a;
[eH,gH]=phase(mH,invA,fuH,tH);
[eI,gI]=phase(mI,invA,ni.GBW_Hz,ni.integrationTime);
% At disconnection, Cs takes away Cs*vx_old. Remaining charge qH:
qRow=[-1 mH];
holdRow=[eH 0]-gH*qRow;
outputRow=eI*holdRow-gI*qRow;
sc.F=[outputRow;(qRow+outputRow)/mI];
% Input to G is the IDEAL output increment a*(u-v), not input voltage.
sc.G=[gI;(gI-1)/mI];
sc.a=a;sc.p=p;sc.invA=invA;sc.mH=mH;sc.mI=mI;
sc.betaHold=1/mH;sc.betaIntegration=1/mI;
sc.holdTime=tH;sc.integrationTime=ni.integrationTime;
sc.GBW_Hz=ni.GBW_Hz;sc.GBWHold_Hz=fuH;sc.A0dB=ni.A0dB;
sc.holdResidual=eH;sc.integrationResidual=eI;
sc.staticRho=(1+mH*invA)/(1+mI*invA);
sc.staticIncrementFactor=1/(1+mI*invA);
end

function [e,g]=phase(m,invA,fu,t)
if t==0 || fu==0
    e=1;g=0;
elseif isinf(fu)
    e=0;g=1/(1+m*invA);
else
    exponent=2*pi*fu*(1/m+invA)*t;
    e=exp(-exponent);
    g=-expm1(-exponent)/(1+m*invA);
end
end
