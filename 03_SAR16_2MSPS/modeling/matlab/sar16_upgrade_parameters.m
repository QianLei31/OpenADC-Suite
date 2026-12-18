function P = sar16_upgrade_parameters(saved)
% Keep every old physical value; add only newly introduced protocol fields.
P=sar16_config('target'); fields=fieldnames(saved);
for k=1:numel(fields)
    if isfield(P,fields{k}), P.(fields{k})=saved.(fields{k}); end
end
P.algorithmVersion=2;
end
