function R = run_sar16_matlab(P,label)
% All sample, bit, calibration and physical time steps run online in MATLAB.
if nargin<1, P=sar16_config('target'); end
if nargin<2, label='matlab_run'; end
sar16_validate(P); root=fileparts(fileparts(mfilename('fullpath')));
sar16_ensure_mex;
tic; [F,C,last]=sar16_batch_mex(P,P.N+P.warmup); elapsed=toc;
F=F(end-P.N+1:end,:);
assert(~last.cal.fail && (~P.calEnable || last.cal.done));
R.parameters=P; R.frames=F; R.calibration=C; R.last=last; R.elapsed=elapsed;
R.metrics.nominal=sar16_metrics(F(:,2),P);
R.metrics.corrected=sar16_metrics(F(:,3),P);
R.legacy_weighted_codes=max(0,min(65535,floor((F(:,28:47)*double(last.cal.W)')/65536+32768)));
R.metrics.weighted=sar16_metrics(R.legacy_weighted_codes,P);
R.metrics.interval=sar16_metrics(F(:,4),P);
R.clipped_codes=sar16_decode_monotonic(F(:,28:47),last.cal.W);
R.metrics.clipped_interval=sar16_metrics(R.clipped_codes,P);
R.metrics.invalidIntervals=sum(F(:,5)); R.metrics.trim_V=last.cal.trim;
R.metrics.metaEvents=last.metaCount; R.metrics.backend='MATLAB generated MEX, same time-step engine';
R.metrics.elapsed_s=elapsed; R.metrics.calM=P.calM;
R.metrics.algorithmVersion=2; R.metrics.maximumWeightSEM_LSB=max(last.cal.sem(1:12));
R.metrics.reconstructionRadius_LSB=.5;
R.metrics.calibrationRepeatabilityCertified=last.cal.qualityValid;
R.metrics.projectedCodes=sum(F(:,3)~=R.legacy_weighted_codes);
outputFolder=fileparts(fullfile(root,'results',[label '.mat']));
if ~isfolder(outputFolder), mkdir(outputFolder); end
save(fullfile(root,'results',[label '.mat']),'R','-v7');
fid=fopen(fullfile(root,'results',[label '.json']),'w'); fprintf(fid,'%s',jsonencode(R.metrics,'PrettyPrint',true)); fclose(fid);
fprintf('%s: %.2f s, corrected SNDR %.3f dB, SFDR %.3f dBc, weight SEM %.5f LSB\n', ...
    label,elapsed,R.metrics.corrected.SNDR_dB,R.metrics.corrected.SFDR_dBc,R.metrics.maximumWeightSEM_LSB);
end
