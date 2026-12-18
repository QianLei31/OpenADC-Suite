function parity=verify_sar16_native_static_v2
% Full native scan and exact comparison, with large arrays local to a function.
root=fileparts(fileparts(mfilename('fullpath'))); base=fullfile(root,'results','v2');
S=static_sar16_v2(fullfile(base,'target_900k_final.mat'),8, ...
    'rapid-accelerator','v2/static_simulink_final');
A=load(fullfile(base,'static_matlab_final.mat'),'S');
parity=struct('backend','Simulink rapid-accelerator, compact logger','samples',S.samples, ...
    'primary_code_differences',sum(S.primary_codes~=A.S.primary_codes), ...
    'comparison_word_differences',sum(S.packed_decisions~=A.S.packed_decisions));
assert(parity.primary_code_differences==0 && parity.comparison_word_differences==0);
fid=fopen(fullfile(base,'static_parity.json'),'w');
fprintf(fid,'%s',jsonencode(parity,'PrettyPrint',true)); fclose(fid);
disp(parity);
end
