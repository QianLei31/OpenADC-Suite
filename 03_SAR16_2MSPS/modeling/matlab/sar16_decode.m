function [weighted,interval,invalid] = sar16_decode(bits,W)
%#codegen
% Weighted reconstruction preserves redundant error recovery. The interval
% result is an explicit diagnostic; hard early bounds can destroy recovery.
peak=bitshift(int64(1),31); low=-peak; high=peak; prefix=int64(0);
invalid=false;
for j=1:20
    if bits(j)>0, low=max(low,prefix); else, high=min(high,prefix); end
    if low>high, invalid=true; end
    prefix=prefix+int64(bits(j))*W(j);
end
weighted=double(max(int64(0),min(int64(65535),bitshift(prefix+peak,-16))));
if low<=high
    interval=double(max(int64(0),min(int64(65535),bitshift(low+high+2*peak,-17))));
else
    interval=weighted; % Explicit flagged fallback, never silent clipping.
end
end
