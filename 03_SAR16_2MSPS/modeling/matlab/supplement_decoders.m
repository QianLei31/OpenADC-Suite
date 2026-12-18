function supplement_decoders
% Apply the documented alternative decoder to SAVED comparator words.
% No new analog data, calibration, ideal input fitting or hidden gain scaling.
root=fileparts(fileparts(mfilename('fullpath')));
names={'target_M4096_900k_8192','target_M4096_100k_8192','original_M256_900k_8192'};
for k=1:numel(names)
    path=fullfile(root,'results',[names{k} '.mat']); A=load(path,'R'); R=A.R;
    R.clipped_codes=sar16_decode_monotonic(R.frames(:,28:47),R.last.cal.W);
    R.metrics.clipped_interval=sar16_metrics(R.clipped_codes,R.parameters);
    R.metrics.clipped_interval.observation_source='Postprocessing the saved physical comparator words; same decoder also exists inside Simulink.';
    save(path,'R','-v7');
    fid=fopen(fullfile(root,'results',[names{k} '.json']),'w');
    fprintf(fid,'%s',jsonencode(R.metrics,'PrettyPrint',true)); fclose(fid);
end
end
