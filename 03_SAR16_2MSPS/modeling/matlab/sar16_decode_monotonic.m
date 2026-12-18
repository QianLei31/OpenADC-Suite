function codes = sar16_decode_monotonic(bits,W)
%#codegen
% Clipped decision-tree intervals: monotonic in decision-word order, but
% an early erroneous comparison becomes an irreversible bound. This is an
% explicit alternative, not a redundancy-preserving performance cure.
n=size(bits,1); peak=bitshift(int64(1),31);
lo=repmat(-peak,n,1); hi=repmat(peak,n,1); prefix=zeros(n,1,'int64');
for j=1:20
    bound=min(max(prefix,lo),hi); positive=bits(:,j)>0;
    lo(positive)=bound(positive); hi(~positive)=bound(~positive);
    prefix=prefix+int64(bits(:,j))*W(j);
end
codes=double(max(int64(0),min(int64(65535),bitshift(lo+hi+2*peak,-17))));
end
