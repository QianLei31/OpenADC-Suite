function checks=verify_sar16_dynamic_v2(mode,resume)
% Full foreground calibration, noise-on FFT and backend parity for v2.
if nargin<1, mode='rapid-accelerator'; end
if nargin<2, resume=false; end
root=fileparts(fileparts(mfilename('fullpath')));
A=load(fullfile(root,'results','v2','target_900k_final.mat'),'R');
M900=A.R; P=M900.parameters;
S900=nativeRun(P,'v2/simulink_900k_final',mode,resume);
q900=checkRecords(M900.frames,S900.frames);
assert(isequal(M900.legacy_weighted_codes,S900.legacy_weighted_codes));
assert(isequal(M900.clipped_codes,S900.clipped_codes));
P.toneBin=409;
M100=matlabRun(P,'v2/target_100k_final',resume);
S100=nativeRun(P,'v2/simulink_100k_final',mode,resume);
q100=checkRecords(M100.frames,S100.frames);
P=sar16_config('original'); P.N=8192; P.toneBin=3687;
O=matlabRun(P,'v2/original_900k_final',resume);
P=sar16_config('ideal'); P.N=1024; P.toneBin=461;
MI=matlabRun(P,'v2/ideal_matlab',resume);
SI=nativeRun(P,'v2/ideal_simulink',mode,resume);
qi=checkRecords(MI.frames,SI.frames);
P=M900.parameters; P.calEnable=false; P.loadCalibration=true;
P.loadedW=int64(M900.frames(end,48:67)); P.loadedTrim=M900.frames(end,20);
P.noise=false; P.N=4096; P.toneBin=1843;
P.dt=1e-9; D1=run_sar16_matlab(P,'v2/dt_1ns');
P.dt=.5e-9; D2=run_sar16_matlab(P,'v2/dt_half');
P.dt=.25e-9; D4=run_sar16_matlab(P,'v2/dt_quarter');
checks.algorithmVersion=2;
checks.parity900=q900; checks.parity100=q100; checks.parityIdeal=qi;
checks.MATLAB_Simulink_900k_max_record_difference=max(abs(M900.frames(:)-S900.frames(:)));
checks.MATLAB_Simulink_100k_max_record_difference=max(abs(M100.frames(:)-S100.frames(:)));
checks.MATLAB_Simulink_ideal_max_record_difference=max(abs(MI.frames(:)-SI.frames(:)));
checks.period_error_s=max(S100.periodError,S900.periodError);
checks.calibration_repeatability_certified=S900.metrics.calibrationRepeatabilityCertified;
checks.maximum_weight_SEM_LSB=S900.metrics.maximumWeightSEM_LSB;
checks.target_900k_SNDR_dB=S900.metrics.corrected.SNDR_dB;
checks.target_100k_SNDR_dB=S100.metrics.corrected.SNDR_dB;
checks.original_900k_SNDR_dB=O.metrics.corrected.SNDR_dB;
checks.dt_1_to_half_held_difference_V=max(abs(D1.frames(:,7)-D2.frames(:,7)));
checks.dt_half_to_quarter_held_difference_V=max(abs(D2.frames(:,7)-D4.frames(:,7)));
checks.dt_1_to_half_code_differences=sum(D1.frames(:,3)~=D2.frames(:,3));
checks.dt_half_to_quarter_code_differences=sum(D2.frames(:,3)~=D4.frames(:,3));
checks.dt_half_to_quarter_SNDR_difference_dB=abs(D2.metrics.corrected.SNDR_dB-D4.metrics.corrected.SNDR_dB);
assert(checks.dt_half_to_quarter_held_difference_V<2e-8);
assert(checks.dt_half_to_quarter_SNDR_difference_dB<.1);
% Native Simulink fault checks include the early-bit large-correction case
% and the bit-10 boundary that exposed the rejected prototype's 2-code error.
P.dt=1e-9; selected=[1 6 10]; faultParity=zeros(1,numel(selected));
for k=1:numel(selected)
    bit=selected(k); P.injectBit=bit;
    margin=double(sum(P.loadedW(bit+1:end))-P.loadedW(bit))*P.q/65536;
    P.injectError=.8*margin;
    MF=matlabRun(P,sprintf('v2/fault_matlab_bit%d',bit),resume);
    SF=nativeRun(P,sprintf('v2/fault_simulink_bit%d',bit),mode,resume);
    checkRecords(MF.frames,SF.frames);
    faultParity(k)=max(abs(MF.frames(:)-SF.frames(:)));
end
checks.native_fault_bits=selected;
checks.native_fault_max_record_differences=faultParity;
save(fullfile(root,'results','v2','dynamic_verification.mat'),'checks');
fid=fopen(fullfile(root,'results','v2','dynamic_verification.json'),'w');
fprintf(fid,'%s',jsonencode(checks,'PrettyPrint',true)); fclose(fid);
disp(checks);
end

function q=checkRecords(A,B)
q=sar16_record_difference(A,B);
q.time_tolerance_s=1e-15; q.analog_tolerance_V=1e-15;
assert(q.digital_column_differences==0,'Digital columns differ.');
assert(q.time_difference_s<=q.time_tolerance_s,'Time records differ.');
assert(q.analog_voltage_difference_V<=q.analog_tolerance_V,'Analog records exceed roundoff tolerance.');
end

function R=nativeRun(P,label,mode,resume)
[R,found]=cached(P,label,resume);
if ~found, R=run_sar16(P,label,mode); end
end

function R=matlabRun(P,label,resume)
[R,found]=cached(P,label,resume);
if ~found, R=run_sar16_matlab(P,label); end
end

function [R,found]=cached(P,label,resume)
root=fileparts(fileparts(mfilename('fullpath'))); file=fullfile(root,'results',[label '.mat']);
R=struct; found=resume && isfile(file);
if found
    A=load(file,'R'); R=A.R;
    assert(isequal(R.parameters,P),'Saved run parameters do not match the requested validation.');
end
end
