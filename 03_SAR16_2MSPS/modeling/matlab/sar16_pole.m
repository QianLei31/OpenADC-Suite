function [last,avg] = sar16_pole(first,base,amp,tau,tr,h)
%#codegen
% Exact time-domain integral of tau*dD/dt+D=base+amp*exp(-t/tr).
er=exp(-h/tr); fr=-tr/h*expm1(-h/tr);
if tau<=0
    last=base+amp*er; avg=base+amp*fr; return
end
ed=exp(-h/tau); fd=-tau/h*expm1(-h/tau);
if abs(tau-tr)<1e-7*tr
    b=h/tr; drive=amp*b*er; meanDrive=amp*(tr/h)*(1-(1+b)*er);
else
    factor=tr/(tr-tau); drive=amp*factor*(er-ed); meanDrive=amp*factor*(fr-fd);
end
last=base+(first-base)*ed+drive;
avg=base+(first-base)*fd+meanDrive;
end
