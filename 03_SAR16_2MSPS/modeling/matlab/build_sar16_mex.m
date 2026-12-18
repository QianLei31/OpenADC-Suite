function build_sar16_mex
% Optional acceleration for MATLAB-only sweeps; Simulink needs no such MEX.
root=fileparts(fileparts(mfilename('fullpath'))); P=sar16_config('target');
cfg=coder.config('mex'); cfg.GenerateReport=false;
folder=fullfile(root,'codegen','batch'); if ~isfolder(folder), mkdir(folder); end
old=pwd; cleanup=onCleanup(@()cd(old)); cd(fullfile(root,'matlab'));
codegen('-config',cfg,'sar16_batch','-args',{P,0},'-d',folder,'-o','sar16_batch_mex');
end
