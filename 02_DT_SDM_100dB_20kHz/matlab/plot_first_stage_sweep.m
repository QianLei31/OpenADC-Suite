function plot_first_stage_sweep(r,out)
fig=figure('Visible','off','Color','w','Position',[80 80 1280 840]);
tiledlayout(2,2,'Padding','compact','TileSpacing','compact');
nexttile;
data=r.worstSNDR;data(~isfinite(data))=20;
imagesc(data);set(gca,'YDir','normal');clim([40 125]);colorbar;
xticks(1:numel(r.bandwidthMHz));xticklabels(compose('%g',r.bandwidthMHz));
yticks(1:numel(r.gainDB));yticklabels(compose('%g',r.gainDB));
xlabel('OTA GBW (MHz; Inf = instantaneous settling)');ylabel('OTA DC gain (dB)');
title({'Worst SNDR of two tones (dB), no added noise', ...
    'White x: state/quantizer check failed'});hold on;
[iy,ix]=find(~r.stateAndQuantizerChecks);plot(ix,iy,'wx','MarkerSize',7,'LineWidth',1.2);
nexttile;hold on;
colors=lines(4);selected=[40 60 80 Inf];
finiteBW=isfinite(r.bandwidthMHz);
for j=1:numel(selected)
    row=find(r.gainDB==selected(j));v=r.worstSNDR(row,finiteBW);
    v(~r.stateAndQuantizerChecks(row,finiteBW))=NaN;
    semilogx(r.bandwidthMHz(finiteBW),v,'o-','Color',colors(j,:), ...
        'DisplayName',sprintf('A0=%g dB',selected(j)));
end
set(gca,'XScale','log');yline(100,'k--','DisplayName','100 dB');
yline(113,':','Color',[.4 .4 .4],'DisplayName','113 dB reserve');grid on;
xlabel('OTA GBW (MHz)');ylabel('Worst in-band SNDR (dB)');
title('Points failing state/quantizer checks omitted');legend('Location','southeast');
nexttile;hold on;
sc=r.exampleSC;t=linspace(0,sc.integrationTime,600);
target=.2; % response from zero state to an ideal +0.2 V increment
for bw=[2 5 10 20]
    invA=10^(-80/20);
    v=target/(1+sc.mI*invA)*(1-exp(-2*pi*bw*1e6*(sc.betaIntegration+invA)*t));
    plot(t*1e9,v,'DisplayName',sprintf('%g MHz',bw));
end
yline(target,'k--','DisplayName','Infinite gain/BW');grid on;
xlabel('Time in integration phase (ns)');ylabel('Differential output (V)');
title('One integration event, A0=80 dB');legend('Location','southeast');
nexttile;
mi=r.idealMetric;me=r.exampleMetric;ref=r.cfg.Vref^2/2;
semilogx(mi.frequencyHz(2:end),10*log10(max(mi.binPowerV2(2:end)/ref,1e-25)));hold on;
semilogx(me.frequencyHz(2:end),10*log10(max(me.binPowerV2(2:end)/ref,1e-25)));
xline(r.cfg.BW,'k--');xlim([100 r.cfg.fs/2]);ylim([-200 0]);grid on;
xlabel('Frequency (Hz)');ylabel('Power per Hann bin (dBFS)');
title(sprintf('Ideal %.1f dB; 80 dB / 20 MHz %.1f dB',mi.sndrDB,me.sndrDB));
legend('Ideal','Finite A0 and GBW','20 kHz','Location','southwest');
sgtitle('First SC integrator: finite DC gain and finite bandwidth');
exportgraphics(fig,fullfile(out,'gain_bandwidth.png'),'Resolution',160);
exportgraphics(fig,fullfile(out,'gain_bandwidth.pdf'),'ContentType','vector');
savefig(fig,fullfile(out,'gain_bandwidth.fig'));close(fig);
end
