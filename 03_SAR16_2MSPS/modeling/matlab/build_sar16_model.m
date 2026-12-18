function model = build_sar16_model()
%BUILD_SAR16_MODEL Rebuild editable native Simulink model from source.
root=fileparts(fileparts(mfilename('fullpath'))); addpath(fullfile(root,'matlab'));
model='sar16_time_domain'; destination=fullfile(root,'models',[model '.slx']);
if bdIsLoaded(model), close_system(model,0); end
new_system(model); load_system('simulink');
set_param(model,'Solver','FixedStepDiscrete','FixedStep','P.dt','StopTime','sar16_stop_time(P)', ...
    'SaveTime','off','SaveOutput','off','ReturnWorkspaceOutputs','on', ...
    'SignalLogging','off','BlockReduction','on','DefaultParameterBehavior','Inlined', ...
    'SimulationMode','rapid-accelerator');
mw=get_param(model,'ModelWorkspace'); assignin(mw,'P',sar16_config('target'));
set_param(model,'InitFcn','sar16_validate(getVariable(get_param(bdroot,''ModelWorkspace''),''P''));');
set_param(model,'PostLoadFcn','addpath(fullfile(fileparts(fileparts(get_param(bdroot,''FileName''))),''matlab''));');
add_block('simulink/Sources/Digital Clock',[model '/Physical clock'],'SampleTime','P.dt','Position',[35 100 90 135]);
add_block('simulink/User-Defined Functions/MATLAB Function',[model '/Analog stimulus'],'Position',[150 80 300 155]);
set_script([model '/Analog stimulus'],sprintf('function u = source(t,P)\n%%#codegen\nu=sar16_source(t,P);\nend'));
core=[model '/SAR analog and calibration loop']; add_block('built-in/Subsystem',core,'Position',[380 70 640 225]);
add_block('simulink/Sources/In1',[core '/vin_3point'],'Position',[25 60 55 80]);
add_block('simulink/Sources/In1',[core '/time'],'Port','2','Position',[25 120 55 140]);
add_block('simulink/User-Defined Functions/MATLAB Function',[core '/Time step engine'],'Position',[125 45 355 155]);
set_script([core '/Time step engine'],sprintf(['function [trace,word,weights,quality] = tick(u,t,P)\n%%#codegen\n' ...
    'persistent state\nif isempty(state), state=sar16_initial(P); end\n' ...
    '[state,trace,word,weights]=sar16_step(state,u,t,P);\n' ...
    'quality=[state.cal.sem(1:12) double(state.cal.qualityValid)];\nend']));
outs={'trace','decision_word','calibrated_weights','calibration_quality'};
for k=1:4
    add_block('simulink/Sinks/Out1',[core '/' outs{k}],'Port',num2str(k),'Position',[425 45+55*k 455 65+55*k]);
    add_line(core,['Time step engine/' num2str(k)],[outs{k} '/1'],'autorouting','on');
end
add_line(core,'vin_3point/1','Time step engine/1'); add_line(core,'time/1','Time step engine/2');
note=Simulink.Annotation(core,sprintf(['States: track/hold -> nonlinear charge -> finite DAC/reference settling\n' ...
    '-> preamp integration -> latch regeneration -> SAR bit decisions.\n' ...
    'Foreground trim and +/- forced-cap calibration use the same plant.\n' ...
    'Open sar16_step.m and the separate physical/digital functions to edit.']));
note.Position=[25 270 525 365];
add_block('simulink/User-Defined Functions/MATLAB Function',[model '/Integer reconstruction'],'Position',[740 160 935 245]);
set_script([model '/Integer reconstruction'],sprintf(['function [codes,clipped,weighted] = reconstruction(word,W,valid,P)\n%%#codegen\n' ...
    'persistent lastCodes lastClip lastWeighted\n' ...
    'if isempty(lastCodes), lastCodes=zeros(1,4); lastClip=0; lastWeighted=0; end\n' ...
    'if valid>0\n[raw,~,~]=sar16_decode(word,P.nominalW);\n[a,b,bad]=sar16_decode(word,W);\n' ...
    'primary=sar16_decode_robust(word,W);\nlastCodes=[raw primary b double(bad)];\n' ...
    'lastClip=sar16_decode_monotonic(word,W); lastWeighted=a;\nend\n' ...
    'codes=lastCodes; clipped=lastClip; weighted=lastWeighted;\nend']));
