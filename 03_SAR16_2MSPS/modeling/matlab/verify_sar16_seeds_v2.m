function report=verify_sar16_seeds_v2
% Two held-out mismatch samples. This is a robustness check, not Monte Carlo.
root=fileparts(fileparts(mfilename('fullpath'))); seeds=[20261020 20261021];
report=repmat(struct('chip_seed',0,'SNDR_dB',0,'maximum_SEM_LSB',0, ...
    'static_backsteps',0,'weighted_backsteps',0,'unobserved_codes_at_grid',0),numel(seeds),1);
for k=1:numel(seeds)
    P=sar16_config('target',seeds(k)); P.N=8192; P.toneBin=3687;
    label=sprintf('v2/chip_%d_dynamic',seeds(k));
    R=run_sar16_matlab(P,label);
    S=static_sar16_v2(fullfile(root,'results',[label '.mat']),8,'matlab', ...
        sprintf('v2/chip_%d_static',seeds(k)));
    report(k).chip_seed=seeds(k); report(k).SNDR_dB=R.metrics.corrected.SNDR_dB;
    report(k).maximum_SEM_LSB=R.metrics.maximumWeightSEM_LSB;
    report(k).static_backsteps=S.corrected.summary.nonmonotonic_steps;
    report(k).weighted_backsteps=S.weighted.summary.nonmonotonic_steps;
    report(k).unobserved_codes_at_grid=S.corrected.summary.unobserved_interior_codes_at_grid;
end
save(fullfile(root,'results','v2','held_out_seeds.mat'),'report');
fid=fopen(fullfile(root,'results','v2','held_out_seeds.json'),'w');
fprintf(fid,'%s',jsonencode(report,'PrettyPrint',true)); fclose(fid);
disp(report);
assert(all([report.static_backsteps]==0),'A held-out mismatch sample has static backsteps.');
end
