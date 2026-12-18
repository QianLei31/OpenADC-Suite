function [seed,z] = sar16_random(seed)
%#codegen
% Reproducible xorshift32/Box-Muller; each call is a physical noise event.
seed=bitxor(seed,bitshift(seed,13)); seed=bitxor(seed,bitshift(seed,-17)); seed=bitxor(seed,bitshift(seed,5));
u=(double(seed)+.5)/4294967296;
seed=bitxor(seed,bitshift(seed,13)); seed=bitxor(seed,bitshift(seed,-17)); seed=bitxor(seed,bitshift(seed,5));
v=(double(seed)+.5)/4294967296;
z=sqrt(-2*log(u))*cos(2*pi*v);
end
