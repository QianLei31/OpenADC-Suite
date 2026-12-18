function values = sar16_log_matrix(log)
% Simulink retains row-vector signals as 1 x channels x samples.
n=numel(log.time);
if n==0, values=zeros(0,0); return; end
raw=log.signals.values;
if ~ismatrix(raw) || size(raw,1)==1
    values=reshape(raw,[],n).';
else
    values=raw;
end
end
