function report=verify_sar16_static_refine_v2(staticFile,label)
% Resolve fine-grid behavior near ALL coarse-grid reverse/projection/jump
% regions. Every region runs a fresh physical transient with 16 warmup cycles.
if nargin<2, label='v2/static_refinement'; end
A=load(staticFile,'S'); S=A.S; P=S.parameters; q=P.q;
n=S.samples; words=S.packed_decisions; bits=zeros(n,20);
for j=1:20, bits(:,j)=2*double(bitget(words,j))-1; end
W=P.loadedW;
weighted=max(0,min(65535,floor(bits*double(W)'/65536+32768)));
[primary,projected,recovered]=sar16_decode_robust(bits,W);
candidate=find([false; diff(weighted)<0 | diff(primary)>1 | diff(primary)<0] | projected | recovered);
centers=P.rampStart+(candidate-1)*P.rampStep;
ranges=sortrows([centers-2*q centers+2*q]); merged=zeros(0,2);
for j=1:size(ranges,1)
    if isempty(merged) || ranges(j,1)>merged(end,2)
        merged(end+1,:)=ranges(j,:); %#ok<AGROW>
    else
        merged(end,2)=max(merged(end,2),ranges(j,2));
    end
end
P.rampStep=q/64; P.warmup=16; P.rampOrigin=P.warmup/P.fs;
P.toneBin=1; P.injectBit=0; P.injectError=0; sar16_ensure_mex;
rows=zeros(size(merged,1),6); extraObserved=false(65536,1);
records=cell(size(merged,1),1); tic;
for k=1:size(merged,1)
    P.rampStart=merged(k,1); P.N=ceil(diff(merged(k,:))/P.rampStep)+1;
    P.N=P.N+mod(P.N,2);
    [F,~,~]=sar16_batch_mex(P,P.N+P.warmup); F=F(P.warmup+1:end,:);
    codes=F(:,3); extraObserved(codes+1)=true;
    rows(k,:)=[merged(k,:) P.N sum(diff(codes)<0) max(0,-min(diff(codes))) sum(diff(codes)>1)];
    records{k}=struct('start_V',P.rampStart,'step_V',P.rampStep,'codes',uint16(codes));
end
missing=find(S.corrected.counts==0)-1; missing=missing(missing>0 & missing<65535);
report=struct('grid_LSB',1/64,'regions',size(merged,1),'samples',sum(rows(:,3)), ...
    'nonmonotonic_steps',sum(rows(:,4)),'max_backward_LSB',max(rows(:,5)), ...
    'coarse_unobserved_codes',missing','codes_recovered_at_fine_grid',missing(extraObserved(missing+1))', ...
    'remaining_unobserved_codes',missing(~extraObserved(missing+1))','elapsed_s',toc);
report.rows=rows;
save(fullfile(rootFolder,'results',[label '.mat']),'report','records','-v7');
fid=fopen(fullfile(rootFolder,'results',[label '.json']),'w');
fprintf(fid,'%s',jsonencode(report,'PrettyPrint',true)); fclose(fid);
disp(rmfield(report,'rows'));
end

function root=rootFolder
root=fileparts(fileparts(mfilename('fullpath')));
end
