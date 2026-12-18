function finalize_sar16_v2
% Recheck the delivered sources, render diagnostics and verify the default
% isolated native runner without repeating the already-saved full sweeps.
root=fileparts(fileparts(mfilename('fullpath'))); base=fullfile(root,'results','v2');
verify_sar16_quality_v2;
plot_sar16_v2;
report_sar16_v2;
P=sar16_config('ideal'); P.N=64; P.toneBin=29; P.warmup=2; P.logMaxPoints=1000;
S=run_sar16(P,'v2/final_artifact_smoke','rapid-accelerator');
M=run_sar16_matlab(P,'v2/final_artifact_smoke_matlab');
q=sar16_record_difference(S.frames,M.frames);
assert(q.digital_column_differences==0 && q.time_difference_s<=1e-15 ...
    && q.analog_voltage_difference_V<=1e-15);
q.model=fullfile(root,'models','sar16_time_domain.slx');
q.scope_buffer_points=60000;
q.static_record_columns={'time','primary_code','packed_20bit_word','cal_done','cal_fail'};
fid=fopen(fullfile(base,'final_artifact_check.json'),'w');
fprintf(fid,'%s',jsonencode(q,'PrettyPrint',true)); fclose(fid);
fprintf('Final source, figure, report and default-runner checks completed.\n');
end
