function plot_sar16_results
% Historical v1 figures; use plot_sar16_v2 for the current implementation.
root=fileparts(fileparts(mfilename('fullpath'))); folder=fullfile(root,'results','figures');
if ~isfolder(folder), mkdir(folder); end
A=load(fullfile(root,'results','target_M4096_100k_8192.mat'),'R'); low=A.R;
A=load(fullfile(root,'results','target_M4096_900k_8192.mat'),'R'); high=A.R;
A=load(fullfile(root,'results','original_M256_900k_8192.mat'),'R'); original=A.R;
A=load(fullfile(root,'results','demo_target.mat'),'R'); demo=A.R;
A=load(fullfile(root,'results','static_full_range.mat'),'S'); static=A.S;
blue=[.05 .34 .63]; orange=[.85 .33 .08]; green=[.13 .53 .36]; gray=[.55 .58 .62];
set(groot,'DefaultAxesFontName','Arial','DefaultTextFontName','Arial', ...
    'DefaultAxesFontSize',9,'DefaultLineLineWidth',1,'DefaultFigureColor','w');
f=figure('Visible','off','Units','inches','Position',[1 1 11.5 4.8]);
tl=tiledlayout(1,2,'TileSpacing','compact','Padding','compact');
nexttile; [frequency,p]=spectrum(high.frames(:,2),high.parameters); plot(frequency/1e6,p,'Color',gray); hold on;
[frequency,p]=spectrum(original.frames(:,3),original.parameters); plot(frequency/1e6,p,'Color',orange);
[frequency,p]=spectrum(high.frames(:,3),high.parameters); plot(frequency/1e6,p,'Color',blue);
ylim([-165 5]); xlim([0 1]); grid on; xlabel('Frequency (MHz)'); ylabel('Relative power (dBc)');
title('a  Full-band final integer-code FFT');
legend('Nominal weights','Original Ron nonlinearity','Calibrated target','Location','southoutside','FontSize',8);
nexttile;
Y=[low.metrics.nominal.SNDR_dB low.metrics.weighted.SNDR_dB low.metrics.clipped_interval.SNDR_dB; ...
    high.metrics.nominal.SNDR_dB high.metrics.weighted.SNDR_dB high.metrics.clipped_interval.SNDR_dB];
b=bar(Y); b(1).FaceColor=gray; b(2).FaceColor=blue; b(3).FaceColor=green; hold on;
plot(2,original.metrics.weighted.SNDR_dB,'d','Color',orange,'MarkerFaceColor',orange,'MarkerSize',7);
text(1.25,54.7,sprintf('Original Ron: %.2f dB at 900 kHz',original.metrics.weighted.SNDR_dB),'Color',orange,'FontSize',8);
set(gca,'XTick',[1 2],'XTickLabel',{'99.85 kHz','900.15 kHz'}); ylabel('SNDR (dB)'); ylim([45 100]); grid on;
title('b  Calibration and explicit parameter assumptions');
legend('Nominal weights','Weighted calibration','Clipped interval','Original Ron','Location','southoutside','FontSize',8);
title(tl,{'16-bit output / 2 MSPS behavioral model', ...
    'N = 8192; full 1 MHz bandwidth; target k_R = 0.001; M = 4096 per polarity'},'FontWeight','normal');
export(f,folder,'dynamic_comparison');

f=figure('Visible','off','Units','inches','Position',[1 1 10.8 9]);
tl=tiledlayout(5,1,'TileSpacing','compact','Padding','compact');
t=demo.trace.time; v=demo.trace.signals.values;
idx=t>=t(end)-2e-6; t0=t(find(idx,1)); x=(t(idx)-t0)*1e6; v=v(idx,:);
nexttile; plot(x,v(:,1),'Color',gray); hold on; plot(x,v(:,2),'Color',blue);
ylabel('V_{diff} (V)'); title('a  Continuous input and physical track/hold node'); legend('Input','Track/hold','Location','eastoutside'); grid on;
nexttile; plot(x,v(:,3),'Color',blue); hold on; plot(x,v(:,4),'Color',green);
ylabel('Voltage (V)'); title('b  DAC state and comparator residue'); legend('Residue','DAC','Location','eastoutside'); grid on;
nexttile; plot(x,v(:,6),'Color',blue); hold on; plot(x,v(:,7),'Color',orange);
ylabel('Voltage (V)'); title('c  Preamp integration, saturation and latch regeneration'); legend('Preamp','Latch','Location','eastoutside'); grid on;
nexttile; yyaxis left; stairs(x,v(:,8)); ylabel('Phase'); ylim([-.2 5.2]);
yyaxis right; stairs(x,v(:,9)); ylabel('SAR bit'); ylim([0 21]);
title('d  Phase sequence: reset / track / settle / integrate / regenerate / logic'); grid on;
nexttile; yyaxis left; plot(x,v(:,18)*1e6); ylabel('Reference droop (\muV)');
yyaxis right; stairs(x,v(:,11)); ylabel('Valid'); ylim([-.1 1.2]); xlabel('Elapsed time in displayed window (\mus)'); grid on;
title('e  Reference recovery and one valid pulse every 500 ns');
title(tl,'Native Simulink transient: states evolve at 1 ns; no precomputed ADC waveform','FontWeight','normal');
export(f,folder,'time_domain');

