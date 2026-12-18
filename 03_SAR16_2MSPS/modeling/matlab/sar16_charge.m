function [v,cm] = sar16_charge(qm,active,tally,ref,P)
%#codegen
% Two nonlinear charge-conservation equations on EACH P/N split array.
% Q(v)=C0*(v+c1*v^2/2+c2*v^3/3), bridge and parasitics linear.
vm=zeros(2,1);
for k=1:2
    h=ref/2; common=(ref-P.vref)/2; a=active(k,:); b=tally(k,:);
    s1=common*a+h*b;
    s2=(common^2+h^2)*a+2*common*h*b;
    s3=(common^3+3*common*h^2)*a+(3*common^2*h+h^3)*b;
    cb=P.cb(k); H=P.ch(k)+P.cpH(k)+cb; L=P.cl(k)+P.cpL(k)+cb;
    determinant=H*L-cb^2;
    x=(L*(qm(k)+s1(1))+cb*s1(2))/determinant;
    z=(cb*(qm(k)+s1(1))+H*s1(2))/determinant;
    for it=1:3
        [qh,dh]=branch(x,P.ch(k),s1(1),s2(1),s3(1),P.c1(k),P.c2);
        [ql,dl]=branch(z,P.cl(k),s1(2),s2(2),s3(2),P.c1(k),P.c2);
        fh=qh+P.cpH(k)*x+cb*(x-z)-qm(k);
        fl=ql+P.cpL(k)*z+cb*(z-x);
        jh=dh+P.cpH(k)+cb; jl=dl+P.cpL(k)+cb; detj=jh*jl-cb^2;
        x=x-(jl*fh+cb*fl)/detj; z=z-(cb*fh+jh*fl)/detj;
    end
    vm(k)=x;
end
v=vm(1)-vm(2); cm=(vm(1)+vm(2))/2;
end
function [q,dq]=branch(v,c,a,b,d,c1,c2)
q=c*v-a+c1/2*(c*v^2-2*v*a+b)+c2/3*(c*v^3-3*v^2*a+3*v*b-d);
dq=c+c1*(c*v-a)+c2*(c*v^2-2*v*a+b);
end
