function stop = sar16_stop_time(P)
cal=0;
if P.calEnable
    cal=P.trimBits*P.trimN*(P.overhead+P.acquire+P.calSettle+P.calIntegrate+P.regen+P.logic);
    cal=cal+2*P.calM*sum(P.overhead+P.acquire+(20-(12:-1:1))*(P.calSettle+P.calIntegrate+P.regen+P.logic));
end
stop=cal+(P.N+P.warmup)/P.fs+P.dt;
end
