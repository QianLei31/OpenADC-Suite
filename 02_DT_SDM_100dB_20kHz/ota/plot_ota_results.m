function plot_ota_results()
% Plot actual ngspice data; no generated or fitted measurement points.
root=fileparts(mfilename('fullpath'));out=fullfile(root,'results');
ac=readmatrix(fullfile(out,'ac_tt_1.80_+27','ac.dat'),'NumHeaderLines',1);
noise=readmatrix(fullfile(out,'ac_tt_1.80_+27','noise.dat'),'NumHeaderLines',1);
baseline=readmatrix(fullfile(root,'explore','long2','ac_tt_1.80_+27','noise.dat'),'NumHeaderLines',1);
step=readmatrix(fullfile(out,'feedback_tt_1.80_+27','settling.dat'),'NumHeaderLines',1);
sw=readmatrix(fullfile(out,'sc_tt_1.80_+27','switched.dat'),'NumHeaderLines',1);
fig=figure('Visible','off','Color','w','Position',[80 80 1200 800]);
tiledlayout(2,2,'TileSpacing','compact','Padding','compact');
nexttile;g=complex(ac(:,2),ac(:,3));
yyaxis left;semilogx(ac(:,1),20*log10(abs(g)));ylabel('Open-loop differential gain (dB)');
yyaxis right;semilogx(ac(:,1),unwrap(angle(g))*180/pi);ylabel('Phase (deg)');
xlim([10 1e9]);grid on;xlabel('Frequency (Hz)');title('OTA with 11.49 pF external equivalent load / side');
nexttile;
plot((step(:,1)-201e-9)*1e9,step(:,2),'LineWidth',1.3);hold on;
yline(.384,'k--');xline(85,'r:');xlim([-10 200]);grid on;
xlabel('Time from end of input edge (ns)');ylabel('Differential output (V)');
title('Actual capacitive feedback: 0.384 V step');
legend('PDK simulation','Command','85 ns','Location','best');
nexttile;
loglog(noise(:,1),noise(:,3)*1e9,'LineWidth',1.3);hold on;
loglog(baseline(:,1),baseline(:,3)*1e9,'--');
grid on;xlim([10 1e7]);xlabel('Frequency (Hz)');ylabel('Input noise (nV / sqrt(Hz))');
title('Bare OTA noise; SC noise not signed off');
legend('Selected OTA','Earlier long2 candidate','Location','northeast');
nexttile;
sel=sw(:,1)>6e-6 & sw(:,1)<7.2e-6;
yyaxis left;plot(sw(sel,1)*1e6,sw(sel,2));ylabel('Differential output (V)');
yyaxis right;plot(sw(sel,1)*1e6,(sw(sel,3)-.9)*1e3);ylabel('Common-mode error (mV)');
grid on;xlabel('Time (us)');title('5.12 MHz SC test, ideal 10-ohm switches');
sgtitle('SKY130 ngspice-46 | First-integrator OTA candidate | TT 1.8 V 27 C');
exportgraphics(fig,fullfile(out,'ota_summary.png'),'Resolution',160);
exportgraphics(fig,fullfile(out,'ota_summary.pdf'),'ContentType','vector');
savefig(fig,fullfile(out,'ota_summary.fig'));close(fig);
end
