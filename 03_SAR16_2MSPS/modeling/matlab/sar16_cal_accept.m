function d = sar16_cal_accept(d,bits,M,trimN,trimBits,trimLSB,maxSEM)
%#codegen
% Observable-only digital estimator. No voltage, capacitance, residue, or
% true coefficient is an argument. Q16 LSB weights, signed 48-bit accumulator.
d.update=false;
if nargin<7, maxSEM=.01; end
if d.mode==0
    d.trimPositive=d.trimPositive+double(bits(20)>0); d.trimCount=d.trimCount+1;
    if d.trimCount>=trimN
        if d.trimPositive*2>=trimN, d.trimLo=d.trim; else, d.trimHi=d.trim; end
        d.trim=round((d.trimLo+d.trimHi)/2/trimLSB)*trimLSB;
        d.trimStage=d.trimStage+1; d.trimCount=0; d.trimPositive=0;
        if d.trimStage>=trimBits, d.mode=1; end
    end
elseif d.mode==1
    z=int64(0); npos=0; nneg=0;
    for k=1:20
        if k>d.target
            z=z+int64(bits(k))*d.W(k);
            npos=npos+double(bits(k)>0); nneg=nneg+double(bits(k)<0);
        end
    end
    if npos==20-d.target || nneg==20-d.target, d.rail=d.rail+1; end
    contribution=-int64(d.polarity)*z;
    d.acc=d.acc+contribution; d.blockAcc=d.blockAcc+contribution;
    d.commonAcc=d.commonAcc+z; d.frameCount=d.frameCount+1;
    % +,-,-,+ cancels a linear common offset drift over each four-frame
    % observation. The mean still uses exactly M observations per polarity.
    phase=mod(d.frameCount,4);
    if phase==0 || phase==3, d.polarity=1; else, d.polarity=-1; end
    if mod(d.frameCount,2)==0
        d.pair=d.pair+1;
        if abs(double(d.acc))>=2^47, d.fail=true; d.failureReason=1; end
        % Non-overlapping blocks of four pairs include the reference/noise
        % correlation within a block. Statistics are diagnostic; the weight
        % datapath remains the checked integer accumulator and signed shift.
        if mod(d.pair,4)==0
            value=(double(d.blockAcc)/8-double(d.W(d.target)))/65536;
            d.blocks=d.blocks+1; delta=value-d.blockMean;
            d.blockMean=d.blockMean+delta/d.blocks;
            d.blockM2=d.blockM2+delta*(value-d.blockMean); d.blockAcc=int64(0);
        end
        if d.pair>=M
            % Integer round-to-nearest, ties away from zero, divide by 2*M.
            shift=round(log2(M))+1; half=bitshift(int64(1),shift-1);
            if d.acc>=0, value=bitshift(d.acc+half,-shift);
            else, value=-bitshift(-d.acc+half,-shift); end
            if value<=0 || value>int64(2147483647) || d.rail>0
                d.fail=true; d.failureReason=2;
            end
            if d.blocks>=2
                d.sem(d.target)=sqrt(max(0,d.blockM2)/(d.blocks*(d.blocks-1)));
            else
                d.sem(d.target)=Inf;
            end
            d.common(d.target)=double(d.commonAcc)/(2*M*65536);
            if d.sem(d.target)>maxSEM
                d.fail=true; d.failureReason=3;
            end
            if ~d.fail, d.W(d.target)=value; end
            d.lastAcc=d.acc; d.update=true; d.target=d.target-1;
            d.pair=0; d.acc=int64(0); d.rail=0;
            d.frameCount=0; d.polarity=1; d.commonAcc=int64(0);
            d.blockAcc=int64(0); d.blocks=0; d.blockMean=0; d.blockM2=0;
            if d.target<1 || d.fail
                d.mode=2; d.done=~d.fail; d.qualityValid=~d.fail;
            end
        end
    end
end
end
