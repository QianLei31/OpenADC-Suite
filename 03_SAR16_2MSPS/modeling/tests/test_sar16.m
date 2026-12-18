function tests = test_sar16
tests=functiontests(localfunctions);
end
function setupOnce(testCase)
root=fileparts(fileparts(mfilename('fullpath')));
addpath(fullfile(root,'matlab')); testCase.TestData.root=root;
end
function testTimingAndIntegerOutput(testCase)
P=sar16_config('ideal'); P.source=1; P.dc=.371; P.N=32; P.toneBin=13;
s=sar16_initial(P); times=[]; codes=[];
for k=0:1600
    t=k*P.dt; [s,y,b,w]=sar16_step(s,sar16_source(t,P),t,P);
    if y(11)
        times(end+1)=t; codes(end+1)=sar16_decode(b,w); %#ok<AGROW>
    end
end
verifyEqual(testCase,numel(codes),3);
verifyLessThan(testCase,max(abs(times-(1:3)/P.fs)),1e-18);
verifyLessThanOrEqual(testCase,max(abs(codes-floor((P.dc+P.peak)/P.q))),1);
end
function testLinearTrackingAnalytic(testCase)
P=sar16_config('ideal'); P.N=1024; P.toneBin=461;
omega=2*pi*P.toneBin*P.fs/P.N; sh=zeros(2,1); t=0;
for k=1:300
    t=k*P.dt; sh=sar16_track(sh,sar16_source(t,P),P);
end
tau=P.ron*P.ceff(1); H=1/(1+1i*omega*tau);
expected=P.amplitude*imag(H*(exp(1i*omega*t)-exp(-t/tau)));
verifyLessThan(testCase,abs(sh(1)-sh(2)-expected),2e-8);
end
function testNonlinearTrackingRefinement(testCase)
P=sar16_config('original'); P.noise=false; P.N=1024; P.toneBin=461;
out=zeros(1,3);
for j=1:3
    P.dt=1e-9/2^(j-1); sh=zeros(2,1);
    for k=1:round(130e-9/P.dt)
        sh=sar16_track(sh,sar16_source(k*P.dt,P),P);
    end
    out(j)=sh(1)-sh(2);
end
verifyLessThan(testCase,abs(out(2)-out(3)),1e-8);
verifyLessThan(testCase,abs(out(2)-out(3)),abs(out(1)-out(2)));
end
function testPoleAgainstIndependentOde(testCase)
for tau=[.7 12 12.000001 18]*1e-9
    tr=12e-9; h=10e-9; initial=.2; base=-.7; amp=.031;
    [last,avg]=sar16_pole(initial,base,amp,tau,tr,h);
    % Rescale time to ns to avoid solver tolerances near zero physical time.
    f=@(t,z) [(-z(1)+base+amp*exp(-t*1e-9/tr))/(tau/1e-9);z(1)];
    [~,z]=ode45(f,[0 h/1e-9],[initial;0],odeset('RelTol',1e-11,'AbsTol',1e-13));
    verifyLessThan(testCase,abs(last-z(end,1)),2e-9);
    verifyLessThan(testCase,abs(avg-z(end,2)/(h/1e-9)),2e-9);
end
end
function testChargeIndependentIndividualCapacitors(testCase)
P=sar16_config('target'); held=1.37; sh=[held;-held]/2;
qm=sar16_sample_charge(sh,P); active=zeros(2,2); tally=zeros(2,2); bottom=zeros(2,20);
for j=1:20
    b=2*mod(j,2)-1; bank=P.bank(j);
    for side=1:2
        active(side,bank)=active(side,bank)+P.caps(side,j);
        tally(side,bank)=tally(side,bank)+(2*side-3)*b*P.caps(side,j);
        bottom(side,j)=(2*side-3)*b*P.vref/2;
    end
    [v,cm]=sar16_charge(qm,active,tally,P.vref,P);
    found=zeros(2,1);
    for side=1:2
        x=[(3-2*side)*held/2;0];
        for it=1:8
            f=direct_charge(x,bottom(side,:),qm(side),P,side);
            jac=zeros(2,2); epsv=1e-5;
            for col=1:2
                d=zeros(2,1); d(col)=epsv;
                jac(:,col)=(direct_charge(x+d,bottom(side,:),qm(side),P,side)-direct_charge(x-d,bottom(side,:),qm(side),P,side))/(2*epsv);
            end
            x=x-jac\f;
        end
        found(side)=x(1);
        verifyLessThan(testCase,max(abs(direct_charge(x,bottom(side,:),qm(side),P,side))),1e-9);
    end
    verifyLessThan(testCase,abs(v-(found(1)-found(2))),1e-11);
    verifyLessThan(testCase,abs(cm-mean(found)),1e-11);
end
end
function f=direct_charge(x,bottom,qm,P,side)
qh=0; ql=0;
for j=1:20
    voltage=x(P.bank(j))-bottom(j);
    q=P.caps(side,j)*(voltage+P.c1(side)*voltage^2/2+P.c2*voltage^3/3);
    if P.bank(j)==1, qh=qh+q; else, ql=ql+q; end
end
z=x(2); ql=ql+P.dummy(side)*(z+P.c1(side)*z^2/2+P.c2*z^3/3);
f=[qh+P.cpH(side)*x(1)+P.cb(side)*(x(1)-x(2))-qm; ...
    ql+P.cpL(side)*x(2)+P.cb(side)*(x(2)-x(1))];
end
function testCalibrationSignAndFixedPoint(testCase)
P=sar16_config('ideal'); d=sar16_cal_init(P.nominalW,true,P.trimRange); d.mode=1;
truth=double(P.nominalW); truth(12)=truth(12)*1.001;
for n=1:16
    bits=zeros(1,20); residue=-d.polarity*truth(d.target);
    for j=d.target+1:20
        bits(j)=2*double(residue>=0)-1; residue=residue-bits(j)*truth(j);
    end
    d=sar16_cal_accept(d,bits,8,8,12,P.trimLSB);
end
verifyFalse(testCase,d.fail); verifyEqual(testCase,d.target,11);
verifyLessThanOrEqual(testCase,abs(double(d.W(12))-truth(12)),double(P.nominalW(20)));
end
function testRedundantErrorAndFlaggedInterval(testCase)
P=sar16_config('ideal'); w=double(P.nominalW)*P.q/2^16;
threshold=w(1)-sum(w(2:5)); x=threshold+.005; prefix=0; bits=zeros(1,20);
for j=1:20
    e=0; if j==6, e=-.01; end
    bits(j)=2*double(x-prefix+e>=0)-1; prefix=prefix+bits(j)*w(j);
end
[weighted,interval,invalid]=sar16_decode(bits,P.nominalW);
verifyLessThanOrEqual(testCase,abs(weighted-floor((x+P.peak)/P.q)),1);
verifyTrue(testCase,invalid); verifyEqual(testCase,interval,weighted);
clipped=sar16_decode_monotonic(bits,P.nominalW);
verifyGreaterThan(testCase,abs(clipped-floor((x+P.peak)/P.q)),10);
end
