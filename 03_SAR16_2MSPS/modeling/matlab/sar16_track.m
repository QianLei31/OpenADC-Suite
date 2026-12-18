function sh = sar16_track(sh,u,P)
%#codegen
% Continuous nonlinear track ODE, RK4. Both physical sides are integrated.
for side=1:2
    sgn=3-2*side; v=sh(side); h=P.dt;
    k1=rhs(v,sgn*u(1)/2,P,side);
    k2=rhs(v+h*k1/2,sgn*u(2)/2,P,side);
    k3=rhs(v+h*k2/2,sgn*u(2)/2,P,side);
    k4=rhs(v+h*k3,sgn*u(3)/2,P,side);
    sh(side)=v+h*(k1+2*k2+2*k3+k4)/6;
end
end
function y=rhs(v,vin,P,k)
vl=P.alpha(k)*v; cb=P.cb(k); c1=P.c1(k); c2=P.c2;
for n=1:3
    q=P.cl(k)*(vl+c1*vl^2/2+c2*vl^3/3);
    dq=P.cl(k)*(1+c1*vl+c2*vl^2);
    vl=vl-(q+P.cpL(k)*vl+cb*(vl-v))/(dq+P.cpL(k)+cb);
end
dh=P.ch(k)*(1+c1*v+c2*v^2);
dl=P.cl(k)*(1+c1*vl+c2*vl^2);
cap=(dh+P.cpH(k)+cb-cb^2/(dl+P.cpL(k)+cb))*P.Cu;
res=P.ron*(1+P.ronQuad*(2*v/P.peak)^2);
y=(vin-v)/(res*cap);
end
