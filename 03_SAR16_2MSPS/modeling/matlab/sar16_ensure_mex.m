function sar16_ensure_mex
% Rebuild after a model-source change; never silently run a stale simulator.
root=fileparts(fileparts(mfilename('fullpath')));
binary=dir(fullfile(root,'matlab',['sar16_batch_mex.' mexext]));
deps={'config','batch','step','initial','source','track','charge','sample_charge', ...
    'pole','random','cal_init','cal_accept','decode','decode_monotonic','decode_robust','switch','refresh'};
stale=isempty(binary);
if ~stale
    for k=1:numel(deps)
        source=dir(fullfile(root,'matlab',['sar16_' deps{k} '.m']));
        if isempty(source) || source.datenum>binary.datenum, stale=true; break; end
    end
end
if stale
    clear sar16_batch_mex
    build_sar16_mex;
end
end
