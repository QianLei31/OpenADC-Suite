function run_sar16_native_suite_v2(part)
% Give independent native builds their own working/cache/codegen directories.
% The source model and all evidence still use absolute project paths.
root=fileparts(fileparts(mfilename('fullpath')));
folder=fullfile(root,'build',['native_' part]);
if ~isfolder(folder), mkdir(folder); end
previous=pwd; cleanup=onCleanup(@()cd(previous)); cd(folder);
Simulink.fileGenControl('set','CacheFolder',fullfile(folder,'cache'), ...
    'CodeGenFolder',fullfile(folder,'codegen'),'createDir',true);
if bdIsLoaded('sar16_time_domain'), close_system('sar16_time_domain',0); end
if strcmp(part,'static')
    verify_sar16_native_static_v2;
elseif strcmp(part,'dynamic')
    verify_sar16_dynamic_v2('rapid-accelerator',true);
else
    error('Expected static or dynamic native suite.');
end
end
