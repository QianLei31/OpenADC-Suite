function [A, B] = ct_matrices(p)
% 归一化时间 tau=t/Ts：dx/dtau=A*x+B*(u-dac)。
A = [0 0 0; p.k(2) 0 0; 0 p.k(3) 0]/p.RCscale;
B = [p.k(1); 0; 0]/p.RCscale;
end