add_block('simulink/User-Defined Functions/MATLAB Function',[model '/Observation enables'],'Position',[730 40 915 105]);
set_script([model '/Observation enables'],sprintf(['function [valid,update,fullValid,staticValid] = flags(trace,P)\n' ...
    'valid=trace(11); update=trace(19);\n' ...
    'fullValid=valid*double(P.source~=3); staticValid=valid*double(P.source==3);\nend']));
add_block('simulink/Signal Attributes/Data Type Conversion',[model '/Weights for display'], ...
    'OutDataTypeStr','double','Position',[745 260 930 285]);
record=[model '/Record conversions']; make_logger(record,'frames',5,[1010 105 1200 235]);
cal=[model '/Record calibration']; make_logger(cal,'calibration',3,[1010 295 1200 380]);
make_logger([model '/Clipped decoder comparison'],'clipped_codes',2,[1010 425 1200 490]);
add_block('simulink/User-Defined Functions/MATLAB Function',[model '/Compact static record'], ...
    'Position',[1010 525 1200 590]);
set_script([model '/Compact static record'],sprintf(['function record=compact(t,codes,word,trace,valid)\n%%#codegen\n' ...
    'record=zeros(1,5);\nif valid>0\npacked=uint32(0);\n' ...
    'for j=1:20, if word(j)>0, packed=bitor(packed,bitshift(uint32(1),j-1)); end; end\n' ...
    'record=[t codes(2) double(packed) trace(12) trace(13)];\nend\nend']));
make_logger([model '/Record static conversions'],'static_frames',1,[1270 520 1440 595]);
add_block('simulink/Sinks/To Workspace',[model '/Transient trace'],'VariableName','trace', ...
    'SaveFormat','Structure With Time','MaxDataPoints','P.logMaxPoints', ...
    'Decimation','P.logDecimation','Position',[740 310 935 350]);
add_block('simulink/User-Defined Functions/MATLAB Function',[model '/Scope signals'],'Position',[350 350 545 460]);
set_script([model '/Scope signals'],sprintf(['function [nodes,comparator,sar,cal] = views(trace)\n' ...
    'nodes=trace([1 2 3 4]); comparator=trace([6 7]);\n' ...
    'sar=trace([8 9 11]); cal=trace([10 12 13 16]);\nend']));
scopeNames={'Sampling and DAC','Preamp and latch','SAR clocks','Calibration state'};
for k=1:4
    add_block('simulink/Sinks/Scope',[model '/' scopeNames{k}],'Position',[650+200*mod(k-1,2) 395+80*floor((k-1)/2) 800+200*mod(k-1,2) 440+80*floor((k-1)/2)]);
    set_param([model '/' scopeNames{k}],'OpenAtSimulationStart','off');
    config=get_param([model '/' scopeNames{k}],'ScopeConfiguration');
    config.DataLoggingLimitDataPoints=true;
    config.DataLoggingMaxPoints='60000';
    add_line(model,['Scope signals/' num2str(k)],[scopeNames{k} '/1'],'autorouting','on');
