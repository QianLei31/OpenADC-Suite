function test_sc1_nonideal(cfg,ABCD)
% Analytic limits + independent continuous-time ODE integration of both phases.
ni=sdm_nonideal();sc=sdm_sc1_coeffs(ABCD,cfg,ni);
assert(norm(sc.F-[1 -sc.mH;0 0])<1e-12 && norm(sc.G-[1;0])<1e-12);
ni.A0dB=60;sc=sdm_sc1_coeffs(ABCD,cfg,ni);
x0=.21;z0=[x0;-x0*sc.invA];increment=.13;
zn=sc.F*z0+sc.G*increment;
assert(abs(zn(1)-(sc.staticRho*x0+sc.staticIncrementFactor*increment))<1e-12);
assert(abs(zn(2)+sc.invA*zn(1))<1e-12);
ni.GBW_Hz=0;sc=sdm_sc1_coeffs(ABCD,cfg,ni);
assert(norm(sc.F(1,:)-[1 0])<1e-12 && sc.G(1)==0);
ni.GBW_Hz=8e6;ni.A0dB=50;sc=sdm_sc1_coeffs(ABCD,cfg,ni);
z=[.2;-.015];increment=.12;
qH=sc.mH*z(2)-z(1);
opts=odeset('RelTol',1e-10,'AbsTol',1e-12);
% Independent ODE solved in ns to keep time scales well-conditioned.
odeH=@(~,o) -2*pi*ni.GBW_Hz*1e-9*((qH+o)/sc.mH+sc.invA*o);
[~,vH]=ode45(odeH,[0 sc.holdTime*1e9],z(1),opts);
qI=qH-increment;
odeI=@(~,o) -2*pi*ni.GBW_Hz*1e-9*((qI+o)/sc.mI+sc.invA*o);
[~,vI]=ode45(odeI,[0 sc.integrationTime*1e9],vH(end),opts);
expected=[vI(end);(qI+vI(end))/sc.mI];
actual=sc.F*z+sc.G*increment;
assert(max(abs(actual-expected))<1e-9,'Phase recurrence disagrees with ODE.');
% Charge at the end of each full step equals remaining previous charge
% minus the injected sampled charge, even when the virtual node is unsettled.
assert(abs(sc.mI*actual(2)-actual(1)-qI)<1e-12);
% Dynamic memory cannot be replaced by a scalar loss at low GBW.
assert(abs(sc.F(1,2))>0 && abs(actual(2)+sc.invA*actual(1))>1e-6);
% Validate switching off nonidealities against native toolbox checks.
test_sdm_model(cfg,ABCD);
fprintf('PASS: SC ideal/DC/zero-BW limits, charge conservation, independent two-phase ODE, virtual-node memory.\n');
end
