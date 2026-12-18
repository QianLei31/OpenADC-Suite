function m = sar16_metrics(codes,P)
% Full first-Nyquist-band rectangular FFT of the final 16-bit integer words.
codes=double(codes(:)); n=numel(codes);
assert(all(codes>=0 & codes<=65535 & codes==floor(codes)));
y=(codes+.5)*P.q-P.peak; y=y-mean(y);
f=fft(y); power=abs(f(1:n/2+1)).^2/n^2; power(2:end-1)=2*power(2:end-1); power(1)=0;
k=P.toneBin+1; mask=true(size(power)); mask([1 k])=false;
signal=power(k); nd=sum(power(mask));
m.SNDR_dB=10*log10(signal/max(realmin,nd)); m.ENOB=(m.SNDR_dB-1.76)/6.02;
m.SFDR_dBc=10*log10(signal/max(realmin,max(power(mask))));
m.ND_rms_V=sqrt(nd); m.signal_rms_V=sqrt(signal);
m.N=n; m.frequency_Hz=P.toneBin*P.fs/P.N; m.bandwidth_Hz=P.fs/2;
m.harmonics_dBc=zeros(1,8);
for h=2:9
    b=mod(h*P.toneBin,n); if b>n/2, b=n-b; end
    m.harmonics_dBc(h-1)=10*log10(max(realmin,power(b+1))/max(realmin,signal));
end
end
