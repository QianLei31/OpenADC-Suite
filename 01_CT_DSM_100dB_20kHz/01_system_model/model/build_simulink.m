function model = build_simulink(p,replay)
% 普通 Simulink 模块：连续积分器 + 采样量化 + NRZ 延迟 + ELD 支路。
if nargin==0,p=ct_params();end
if nargin<2,replay=false;end
model='ct_dsm3';folder=fileparts(mfilename('fullpath'));
if bdIsLoaded(model),close_system(model,0);end
if exist(fullfile(folder,[model '.slx']),'file'),load_system(fullfile(folder,[model '.slx']));Simulink.BlockDiagram.deleteContents(model);else,new_system(model);end
load_system('simulink');
set_param(model,'Solver','ode45','RelTol','1e-9','AbsTol','1e-12',...
 'MaxStep',num2str(p.Ts/16,17),'StopTime',num2str((p.N+p.warmup-1)*p.Ts,17),...
 'ReturnWorkspaceOutputs','on','SaveOutput','off','SaveTime','off');
add_block('simulink/Sources/Sine Wave',[model '/Input'],'Amplitude',num2str(p.amp,17),...
 'Frequency',num2str(2*pi*p.fin,17),'Phase',num2str(p.phase,17),'Position',[30 95 80 125]);
add_block('simulink/Math Operations/Sum',[model '/Input minus DAC'],'Inputs','+-','Position',[120 90 145 130]);
for j=1:3
 x=180+(j-1)*170;
 add_block('simulink/Math Operations/Gain',[model sprintf('/k%d fs',j)],'Gain',num2str(p.k(j)*p.fs/p.RCscale,17),'Position',[x 95 x+55 125]);
 add_block('simulink/Continuous/Integrator',[model sprintf('/Integrator%d',j)],'InitialCondition','0','Position',[x+85 95 x+120 125]);
 add_line(model,sprintf('k%d fs/1',j),sprintf('Integrator%d/1',j),'autorouting','on');
 if j>1,add_line(model,sprintf('Integrator%d/1',j-1),sprintf('k%d fs/1',j),'autorouting','on');end
 add_block('simulink/Math Operations/Gain',[model sprintf('/c%d',j)],'Gain',num2str(p.c(j),17),'Position',[x+80 190 x+130 220]);
 add_line(model,sprintf('Integrator%d/1',j),sprintf('c%d/1',j),'autorouting','on');
end
add_block('simulink/Math Operations/Sum',[model '/Feedforward plus ELD'],'Inputs','+++-','Position',[720 155 745 255]);
for j=1:3,add_line(model,sprintf('c%d/1',j),sprintf('Feedforward plus ELD/%d',j),'autorouting','on');end
add_block('simulink/Discrete/Zero-Order Hold',[model '/Sample'],'SampleTime',num2str(p.Ts,17),'Position',[790 180 835 215]);
q=[model '/Quantizer 3bit'];add_block('simulink/Ports & Subsystems/Subsystem',q,'Position',[875 180 990 215]);
delete_line(q,'In1/1','Out1/1');
add_block('simulink/Math Operations/Gain',[q '/Normalize'],'Gain',num2str(1/(2*p.unit),17),'Position',[90 40 145 70]);
add_block('simulink/Math Operations/Rounding Function',[q '/Floor'],'Operator','floor','Position',[180 40 225 70]);
add_block('simulink/Math Operations/Gain',[q '/Times2'],'Gain','2','Position',[260 40 300 70]);
add_block('simulink/Math Operations/Bias',[q '/Plus1'],'Bias','1','Position',[335 40 380 70]);
add_block('simulink/Discontinuities/Saturation',[q '/Limit'],'UpperLimit','7','LowerLimit','-7','Position',[415 40 460 70]);
add_block('simulink/Math Operations/Gain',[q '/Volts'],'Gain',num2str(p.unit,17),'Position',[495 40 550 70]);
set_param([q '/In1'],'Position',[25 47 55 63]);set_param([q '/Out1'],'Position',[590 47 620 63]);
chain={'In1','Normalize','Floor','Times2','Plus1','Limit','Volts','Out1'};
for j=1:numel(chain)-1,add_line(q,[chain{j} '/1'],[chain{j+1} '/1']);end
add_block('simulink/Discrete/Unit Delay',[model '/Previous code'],'SampleTime',num2str(p.Ts,17),'InitialCondition',num2str(p.dacInitial,17),'Orientation','left','Position',[970 315 1015 350]);
add_block('simulink/Math Operations/Gain',[model '/ELD coefficient'],'Gain',num2str(p.eld,17),'Orientation','left','Position',[785 320 845 350]);
% Offset ZOH updates exactly at n*Ts+ELD; avoids Transport Delay interpolation.
add_block('simulink/Discrete/Zero-Order Hold',[model '/NRZ DAC delay'],'SampleTime',mat2str([p.Ts p.delay*p.Ts],17),'Orientation','left','Position',[495 410 590 445]);
add_block('simulink/Sinks/To Workspace',[model '/Save code'],'VariableName','code_log','SaveFormat','Timeseries','SampleTime',num2str(p.Ts,17),'Position',[1040 180 1125 215]);
add_block('simulink/Signal Routing/Mux',[model '/States'],'Inputs','3','Position',[680 510 695 580]);
add_block('simulink/Sinks/To Workspace',[model '/Save states'],'VariableName','state_log','SaveFormat','Timeseries','SampleTime',num2str(p.Ts,17),'Position',[745 525 835 560]);
for j=1:3,add_line(model,sprintf('Integrator%d/1',j),sprintf('States/%d',j),'autorouting','on');end
add_line(model,'States/1','Save states/1');
add_line(model,'Input/1','Input minus DAC/1','autorouting','on');add_line(model,'Input minus DAC/1','k1 fs/1','autorouting','on');
add_line(model,'Feedforward plus ELD/1','Sample/1','autorouting','on');add_line(model,'Sample/1','Quantizer 3bit/1','autorouting','on');
add_line(model,'Quantizer 3bit/1','Previous code/1','autorouting','on');add_line(model,'Previous code/1','ELD coefficient/1','autorouting','on');
add_line(model,'ELD coefficient/1','Feedforward plus ELD/4','autorouting','on');add_line(model,'Quantizer 3bit/1','NRZ DAC delay/1','autorouting','on');
add_line(model,'NRZ DAC delay/1','Input minus DAC/2','autorouting','on');add_line(model,'Quantizer 3bit/1','Save code/1','autorouting','on');
annotation=Simulink.Annotation(model,sprintf('3rd-order CT CIFF | fs=5.12 MHz | OSR=128 | 3-bit NRZ | Hinf=1.5\nContinuous RC-equivalent integrators; DAC delay=0.1 Ts. No noise/chopping.'));
annotation.Position=[35 15 790 55];
if replay
 delete_line(model,'Quantizer 3bit/1','Previous code/1');delete_line(model,'Quantizer 3bit/1','NRZ DAC delay/1');delete_line(model,'Quantizer 3bit/1','Save code/1');
 add_block('simulink/Sources/From Workspace',[model '/Replay code'],'VariableName','replayCode','SampleTime',num2str(p.Ts,17),'Interpolate','off','OutputAfterFinalValue','Holding final value','Position',[880 260 980 295]);
 add_line(model,'Replay code/1','Previous code/1','autorouting','on');add_line(model,'Replay code/1','NRZ DAC delay/1','autorouting','on');add_line(model,'Replay code/1','Save code/1','autorouting','on');
else,save_system(model,fullfile(folder,[model '.slx']));end
end
