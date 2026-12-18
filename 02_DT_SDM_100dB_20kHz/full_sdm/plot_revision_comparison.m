function plot_revision_comparison(design)
% All curves/markers come from saved transistor simulations, not invented data.
root=fileparts(mfilename('fullpath'));
if nargin<1,design=fullfile(root,'revision_work','interface_window15');end
s=jsondecode(fileread(fullfile(design,'verification_summary.json')));
oldFolder=fullfile(root,'results','fast_extended_320_20000Hz_klu_t4_c2be52c516');
newFolder=s.full_run_directory;
old=readmatrix(fullfile(oldFolder,'full.dat'),'FileType','text','NumHeaderLines',1);
new=readmatrix(fullfile(newFolder,'full.dat'),'FileType','text','NumHeaderLines',1);
baseScan=dir(fullfile(root,'results','fast_loaded_quantizer_first_threshold_sweep_*','metrics.json'));
q0=jsondecode(fileread(fullfile(baseScan(1).folder,baseScan(1).name)));
q1=s.threshold_scan.metrics;
fig=figure('Visible','off','Color','white','Position',[50 50 1400 880]);
tl=tiledlayout(fig,2,2,'TileSpacing','compact','Padding','compact');
before=[.85 .325 .098];after=[0 .447 .741];
nexttile;
plot([q0.points.unscaled_sum_V],[q0.points.binary_code],'o--','Color',before,'LineWidth',1.2);hold on
plot([q1.points.unscaled_sum_V],[q1.points.binary_code],'s-','Color',after,'LineWidth',1.2);
xline(.8*2/7,':','Nominal');grid on;ylim([3.8 5.2]);xlim([.215 .345]);yticks([4 5]);
xlabel('Sum before passive scaling (V)');ylabel('Output code');
title({'Measured 4-to-5 threshold points',sprintf('Before: 0.28-0.30 V | After: %.3f-%.3f V',q1.first_positive_threshold_bracket_V(1),q1.first_positive_threshold_bracket_V(2))});
legend('Before','After','Location','southeast');
nexttile;
mask0=old(:,1)>1e-6;mask1=new(:,1)>1e-6;
plot(old(mask0,1)*1e6,old(mask0,4),'Color',before,'LineWidth',.8);hold on
plot(new(mask1,1)*1e6,new(mask1,4),'Color',after,'LineWidth',.9);grid on
xlabel('Time (us)');ylabel('Third state, differential (V)');title('Full-circuit third integrator output');legend('Before','After');
ylim([-.8 .8]);
nexttile;
target=s.config.integrator_coefficients(:);
rat0=[s.before_coefficients.results.fitted_increment_coefficient].'./target*100;
rat1=[s.after_coefficients.results.fitted_increment_coefficient].'./target*100;
b=bar([rat0 rat1]);b(1).FaceColor=before;b(2).FaceColor=after;hold on;yline(100,'k:');grid on
xticklabels({'INT1','INT2','INT3'});ylabel('Effective increment / target (%)');ylim([0 110]);
title('Same-aperture state-update regression');legend('Before','After','Location','northoutside','Orientation','horizontal');
for k=1:2,text(b(k).XEndPoints,b(k).YEndPoints+1,compose('%.2f',b(k).YEndPoints),'HorizontalAlignment','center','FontSize',10);end
nexttile;
b=bar([s.before.core_power_mW s.before.reference_power_mW;s.after.core_power_mW s.after.reference_power_mW],'stacked');
b(1).FaceColor=[.25 .4 .65];b(2).FaceColor=[.65 .75 .85];grid on
xticklabels({'Before','After'});ylabel('Measured port power (mW)');legend('VDD','Vrefp + Vrefn','Location','northoutside','Orientation','horizontal');
title('Same input and reference conditions');
xlabel('Excludes external input/VCM/clock drivers');
sgtitle(tl,{'SDM circuit correction | SKY130 TT, 1.8 V, 20 kHz input','320-clock functional comparison; 100 dB SNDR is not yet verified'},'FontSize',17);
exportgraphics(fig,fullfile(root,'revision_comparison.png'),'Resolution',150);
savefig(fig,fullfile(root,'revision_comparison.fig'));close(fig);
end
