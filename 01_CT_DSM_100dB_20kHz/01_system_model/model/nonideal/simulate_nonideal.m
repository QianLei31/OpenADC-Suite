function r = simulate_nonideal(p,n)
% 线性连续 OTA-RC 精确积分；主 DAC 失配/比较器在每拍更新。
% 输入噪声为连续白噪声；抖动/边沿不对称采用小时间偏差一阶近似。
if isequal(n,ni_params()),r=simulate_ct(p);r.parameters=n;return;end % 全关直接复用已验证基线
[A,B]=ni_matrices(p,n);dim=size(A,1);F=expm(A);
nonlinear=any(isfinite(n.gmLinearRange_V));
if nonlinear
 assert(n.inputNoise_nVrtHz==0 && n.jitter_ps==0 && n.edgeSkew_ps==0,'Nonlinear OTA screen must be separate from noise/edge approximation.');
 assert(all(isfinite(n.GBW_Hz(isfinite(n.gmLinearRange_V)))),'Finite gm range requires finite GBW.');
end
delay=p.delay+n.delayError_Ts;assert(delay>=0 && delay<1);
Gnew=ni_integral(A,B,1-delay);Gold=ni_integral(A,B,1)-Gnew;
edge=expm(A*(1-delay))*B;
count=p.N+p.warmup;t=(0:count-1)*p.Ts;
E=expm([A B;zeros(1,dim) 2i*pi*p.fin/p.fs]);
force=p.amp*imag(E(1:dim,end)*exp(1i*(2*pi*p.fin/p.fs*(0:count-1)+p.phase)));
noise=ni_noise(A,B,p,n,count);
weights=1+n.dacMismatch*randn(RandStream('mt19937ar','Seed',n.seed+1),1,7);
assert(all(weights>0));weights=weights/mean(weights);
jitter=n.jitter_ps*1e-12*p.fs*randn(RandStream('mt19937ar','Seed',n.seed+2),1,count);
compNoise=n.comparatorNoise_Vrms*randn(RandStream('mt19937ar','Seed',n.seed+4),1,count);
thresholds=(-6:2:6)*p.unit+n.comparatorOffset_V;assert(all(diff(thresholds)>0));
assert(max(abs(jitter))+abs(n.edgeSkew_ps)*1e-12*p.fs/2<=0.01,'Edge perturbation is too large for first-order model.');
edgeBound=max(abs(jitter))+abs(n.edgeSkew_ps)*1e-12*p.fs/2;
assert(delay-edgeBound>=0 && delay+edgeBound<1,'DAC edge crosses a sampling boundary.');
x=zeros(dim,1);oldDAC=p.dacInitial;oldCode=p.dacInitial;pointer=0;
r.code=zeros(1,count);r.states=zeros(3,count);r.qInput=zeros(1,count);r.dac=zeros(1,count);
for j=1:count
    y=p.c*x(1:3)-p.eld*(1+n.eldGainError)*oldCode;
    level=sum(y+compNoise(j)>=thresholds);q=(2*level-7)*p.unit;
    if n.DWA,selected=mod(pointer+(0:level-1),7)+1;pointer=mod(pointer+level,7);
    else,selected=1:level;end
    if n.dacMismatch==0,dac=q;else,dac=p.unit*(2*sum(weights(selected))-7);end
    dt=jitter(j)+.5*n.edgeSkew_ps*1e-12*p.fs*sign(dac-oldDAC);
    r.code(j)=q;r.states(:,j)=x(1:3);r.qInput(j)=y;r.dac(j)=dac;
    if nonlinear
        x=ni_advance(x,j-1,delay,oldDAC,A,B,p,n);
        x=ni_advance(x,j-1+delay,1-delay,dac,A,B,p,n);
    else
        x=F*x+force(:,j)-Gold*oldDAC-Gnew*dac+noise(:,j)+edge*dt*(dac-oldDAC);
    end
    oldCode=q;oldDAC=dac;
    if any(~isfinite(x))||max(abs(x(1:3)))>10,r.code(j:end)=NaN;break;end
end
r.time=t;r.weights=weights;r.statePeak=max(abs(r.states),[],2).';
r.overloadsAll=sum(abs(r.qInput)>=8*p.unit);
r.overloadsRetained=sum(abs(r.qInput(p.warmup+1:end))>=8*p.unit);
r.parameters=n;
end