f=figure('Visible','off','Units','inches','Position',[1 1 10.8 5]);
tl=tiledlayout(1,2,'TileSpacing','compact','Padding','compact'); C=high.calibration;
delta=(C(:,23:42)-double(high.parameters.nominalW))/65536;
elapsed=(C(:,21)+(19-C(:,16))*(high.parameters.calSettle+high.parameters.calIntegrate+high.parameters.regen+high.parameters.logic))*1e3;
nexttile; stairs([0;elapsed;elapsed(end)+2],[zeros(1,4);delta(:,[1 2 3 12]);delta(end,[1 2 3 12])]);
xlabel('Elapsed foreground time (ms)'); ylabel('Correction vs nominal (LSB)'); grid on;
legend('W_1','W_2','W_3','W_{12}','Location','southwest');
title('a  Observed foreground coefficient updates');
nexttile; bar(1:20,delta(end,:),'FaceColor',blue); grid on;
xlabel('Coefficient index'); ylabel('Correction vs nominal (LSB)'); title('b  Final digital coefficients');
title(tl,{sprintf('Offset trim = %.0f microV; M = %d per polarity; calibration complete',high.last.cal.trim*1e6,high.parameters.calM), ...
    'Nominal low-bit ratios anchor the estimate; absolute gain is not calibrated'},'FontWeight','normal');
export(f,folder,'calibration');

f=figure('Visible','off','Units','inches','Position',[1 1 11 7.3]);
tl=tiledlayout(2,2,'TileSpacing','compact','Padding','compact');
nexttile; plot(1:65534,static.weighted.code_density_area_DNL_LSB,'Color',blue); grid on; xlim([0 65535]);
xlabel('Output code'); ylabel('Code-density area / mean - 1');
title(sprintf('a  Weighted: %d backward steps; %d unobserved codes',static.weighted.summary.nonmonotonic_steps,static.weighted.summary.unobserved_interior_codes_at_grid));
nexttile; plot(1:65534,static.interval.code_density_area_DNL_LSB,'Color',green); grid on; xlim([0 65535]);
xlabel('Output code'); ylabel('Code-density area / mean - 1');
title(sprintf('b  Strict + fallback: %d backward steps',static.interval.summary.nonmonotonic_steps));
nexttile; plot(1:65534,static.clipped_interval.DNL_LSB,'Color',blue); grid on; xlim([0 65535]);
xlabel('Output code'); ylabel('Transition DNL (LSB)');
title(sprintf('c  Clipped interval: DNL [%.3f, %.3f] LSB',static.clipped_interval.summary.DNL_min_LSB,static.clipped_interval.summary.DNL_max_LSB));
nexttile; plot(1:65535,static.clipped_interval.INL_LSB,'Color',green); grid on; xlim([0 65535]);
xlabel('Transition code'); ylabel('Endpoint INL (LSB)');
title(sprintf('d  Clipped interval: |INL|_{max} = %.3f LSB',static.clipped_interval.summary.INL_peak_LSB));
title(tl,{'Full-range deterministic transient ramp; input grid = 0.125 LSB', ...
    'Clipped intervals sacrifice recovery from early comparison errors; see bounded-error test'},'FontWeight','normal');
export(f,folder,'static_decoder_comparison');

model='sar16_time_domain'; load_system(fullfile(root,'models',[model '.slx']));
print(['-s' model],'-dpng','-r140',fullfile(folder,'simulink_model.png'));
fprintf('Saved diagnostic figures in %s\n',folder);
end
function [frequency,db]=spectrum(codes,P)
y=(double(codes(:))+.5)*P.q-P.peak; y=y-mean(y); n=numel(y);
z=fft(y); p=abs(z(1:n/2+1)).^2; p(1)=0;
db=10*log10(max(p,realmin)/p(P.toneBin+1)); db=max(db,-180);
frequency=(0:n/2)'*P.fs/n;
end
function export(fig,folder,name)
exportgraphics(fig,fullfile(folder,[name '.png']),'Resolution',180);
exportgraphics(fig,fullfile(folder,[name '.pdf']),'ContentType','vector');
close(fig);
end
