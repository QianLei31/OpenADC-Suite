function tests=test_sar16_v2
tests=functiontests(localfunctions);
end
function setupOnce(~)
addpath(fullfile(fileparts(fileparts(mfilename('fullpath'))),'matlab'));
end
function testExhaustiveDigitalSafety(testCase)
P=sar16_config('ideal'); n=2^20; packed=uint32((0:n-1)'); B=zeros(n,20,'int8');
for j=1:20, B(:,j)=int8(2*double(bitget(packed,j))-1); end
total=double(B)*double(P.nominalW)'/65536;
weighted=max(0,min(65535,floor(total+32768)));
output=sar16_decode_robust(B,P.nominalW);
verifyLessThanOrEqual(testCase,max(abs(output-weighted)),1);
lo=max(0,min(65535,floor(total+32768-.5)));
hi=max(0,min(65535,floor(total+32768+.5)));
verifyLessThanOrEqual(testCase,max(abs(output-lo)),1);
verifyLessThanOrEqual(testCase,max(abs(output-hi)),1);
end
function testBothPolaritiesAllRedundantStages(testCase)
P=sar16_config('ideal'); w=double(P.nominalW)/65536;
x=linspace(-32760,32760,20003)'; ideal=floor(x+32768);
for target=1:12
    margin=sum(w(target+1:end))-w(target);
    for fraction=[-.8 -.2 .2 .8]
        prefix=zeros(size(x)); B=zeros(numel(x),20);
        for j=1:20
            error=0; if j==target, error=fraction*margin; end
            B(:,j)=2*double(x-prefix+error>=0)-1;
            prefix=prefix+B(:,j)*w(j);
        end
        output=sar16_decode_robust(B,P.nominalW);
        verifyLessThanOrEqual(testCase,max(abs(output-ideal)),1);
    end
end
end
function testNoWaveformHistory(testCase)
P=sar16_config('ideal'); rngState=rng; clean=onCleanup(@()rng(rngState));
rng(8192); B=2*double(rand(1000,20)>.5)-1; order=randperm(1000);
expected=sar16_decode_robust(B,P.nominalW);
actual=sar16_decode_robust(B(order,:),P.nominalW);
verifyEqual(testCase,actual,expected(order));
end
function testABBAPolarityAndDriftCancellation(testCase)
P=sar16_config('ideal'); d=sar16_cal_init(P.nominalW,true,P.trimRange); d.mode=1;
polarity=zeros(1,16);
for k=1:16
    polarity(k)=d.polarity;
    residual=-d.polarity*double(P.nominalW(12)); B=zeros(1,20);
    for j=13:20
        B(j)=2*double(residual>=0)-1; residual=residual-B(j)*double(P.nominalW(j));
    end
    d=sar16_cal_accept(d,B,8,8,12,P.trimLSB,.04);
end
verifyEqual(testCase,polarity,repmat([1 -1 -1 1],1,4));
verifyEqual(testCase,sum(polarity.*(1:16)),0);
verifyFalse(testCase,d.fail); verifyTrue(testCase,isfinite(d.sem(12)));
end
function testUncertainCalibrationRejected(testCase)
P=sar16_config('ideal'); d=sar16_cal_init(P.nominalW,true,P.trimRange); d.mode=1;
for k=1:32
    residual=-d.polarity*double(P.nominalW(12))*(1+.002*mod(floor((k-1)/8),2));
    B=zeros(1,20);
    for j=13:20
        B(j)=2*double(residual>=0)-1; residual=residual-B(j)*double(P.nominalW(j));
    end
    d=sar16_cal_accept(d,B,16,8,12,P.trimLSB,1e-5);
end
verifyTrue(testCase,d.fail); verifyFalse(testCase,d.done);
verifyEqual(testCase,d.failureReason,3);
end
