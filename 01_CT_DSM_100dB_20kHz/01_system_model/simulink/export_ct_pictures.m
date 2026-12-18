function export_ct_pictures()
% PNG pictures of ct_sdm3_full.slx (circuit_v2 preset: top level + subsystems) into results/.
here = fileparts(mfilename('fullpath')); out = fullfile(here, 'results'); if ~exist(out, 'dir'), mkdir(out); end
build_ct_slx(ct_sim_params('circuit_v2'), 'ct_sdm3_full');
sys = ['ct_sdm3_full'; find_system('ct_sdm3_full', 'SearchDepth', 1, 'BlockType', 'SubSystem')];
for k = 1:numel(sys)
    nm = regexprep(sys{k}, '[^A-Za-z0-9]+', '_');
    print(['-s' sys{k}], '-dpng', '-r110', fullfile(out, [nm '.png']));
end
close_system('ct_sdm3_full', 0);
fprintf('%d pictures written to %s\n', numel(sys), out);
end
