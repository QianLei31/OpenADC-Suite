function R = run_sar16(P,label,mode)
%RUN_SAR16 Run actual Simulink time-domain model and save only compact results.
if nargin<1, P=sar16_config('target'); end
if nargin<2, label='demo'; end
if nargin<3, mode='rapid-accelerator'; end
sar16_validate(P); root=fileparts(fileparts(mfilename('fullpath')));
assert(P.source~=3,'Use static_sar16_v2 for a ramp and its compact full-stream logger.');
nativeContext=sar16_native_context(root); %#ok<NASGU>
model='sar16_time_domain'; path=fullfile(root,'models',[model '.slx']);
if ~isfile(path), build_sar16_model; end
load_system(path); mw=get_param(model,'ModelWorkspace'); assignin(mw,'P',P);
set_param(model,'StopTime',sprintf('%.17g',sar16_stop_time(P)));
tic; out=sim(model,'SimulationMode',mode); elapsed=toc;
F=sar16_log_matrix(out.frames);
if size(F,1)<P.N+P.warmup, error('Incomplete conversion stream: %d',size(F,1)); end
F=F(end-P.N+1:end,:); T=out.trace;
T.signals.values=sar16_log_matrix(T);
R.parameters=P; R.frames=F; R.trace=T; R.elapsed=elapsed;
R.calibration=out.calibration;
R.calibration.signals.values=sar16_log_matrix(R.calibration);
R.columns={'time','nominal_code','corrected_code','interval_code','interval_invalid', ...
    'vin','held','residue','dac','vref','preamp','latch','phase','bit','mode','valid','cal_done','cal_fail','frame','trim','target','sign','ref_drop','cal_update','bit_event','sample_time','meta_count', ...
    'word_1_to_20','weight_1_to_20'};
R.periodError=max(abs(diff(F(:,1))-1/P.fs));
assert(R.periodError<1e-12,'Conversion spacing is not 500 ns.');
assert(all(F(:,18)==0),'Calibration sign/range/overflow failure.');
if P.calEnable, assert(all(F(:,17)==1),'Calibration did not complete.'); end
R.metrics.nominal=sar16_metrics(F(:,2),P);
R.metrics.corrected=sar16_metrics(F(:,3),P);
R.metrics.interval=sar16_metrics(F(:,4),P);
clipped=sar16_log_matrix(out.clipped_codes); R.clipped_codes=clipped(end-P.N+1:end,1);
R.legacy_weighted_codes=clipped(end-P.N+1:end,2);
R.metrics.weighted=sar16_metrics(R.legacy_weighted_codes,P);
R.metrics.clipped_interval=sar16_metrics(R.clipped_codes,P);
R.metrics.backend=['Simulink ' mode]; R.metrics.algorithmVersion=2;
R.metrics.reconstructionRadius_LSB=.5;
R.metrics.projectedCodes=sum(R.frames(:,3)~=R.legacy_weighted_codes);
if ~isempty(R.calibration.time)
    R.metrics.maximumWeightSEM_LSB=max(R.calibration.signals.values(end,43:54));
    R.metrics.calibrationRepeatabilityCertified=R.calibration.signals.values(end,55)==1;
end
R.metrics.invalidIntervals=sum(F(:,5)); R.metrics.periodError=R.periodError;
R.metrics.trim_V=F(end,20); R.metrics.metaEvents=F(end,27);
if ~isfolder(fullfile(root,'results')), mkdir(fullfile(root,'results')); end
outputFolder=fileparts(fullfile(root,'results',[label '.mat']));
if ~isfolder(outputFolder), mkdir(outputFolder); end
save(fullfile(root,'results',[label '.mat']),'R','-v7');
fid=fopen(fullfile(root,'results',[label '.json']),'w');
fprintf(fid,'%s',jsonencode(R.metrics,'PrettyPrint',true)); fclose(fid);
fprintf('%s: %d codes, %.2f s runtime; corrected SNDR %.3f dB, SFDR %.3f dBc\n', ...
    label,size(F,1),elapsed,R.metrics.corrected.SNDR_dB,R.metrics.corrected.SFDR_dBc);
end
