function sar16_validate(P)
% Reject inconsistent clocks and unrepresentable fixed-point protocols.
dur=[P.overhead P.acquire P.settle P.integrate P.regen P.logic P.calSettle P.calIntegrate];
assert(all(abs(dur/P.dt-round(dur/P.dt))<1e-7),'All phase lengths must be integral time steps.');
assert(P.calM>=1 && 2^round(log2(P.calM))==P.calM,'calM must be a power of two.');
assert(~P.calEnable || P.calM>=8,'ABBA repeatability certification requires at least 8 pairs.');
assert(P.trimN>=1 && P.N>=16 && mod(P.N,2)==0);
assert(P.bits==16 && P.frac==16,'This implementation fixes the output and coefficient fractional widths at 16 bits.');
assert(P.toneBin>0 && P.toneBin<P.N/2 && gcd(P.toneBin,P.N)==1);
assert(P.dt<=1e-9 && all(P.ceff>0),'Use dt <= 1 ns; validate any further reduction.');
assert(all(P.nominalW>0) && all(P.nominalW<intmax('int32')));
assert(all(P.caps(:)>0) && all(P.cb>0));
assert(~(P.calEnable && P.loadCalibration),'Choose either foreground calibration or loading measured coefficients.');
end
