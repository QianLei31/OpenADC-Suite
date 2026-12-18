function qm = sar16_sample_charge(sh,P)
%#codegen
qm=zeros(2,1);
for k=1:2
    x=sh(k); z=P.alpha(k)*x; cb=P.cb(k);
    for n=1:3
        q=P.cl(k)*(z+P.c1(k)*z^2/2+P.c2*z^3/3);
        dq=P.cl(k)*(1+P.c1(k)*z+P.c2*z^2);
        z=z-(q+P.cpL(k)*z+cb*(z-x))/(dq+P.cpL(k)+cb);
    end
    qm(k)=P.ch(k)*(x+P.c1(k)*x^2/2+P.c2*x^3/3)+P.cpH(k)*x+cb*(x-z);
end
end
