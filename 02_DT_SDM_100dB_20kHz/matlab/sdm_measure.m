function m = sdm_measure(outputV,cfg,toneBin)
% Coherent periodic-Hann FFT. Only DC and the exact three-bin fundamental
% main lobe are excluded from in-band noise+distortion. No harmonic removal.
x = outputV(end-cfg.N+1:end);
N=cfg.N; fs=cfg.fs;
assert(numel(x)==N && toneBin>=3 && toneBin+1<floor(N/(2*cfg.OSR)));
m.sndrDB=-Inf; m.signalRmsV=NaN; m.noiseDistortionRmsV=Inf;
m.frequencyHz=(0:N/2)*fs/N;
m.binPowerV2=nan(1,N/2+1);
m.window='periodic Hann'; m.signalBins=toneBin+(-1:1);
m.bandBins=1:floor(cfg.BW*N/fs);
m.resolutionHz=fs/N;
if any(~isfinite(x)), return; end
% Do not subtract the unweighted finite-record mean before windowing:
% shaped out-of-band quantization error has a boundary-dependent record mean.
% Subtracting it creates an artificial Hann bin-1 component in the passband.
% The sine records have zero commanded DC; only FFT DC itself is excluded.
w=0.5-0.5*cos(2*pi*(0:N-1)/N);
X=fft(x.*w);
P=abs(X(1:N/2+1)).^2/(N*sum(w.^2));
P(2:end-1)=2*P(2:end-1);
signal=sum(P(m.signalBins+1));
noiseBins=setdiff(m.bandBins,m.signalBins);
noise=sum(P(noiseBins+1));
m.sndrDB=10*log10(signal/noise);
m.signalRmsV=sqrt(signal); m.noiseDistortionRmsV=sqrt(noise);
m.binPowerV2=P;
end
