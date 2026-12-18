function export_dt_pictures()
% PNG pictures of dt_sdm3_full.slx (top level + every subsystem) into results/.
here = fileparts(mfilename('fullpath')); out = fullfile(here, 'results'); if ~exist(out, 'dir'), mkdir(out); end
build_dt_slx(dt_sim_params('P12_hybrid'), 'dt_sdm3_full');
sys = ['dt_sdm3_full'; find_system('dt_sdm3_full', 'SearchDepth', 1, 'BlockType', 'SubSystem')];
for k = 1:numel(sys)
    nm = regexprep(sys{k}, '[^A-Za-z0-9]+', '_');
    print(['-s' sys{k}], '-dpng', '-r110', fullfile(out, [nm '.png']));
end
close_system('dt_sdm3_full', 0);
build_dt_slx(dt_sim_params('ideal'));   % keep the ideal version as the saved default
close_system('dt_sdm3_full', 0);
fprintf('%d pictures written to %s\n', numel(sys), out);
end
