function [codes,projected,recovered] = sar16_decode_robust(bits,W)
%#codegen
% Stateless reconciliation using only comparator words and measured weights.
% Large clipped-tree errors never replace redundant weighted reconstruction.
% Small projections must also be compatible with terminal quantization.
% No input value, previous output, ramp ordering or physical plant is read.
n=size(bits,1); peak=bitshift(int64(1),31); total=zeros(n,1,'int64');
for j=1:20, total=total+int64(bits(:,j))*W(j); end
weighted=double(max(int64(0),min(int64(65535),bitshift(total+peak,-16))));
clipped=sar16_decode_monotonic(bits,W);
% A half OUTPUT LSB envelope is deliberately wider than the final internal
% sub-LSB capacitor. It protects against small deterministic terminal errors
% as well as the ideal terminal quantization uncertainty.
radius=int64(32768);
low=double(max(int64(0),min(int64(65535),bitshift(total+peak-radius,-16))));
high=double(max(int64(0),min(int64(65535),bitshift(total+peak+radius,-16))));
% If the true residue is within +/-0.5 output LSB, each admissible output is
% at most
% one code from every possible ideal 16-bit result in that residue interval.
admissible=abs(clipped-weighted)<=1 & clipped>=high-1 & clipped<=low+1;
codes=weighted; codes(admissible)=clipped(admissible);
projected=admissible & clipped~=weighted;
recovered=~admissible & clipped~=weighted;
end
