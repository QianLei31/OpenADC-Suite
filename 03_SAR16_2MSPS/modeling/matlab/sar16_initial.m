function s = sar16_initial(P)
%#codegen
s.sh=zeros(2,1); s.qm=zeros(2,1); s.active=zeros(2,2); s.tally=zeros(2,2);
s.bits=zeros(1,20); s.finishedBits=zeros(1,20);
s.phase=0; s.ticks=0; s.duration=round(P.overhead/P.dt); s.bit=1;
s.cal=sar16_cal_init(P.nominalW,P.calEnable,P.trimRange);
if P.loadCalibration
    s.cal.W=P.loadedW; s.cal.trim=P.loadedTrim; s.cal.done=true;
end
s.seed=P.seed; s.dac=0; s.base=0; s.sensitivity=0; s.cm=0; s.tau=P.dacTau;
s.refDrop=0; s.refCommon=0; s.refBit=0;
s.preamp=0; s.latch=0; s.lastBit=0; s.cmpBit=1; s.cmpCommon=0;
s.holdTime=0; s.bitAge=0; s.held=0; s.da=0; s.frame=0; s.metaCount=0;
s.valid=false; s.bitEvent=false; s.started=false; s.sampleTime=0;
end
