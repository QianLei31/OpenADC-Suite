function plot_sampled_noise(r,out)
fig=figure('Visible','off','Color','w','Position',[80 80 1150 440]);
tiledlayout(1,2,'Padding','compact','TileSpacing','compact');
nexttile;
if isfield(r,'calibratedSpectrum'),s=r.calibratedSpectrum;else,s=r.spectra{3};end
loglog(s(:,1),sqrt(s(:,2))*1e9,'LineWidth',1.4);hold on;
loglog(s(:,1),sqrt(s(:,3))*1e9,'LineWidth',1.4);
loglog(s(:,1),sqrt(s(:,2)+s(:,3))*1e9,'k--','LineWidth',1.2);
grid on;xlim([10 2e4]);xlabel('Baseband frequency (Hz)');ylabel('Input-equivalent noise (nV / sqrt(Hz))');
if isfield(r,'calibrated')
    title(sprintf('After alias folding; calibrated pole %.1f MHz',r.calibrated.effective_closed_pole_MHz));
else
    title('After alias folding; assumed pole 30.7 MHz');
end
legend('Nonflicker','Flicker','Total OTA','Location','southwest');
nexttile;
plot(r.table.AssumedClosedPole_MHz,r.table.OTA_nonflicker_uVrms,'o-','LineWidth',1.4);hold on;
plot(r.table.AssumedClosedPole_MHz,r.table.OTA_flicker_uVrms,'s-','LineWidth',1.4);
plot(r.table.AssumedClosedPole_MHz,r.table.OTA_total_uVrms,'k^-','LineWidth',1.4);
yline(0.8,':','Original OTA allocation');ylim([.7 3]);
if isfield(r,'calibrated')
    plot(r.calibrated.effective_closed_pole_MHz,r.calibrated.OTA_total_uVrms,'kp','MarkerSize',12,'MarkerFaceColor',[.95 .8 .2],'HandleVisibility','off');
end
grid on;xlabel('Assumed effective closed-loop pole (MHz)');ylabel('10 Hz - 20 kHz input noise (uVrms)');
title('Sensitivity to reduced-model bandwidth');legend('Nonflicker','Flicker','Total OTA','Location','northwest');
sgtitle('PDK noise spectrum + two-phase reduced model (not transistor PNoise)');
exportgraphics(fig,fullfile(out,'sampled_noise.png'),'Resolution',160);
exportgraphics(fig,fullfile(out,'sampled_noise.pdf'),'ContentType','vector');
savefig(fig,fullfile(out,'sampled_noise.fig'));close(fig);
end
