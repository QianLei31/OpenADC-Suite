function u = sar16_source(t,P)
%#codegen
% Values at the START, MIDPOINT, END of the elapsed integration interval.
tt=t+[-1 -.5 0]*P.dt;
if P.source==0
    u=P.amplitude*sin(2*pi*(P.toneBin*P.fs/P.N)*tt);
elseif P.source==1
    u=ones(1,3)*P.dc;
elseif P.source==3
    sample=max(0,floor((tt-P.rampOrigin)*P.fs+1e-8));
    u=P.rampStart+P.rampStep*sample;
else
    u=P.stepLow+(P.stepHigh-P.stepLow)*double(tt>=P.stepTime);
end
end
