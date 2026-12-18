function report=verify_sar16_faults_v2(calibratedFile)
% Compare injected and fault-free conversions at identical physical inputs.
% Stochastic noise is disabled to isolate recovery, not to report SNDR.
root=fileparts(fileparts(mfilename('fullpath'))); A=load(calibratedFile,'R');
P=sar16_upgrade_parameters(A.R.parameters);
P.calEnable=false; P.loadCalibration=true; P.noise=false;
P.loadedW=int64(A.R.frames(end,48:67)); P.loadedTrim=A.R.frames(end,20);
P.N=4096; P.warmup=32; P.toneBin=1843; P.injectBit=0; P.injectError=0;
sar16_ensure_mex; [base,~,~]=sar16_batch_mex(P,P.N+P.warmup); base=base(P.warmup+1:end,:);
rows=repmat(struct('bit',0,'error_V',0,'changed_comparison_words',0, ...
    'corrected_max_delta_code',0,'corrected_rms_delta_code',0,'weighted_max_delta_code',0, ...
    'clipped_max_delta_code',0,'projection_count',0,'recovery_count',0),48,1);
baseWeighted=max(0,min(65535,floor((base(:,28:47)*double(P.loadedW)')/65536+32768)));
baseClipped=sar16_decode_monotonic(base(:,28:47),P.loadedW);
row=0;
for bit=1:12
    margin=double(sum(P.loadedW(bit+1:end))-P.loadedW(bit))*P.q/65536;
    assert(margin>0);
    for fraction=[-.8 -.2 .2 .8]
        P.injectBit=bit; P.injectError=fraction*margin;
        [F,~,~]=sar16_batch_mex(P,P.N+P.warmup); F=F(P.warmup+1:end,:);
        weighted=max(0,min(65535,floor((F(:,28:47)*double(P.loadedW)')/65536+32768)));
        clipped=sar16_decode_monotonic(F(:,28:47),P.loadedW);
        [check,projected,recovered]=sar16_decode_robust(F(:,28:47),P.loadedW);
        assert(isequal(check,F(:,3)));
        row=row+1; rows(row).bit=bit; rows(row).error_V=P.injectError;
        rows(row).changed_comparison_words=sum(any(F(:,28:47)~=base(:,28:47),2));
        delta=F(:,3)-base(:,3);
        rows(row).corrected_max_delta_code=max(abs(delta));
        rows(row).corrected_rms_delta_code=sqrt(mean(delta.^2));
        rows(row).weighted_max_delta_code=max(abs(weighted-baseWeighted));
        rows(row).clipped_max_delta_code=max(abs(clipped-baseClipped));
        rows(row).projection_count=sum(projected); rows(row).recovery_count=sum(recovered);
    end
end
report.condition='Full nonideal transient plant with stochastic noise disabled, identical inputs and loaded observed calibration; errors injected at preamp output as input-referred offsets.';
report.rows=rows;
report.corrected_worst_delta_code=max([rows.corrected_max_delta_code]);
report.weighted_worst_delta_code=max([rows.weighted_max_delta_code]);
report.clipped_worst_delta_code=max([rows.clipped_max_delta_code]);
report.total_changed_words=sum([rows.changed_comparison_words]);
save(fullfile(root,'results','v2','faults_nonideal.mat'),'report','P','base','-v7');
fid=fopen(fullfile(root,'results','v2','faults_nonideal.json'),'w');
fprintf(fid,'%s',jsonencode(report,'PrettyPrint',true)); fclose(fid);
fprintf('Fault cases %d: corrected max %.0f codes, weighted %.0f, clipped %.0f; changed words %d\n', ...
    numel(rows),report.corrected_worst_delta_code,report.weighted_worst_delta_code,report.clipped_worst_delta_code,report.total_changed_words);
end
