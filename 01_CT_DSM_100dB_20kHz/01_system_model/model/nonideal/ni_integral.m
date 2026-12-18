function G = ni_integral(A,B,h)
% 精确计算 integral_0^h exp(A*t)*B dt，兼容奇异 A。
N=size(A,1);E=expm([A B;zeros(1,N+1)]*h);G=E(1:N,end);
end