end
add_line(model,'Physical clock/1','Analog stimulus/1','autorouting','on');
add_line(model,'Physical clock/1','SAR analog and calibration loop/2','autorouting','on');
add_line(model,'Analog stimulus/1','SAR analog and calibration loop/1','autorouting','on');
add_line(model,'SAR analog and calibration loop/1','Observation enables/1','autorouting','on');
add_line(model,'SAR analog and calibration loop/2','Integer reconstruction/1','autorouting','on');
add_line(model,'SAR analog and calibration loop/3','Integer reconstruction/2','autorouting','on');
add_line(model,'SAR analog and calibration loop/3','Weights for display/1','autorouting','on');
add_line(model,'Observation enables/3','Record conversions/Trigger','autorouting','on');
add_line(model,'Observation enables/1','Integer reconstruction/3','autorouting','on');
add_line(model,'Observation enables/2','Record calibration/Trigger','autorouting','on');
add_line(model,'Observation enables/3','Clipped decoder comparison/Trigger','autorouting','on');
add_line(model,'Observation enables/4','Record static conversions/Trigger','autorouting','on');
add_line(model,'Physical clock/1','Compact static record/1','autorouting','on');
add_line(model,'Integer reconstruction/1','Compact static record/2','autorouting','on');
add_line(model,'SAR analog and calibration loop/2','Compact static record/3','autorouting','on');
add_line(model,'SAR analog and calibration loop/1','Compact static record/4','autorouting','on');
add_line(model,'Observation enables/4','Compact static record/5','autorouting','on');
add_line(model,'Compact static record/1','Record static conversions/1','autorouting','on');
add_line(model,'Integer reconstruction/2','Clipped decoder comparison/1','autorouting','on');
add_line(model,'Integer reconstruction/3','Clipped decoder comparison/2','autorouting','on');
sources={'Physical clock/1','Integer reconstruction/1','SAR analog and calibration loop/1','SAR analog and calibration loop/2','Weights for display/1'};
for k=1:5, add_line(model,sources{k},['Record conversions/' num2str(k)],'autorouting','on'); end
add_line(model,'SAR analog and calibration loop/1','Record calibration/1','autorouting','on');
add_line(model,'Weights for display/1','Record calibration/2','autorouting','on');
add_line(model,'SAR analog and calibration loop/4','Record calibration/3','autorouting','on');
add_line(model,'SAR analog and calibration loop/1','Transient trace/1','autorouting','on');
add_line(model,'SAR analog and calibration loop/1','Scope signals/1','autorouting','on');
set_param([model '/SAR analog and calibration loop'],'BackgroundColor','lightBlue');
set_param([model '/Integer reconstruction'],'BackgroundColor','green');
note=Simulink.Annotation(model,sprintf(['16-bit / 2 MSPS SAR | dt = 1 ns | real time-domain feedback\n' ...
    '20 comparisons / conversion; 130 ns track + 20 ns reset + 350 ns conversion\n' ...
    'Original Ron(V) and target assumptions are separate profiles.\n' ...
    'Primary reconstruction: quantization-guarded interval projection + redundant recovery.']));
note.Position=[35 660 1440 755];
save_system(model,destination); fprintf('Built %s\n',destination);
end
function set_script(path,source)
rt=sfroot; chart=rt.find('-isa','Stateflow.EMChart','Path',path); chart.Script=source;
if contains(source,',P)')
    data=chart.find('-isa','Stateflow.Data','Name','P');
    if isempty(data), data=Stateflow.Data(chart); data.Name='P'; end
    data.Scope='Parameter'; data.Tunable=false;
end
end
function make_logger(path,name,nports,position)
add_block('built-in/Subsystem',path,'Position',position);
add_block('simulink/Ports & Subsystems/Trigger',[path '/Trigger'],'TriggerType','rising','Position',[160 10 180 30]);
add_block('simulink/Signal Routing/Mux',[path '/Collect'],'Inputs',num2str(nports),'Position',[170 60 175 60+45*nports]);
for j=1:nports
    nm=['data' num2str(j)];
    add_block('simulink/Sources/In1',[path '/' nm],'Port',num2str(j),'Position',[30 45+45*j 60 65+45*j]);
    add_line(path,[nm '/1'],['Collect/' num2str(j)]);
end
add_block('simulink/Sinks/To Workspace',[path '/Store'],'VariableName',name,'SaveFormat','Structure With Time', ...
    'MaxDataPoints','inf','Position',[235 80 350 125]);
add_line(path,'Collect/1','Store/1');
end
