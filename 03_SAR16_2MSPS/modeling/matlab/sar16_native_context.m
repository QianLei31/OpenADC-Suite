function cleanup=sar16_native_context(root)
% Keep generated native artifacts out of the source working directory.
% Existing isolated suite directories are respected for parallel MCP runs.
previous=pwd; buildRoot=fullfile(root,'build');
cleanup=[];
if startsWith([previous filesep],[buildRoot filesep],'IgnoreCase',true), return; end
folder=fullfile(buildRoot,'native_default'); work=fullfile(folder,'work');
if ~isfolder(work), mkdir(work); end
config=Simulink.fileGenControl('getConfig'); cache=fullfile(folder,'cache');
if ~strcmp(config.CacheFolder,cache)
    if bdIsLoaded('sar16_time_domain'), close_system('sar16_time_domain',0); end
end
cd(work); cleanup=onCleanup(@()cd(previous));
Simulink.fileGenControl('set','CacheFolder',cache, ...
    'CodeGenFolder',fullfile(folder,'codegen'),'createDir',true);
end
