% Add only this project's directories; do not reset the MATLAB/MCP path.
sar16_root=fileparts(mfilename('fullpath'));
addpath(fullfile(sar16_root,'matlab'),fullfile(sar16_root,'tests'),fullfile(sar16_root,'models'));
fprintf('SAR16 ready. P=sar16_config(''target''); R=run_sar16(P,''demo'');\n');
