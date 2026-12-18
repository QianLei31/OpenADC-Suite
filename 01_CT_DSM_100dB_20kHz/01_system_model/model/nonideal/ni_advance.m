function x = ni_advance(x,t,duration,dac,A,B,p,n)
% 固定 DAC 相位内的 RK4；非线性作用于 OTA 虚地误差，不是输出限幅。
[~,~,invA,w,cp]=ni_stage(p,n);active=find(isfinite(n.gmLinearRange_V));
assert(all(n.gmLinearRange_V(active)>0) && n.phaseSteps>=1);
finite=find(isfinite(w));e=zeros(size(active));
for j=1:numel(active),e(j)=3+find(finite==active(j));end
steps=max(1,ceil(duration*n.phaseSteps));h=duration/steps;
for j=1:steps
 a=rhs(x,t);b=rhs(x+h*a/2,t+h/2);c=rhs(x+h*b/2,t+h/2);d=rhs(x+h*c,t+h);
 x=x+h*(a+2*b+2*c+d)/6;t=t+h;
end
    function dx=rhs(v,tau)
        u=p.amp*sin(2*pi*p.fin/p.fs*tau+p.phase);dx=A*v+B*(u-dac);
        for i=1:numel(active)
            s=active(i);range=n.gmLinearRange_V(s);
            desired=w(s)*range*tanh((v(e(i))-invA(s)*v(s))/range);
            delta=desired-dx(s);dx(s)=desired;dx(e(i))=dx(e(i))-delta/(1+cp(s));
        end
    end
end
