function s = sar16_refresh(s,P)
%#codegen
if P.noise
    [s.seed,z]=sar16_random(s.seed); s.refBit=z*P.refBitPPM*1e-6;
else
    s.refBit=0;
end
ref=P.vref*(1+s.refCommon+s.refBit);
[eq,s.cm]=sar16_charge(s.qm,s.active,s.tally,ref,P);
[pert,~]=sar16_charge(s.qm,s.active,s.tally,ref+1e-5,P);
s.base=s.held-eq; s.sensitivity=-(pert-eq)/1e-5;
s.tau=P.dacTau*(1+P.dacTauQuad*(s.base/P.vref)^2);
end
