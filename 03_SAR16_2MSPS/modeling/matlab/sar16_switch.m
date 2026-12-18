function s = sar16_switch(s,j,b,P)
%#codegen
bank=P.bank(j);
s.bitAge=0;
for side=1:2
    s.active(side,bank)=s.active(side,bank)+P.caps(side,j);
    s.tally(side,bank)=s.tally(side,bank)+(2*side-3)*b*P.caps(side,j);
end
charge=P.vref/2*mean(P.caps(:,j))*P.Cu*(1+P.refLoadQuad*(s.held/P.peak)^2);
s.refDrop=s.refDrop+charge/P.refC;
end
