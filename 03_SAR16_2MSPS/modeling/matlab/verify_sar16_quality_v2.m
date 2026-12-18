function verify_sar16_quality_v2
% Keep test/result objects local when invoked through the MCP Live Editor API.
root=fileparts(fileparts(mfilename('fullpath'))); base=fullfile(root,'results','v2');
t=runtests(fullfile(root,'tests')); assert(all([t.Passed]));
units=struct('total',numel(t),'passed',sum([t.Passed]),'failed',sum([t.Failed]), ...
    'names',{{t.Name}},'duration_s',[t.Duration]);
fid=fopen(fullfile(base,'unit_tests.json'),'w');
fprintf(fid,'%s',jsonencode(units,'PrettyPrint',true)); fclose(fid);
files=[dir(fullfile(root,'matlab','*.m'));dir(fullfile(root,'tests','*.m'));dir(fullfile(root,'*.m'))];
analysis=struct('file',{},'issues',{});
for k=1:numel(files)
    analysis(k).file=fullfile(files(k).folder,files(k).name);
    analysis(k).issues=checkcode(analysis(k).file,'-id');
end
fid=fopen(fullfile(base,'code_analysis.json'),'w');
fprintf(fid,'%s',jsonencode(analysis,'PrettyPrint',true)); fclose(fid);
for k=1:numel(analysis)
    if ~isempty(analysis(k).issues), disp(analysis(k)); end
end
fprintf('Analyzed %d MATLAB files, %d findings.\n',numel(files),sum(cellfun(@numel,{analysis.issues})));
v=ver;
environment=struct('release',version('-release'),'version',version,'arch',computer('arch'), ...
    'execution','Configured official MathWorks MATLAB MCP');
environment.toolboxes=v(ismember({v.Name},{'MATLAB','Simulink','MATLAB Coder','Simulink Coder'}));
fid=fopen(fullfile(base,'environment.json'),'w');
fprintf(fid,'%s',jsonencode(environment,'PrettyPrint',true)); fclose(fid);
end
