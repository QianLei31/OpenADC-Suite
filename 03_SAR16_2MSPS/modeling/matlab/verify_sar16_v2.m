function verify_sar16_v2
% Reproduce the v2 suite. Full transient sweeps can take several minutes.
root=fileparts(fileparts(mfilename('fullpath')));
build_sar16_model; sar16_ensure_mex;
t=runtests(fullfile(root,'tests')); assert(all([t.Passed]));
units=struct('total',numel(t),'passed',sum([t.Passed]),'failed',sum([t.Failed]), ...
    'names',{{t.Name}},'duration_s',[t.Duration]);
folder=fullfile(root,'results','v2'); if ~isfolder(folder), mkdir(folder); end
fid=fopen(fullfile(folder,'unit_tests.json'),'w');
fprintf(fid,'%s',jsonencode(units,'PrettyPrint',true)); fclose(fid);
P=sar16_config('target'); P.N=8192; P.toneBin=3687;
run_sar16_matlab(P,'v2/target_900k_final');
verify_sar16_dynamic_v2;
calFile=fullfile(root,'results','v2','target_900k_final.mat');
F=verify_sar16_faults_v2(calFile);
assert(F.corrected_worst_delta_code<=1);
M=static_sar16_v2(calFile,8,'matlab','v2/static_matlab_final');
S=static_sar16_v2(calFile,8,'rapid-accelerator','v2/static_simulink_final');
assert(isequal(M.primary_codes,S.primary_codes));
assert(isequal(M.packed_decisions,S.packed_decisions));
assert(M.corrected.summary.nonmonotonic_steps==0);
Q=verify_sar16_static_refine_v2(fullfile(root,'results','v2','static_matlab_final.mat'));
assert(Q.nonmonotonic_steps==0);
D=static_sar16_v2(calFile,8,'matlab','v2/static_descending_final',-1);
assert(D.corrected.summary.nonmonotonic_steps==0);
verify_sar16_seeds_v2;
verify_sar16_seed_refinement_v2;
end
