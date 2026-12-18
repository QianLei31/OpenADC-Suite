function [frames,calibration,last] = sar16_batch(P,nFrames)
%#codegen
% Standalone MATLAB version of the SAME 1 ns transient state machine.
% The generated MEX only removes Simulink scheduler/logging overhead.
frames=zeros(nFrames,67); calibration=zeros(12,55);
s=sar16_initial(P); count=0; calCount=0;
stop=0;
if P.calEnable
    stop=P.trimBits*P.trimN*(P.overhead+P.acquire+P.calSettle+P.calIntegrate+P.regen+P.logic);
    stop=stop+2*P.calM*sum(P.overhead+P.acquire+(20-(12:-1:1))*(P.calSettle+P.calIntegrate+P.regen+P.logic));
end
maxTicks=ceil((stop+(nFrames+2)/P.fs)/P.dt);
for k=0:maxTicks
    t=k*P.dt; [s,y,b,w]=sar16_step(s,sar16_source(t,P),t,P);
    if y(19)>0
        calCount=calCount+1;
        if calCount<=12, calibration(calCount,:)=[y double(w) s.cal.sem(1:12) double(s.cal.qualityValid)]; end
    end
    if y(11)>0
        [raw,~,~]=sar16_decode(b,P.nominalW);
        [~,interval,bad]=sar16_decode(b,w);
        primary=sar16_decode_robust(b,w);
        count=count+1;
        frames(count,:)=[t raw primary interval double(bad) y b double(w)];
        if count>=nFrames, break; end
    end
end
assert(count==nFrames);
last=s;
end
