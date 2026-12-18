function S=static_sar16_v2(calibratedFile,oversample,backend,label,direction)
% Fresh full transient execution in either MATLAB or native Simulink.
% Both directions use the same stateless primary decoder.
if nargin<2, oversample=8; end
if nargin<3, backend='matlab'; end
if nargin<4, label=['v2/static_' backend]; end
if nargin<5, direction=1; end
root=fileparts(fileparts(mfilename('fullpath'))); A=load(calibratedFile,'R');
P=sar16_upgrade_parameters(A.R.parameters);
P.calEnable=false; P.loadCalibration=true; P.noise=false; P.source=3;
P.loadedW=int64(A.R.frames(end,48:67)); P.loadedTrim=A.R.frames(end,20);
P.warmup=16; P.rampStart=-direction*2.02;
P.rampStep=direction*P.q/oversample; P.rampOrigin=P.warmup/P.fs;
n=ceil(4.04/abs(P.rampStep))+1; n=n+mod(n,2); P.N=n; P.toneBin=1;
P.logDecimation=1000; P.logMaxPoints=1000;
tic;
if strcmp(backend,'matlab')
    sar16_ensure_mex; [F,~,last]=sar16_batch_mex(P,n+P.warmup);
    assert(~last.cal.fail);
    F=F(P.warmup+1:P.warmup+n,:);
    assert(all(F(:,18)==0)); primary=F(:,3); bits=F(:,28:47);
    packed=zeros(n,1,'uint32');
    for bit=1:20
        packed=bitor(packed,bitshift(uint32(bits(:,bit)>0),bit-1));
    end
    periodError=max(abs(diff(F(:,1))-1/P.fs));
else
    nativeContext=sar16_native_context(root); %#ok<NASGU>
    model='sar16_time_domain'; load_system(fullfile(root,'models',[model '.slx']));
    mw=get_param(model,'ModelWorkspace'); assignin(mw,'P',P);
    set_param(model,'StopTime',sprintf('%.17g',sar16_stop_time(P)));
    out=sim(model,'SimulationMode',backend); C=sar16_log_matrix(out.static_frames);
    assert(size(C,1)>=n+P.warmup,'Incomplete static conversion stream.');
    C=C(P.warmup+1:P.warmup+n,:);
    assert(all(C(:,4)==1 & C(:,5)==0));
    primary=C(:,2); packed=uint32(C(:,3)); bits=zeros(n,20);
    for bit=1:20, bits(:,bit)=2*double(bitget(packed,bit))-1; end
    periodError=max(abs(diff(C(:,1))-1/P.fs));
end
elapsed=toc; assert(periodError<1e-12);
x=P.rampStart+(0:n-1)'*P.rampStep;
weighted=max(0,min(65535,floor((bits*double(P.loadedW)')/65536+32768)));
clipped=sar16_decode_monotonic(bits,P.loadedW);
[check,projected,recovered]=sar16_decode_robust(bits,P.loadedW);
assert(isequal(primary,check),'Model output did not execute the new decoder.');
S.parameters=P; S.elapsed_s=elapsed; S.samples=n; S.backend=backend; S.direction=direction;
S.primary_codes=uint16(primary); S.packed_decisions=packed;
if direction<0
    order=n:-1:1;
else
    order=1:n;
end
S.corrected=sar16_static_transfer(primary(order),x(order),P);
S.weighted=sar16_static_transfer(weighted(order),x(order),P);
S.clipped=sar16_static_transfer(clipped(order),x(order),P);
S.summary=struct('algorithmVersion',2,'backend',backend,'samples',n,'grid_LSB',1/oversample, ...
    'direction',direction,'elapsed_s',elapsed,'period_error_s',periodError,'corrected',S.corrected.summary, ...
    'weighted',S.weighted.summary,'clipped',S.clipped.summary, ...
    'projected_words',sum(projected),'recovery_words',sum(recovered), ...
    'max_departure_from_weighted_codes',max(abs(primary-weighted)));
save(fullfile(root,'results',[label '.mat']),'S','-v7');
fid=fopen(fullfile(root,'results',[label '.json']),'w');
fprintf(fid,'%s',jsonencode(S.summary,'PrettyPrint',true)); fclose(fid);
fprintf('%s: %.2f s; corrected reverse %d, weighted reverse %d, unobserved %d, projected %d, recovered %d\n', ...
    label,elapsed,S.corrected.summary.nonmonotonic_steps,S.weighted.summary.nonmonotonic_steps, ...
    S.corrected.summary.unobserved_interior_codes_at_grid,sum(projected),sum(recovered));
end
