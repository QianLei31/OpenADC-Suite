function plot_sdm_results(r,m,mc,sim)
% Plot saved model evidence; can rerun independently of simulations.
cfg=r.cfg; fig=figure('Visible','off','Color','w','Position',[100 100 1200 780]);
tiledlayout(2,2,'Padding','compact','TileSpacing','compact');
nexttile;
ref=cfg.Vref^2/2;
semilogx(m.frequencyHz(2:end),10*log10(max(m.binPowerV2(2:end)/ref,1e-25)), ...
    'Color',[0 .35 .6]);hold on;
semilogx(mc.frequencyHz(2:end),10*log10(max(mc.binPowerV2(2:end)/ref,1e-25)), ...
    'Color',[.8 .35 .05]);
xline(cfg.BW,'k--');xlim([100 cfg.fs/2]);ylim([-190 0]);grid on;
xlabel('Frequency (Hz)');ylabel('Power per Hann bin (dBFS)');
title(sprintf('Ideal %.1f dB; example %.1f dB',m.sndrDB,mc.sndrDB));
legend('Ideal','20 pF + illustrative errors','20 kHz','Location','southwest');
nexttile;
t=r.amplitudeTable;
valid=t.OverloadCount==0 & ~t.Unstable;
plot(t.Input_dBFS(valid),t.SNDR_dB(valid),'o-','LineWidth',1.4);hold on;
overload=t.OverloadCount>0 & ~t.Unstable;
plot(t.Input_dBFS(overload),t.SNDR_dB(overload),'rx','MarkerSize',10,'LineWidth',2);
yline(100,'k--');grid on;xlim([-80 0]);
xlabel('Input amplitude (dBFS)');ylabel('In-band SNDR (dB)');
title('Ideal amplitude sweep');
legend('No quantizer overload','Quantizer overload','100 dB','Location','southeast');
text(-77,126,'0 dBFS: state divergence','FontSize',10,'Color',[.7 .15 .1]);
nexttile;
start=cfg.warmup+1;idx=start:start+299;
plot((0:numel(idx)-1)/cfg.fs*1e6,sim.stateV(:,idx).');
grid on;xlabel('Time after warmup (us)');ylabel('Differential state voltage (V)');
title('Scaled integrator states');legend('x1','x2','x3','Location','best');
nexttile;hold on;
for temperature=[27 125]
    cs=unique(r.samplingTable.Cs_per_side_pF);means=zeros(size(cs));lows=means;highs=means;
    for j=1:numel(cs)
        v=r.samplingTable.SNDR_dB(r.samplingTable.Cs_per_side_pF==cs(j) & r.samplingTable.Temperature_C==temperature);
        means(j)=mean(v);lows(j)=means(j)-min(v);highs(j)=max(v)-means(j);
    end
    errorbar(cs,means,lows,highs,'o-','LineWidth',1.3,'DisplayName',sprintf('%d C',temperature));
end
yline(100,'k--','DisplayName','100 dB');grid on;
xlabel('Sampling capacitance per side (pF)');ylabel('In-band SNDR (dB)');
title('Basic sampling noise only; three seeds');legend('Location','southeast');
sgtitle('3rd-order, 3-bit CIFF | OSR 128 | Behavioral simulation');
exportgraphics(fig,fullfile(cfg.outputDir,'overview.png'),'Resolution',160);
exportgraphics(fig,fullfile(cfg.outputDir,'overview.pdf'),'ContentType','vector');
savefig(fig,fullfile(cfg.outputDir,'overview.fig'));close(fig);
end
