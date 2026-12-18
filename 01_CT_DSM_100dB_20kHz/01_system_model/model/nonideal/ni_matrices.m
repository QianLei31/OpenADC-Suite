function [A,B] = ni_matrices(p,n)
% 每个有限带宽 OTA 保留输出 v 和虚地误差 e：
% v' = w*(e-v/A0)
% (1+Cp/Ci)*e' = k*input - g*e - v'
% 不是在理想积分器后随意接一个低通滤波器。
[k,g,a,w,c] = ni_stage(p,n); finite=find(isfinite(w));
dim=3+numel(finite);A=zeros(dim);B=zeros(dim,1);
for j=1:3
    drive=zeros(1,dim);if j>1,drive(j-1)=k(j);end
    if isinf(w(j))
        A(j,:)=drive/(1+a(j));A(j,j)=-g(j)*a(j)/(1+a(j));
        if j==1,B(j)=k(1)/(1+a(1));end
    else
        e=3+find(finite==j);A(j,j)=-w(j)*a(j);A(j,e)=w(j);
        A(e,:)=(drive-A(j,:))/(1+c(j));A(e,e)=A(e,e)-g(j)/(1+c(j));
        if j==1,B(e)=k(1)/(1+c(1));end
    end
end
end
