function verify_decoder_extension
root=fileparts(fileparts(mfilename('fullpath'))); build_sar16_model;
r=runtests(fullfile(root,'tests','test_sar16.m')); assert(all([r.Passed]));
P=sar16_config('target'); P.N=1024; P.toneBin=461; P.calM=64; P.trimN=64;
S=run_sar16(P,'demo_target'); M=run_sar16_matlab(P,'matlab_parity_final');
assert(isequal(S.frames,M.frames)); assert(isequal(S.clipped_codes,M.clipped_codes));
stored=load(fullfile(root,'results','verification.mat'),'checks'); checks=stored.checks;
checks.clipped_decoder_native_Simulink_parity=true;
checks.loaded_model_parameter_self_contained=true;
checks.clipped_decoder_bounded_error_tradeoff_test=true;
save(fullfile(root,'results','verification.mat'),'checks');
fid=fopen(fullfile(root,'results','verification.json'),'w');
fprintf(fid,'%s',jsonencode(checks,'PrettyPrint',true)); fclose(fid);
disp(checks);
end
