function report=verify_sar16_seed_refinement_v2
% Resolve finite-grid uncertainty for each held-out mismatch sample.
root=fileparts(fileparts(mfilename('fullpath'))); base=fullfile(root,'results','v2');
report=jsondecode(fileread(fullfile(base,'held_out_seeds.json')));
for k=1:numel(report)
    seed=report(k).chip_seed;
    Q=verify_sar16_static_refine_v2(fullfile(base,sprintf('chip_%d_static.mat',seed)), ...
        sprintf('v2/chip_%d_refinement',seed));
    report(k).fine_regions=Q.regions; report(k).fine_samples=Q.samples;
    report(k).fine_backsteps=Q.nonmonotonic_steps;
    report(k).remaining_unobserved_after_refinement=numel(Q.remaining_unobserved_codes);
end
save(fullfile(base,'held_out_seeds.mat'),'report');
fid=fopen(fullfile(base,'held_out_seeds.json'),'w');
fprintf(fid,'%s',jsonencode(report,'PrettyPrint',true)); fclose(fid);
assert(all([report.fine_backsteps]==0),'Fine-grid backsteps in a held-out mismatch sample.');
disp(report);
end
