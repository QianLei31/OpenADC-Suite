function d = sar16_cal_init(nominalW,enable,trimRange)
%#codegen
% Digital state contains nominal anchors and observations, never plant truth.
d.W=nominalW; d.mode=0; d.target=12; d.polarity=1;
d.pair=0; d.acc=int64(0); d.rail=0; d.frameCount=0;
d.blockAcc=int64(0); d.blocks=0; d.blockMean=0; d.blockM2=0;
d.sem=nan(1,20); d.common=nan(1,20); d.commonAcc=int64(0);
d.qualityValid=false; d.failureReason=0;
d.trimLo=-trimRange; d.trimHi=trimRange; d.trim=0;
d.trimStage=0; d.trimCount=0; d.trimPositive=0;
d.done=false; d.fail=false; d.update=false; d.lastAcc=int64(0);
if ~enable, d.mode=2; d.done=false; end
end
