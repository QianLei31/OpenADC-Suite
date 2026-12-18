function report=inspect_sar16_parity_v2
root=fileparts(fileparts(mfilename('fullpath'))); base=fullfile(root,'results','v2');
A=load(fullfile(base,'target_900k_final.mat'),'R');
B=load(fullfile(base,'simulink_900k_final.mat'),'R');
report=sar16_record_difference(A.R.frames,B.R.frames); disp(report);
end
