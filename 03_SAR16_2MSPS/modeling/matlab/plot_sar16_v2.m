function plot_sar16_v2
% Engineering diagnostics from executed v2 records, never synthetic curves.
root=fileparts(fileparts(mfilename('fullpath'))); base=fullfile(root,'results','v2');
folder=fullfile(base,'figures'); if ~isfolder(folder), mkdir(folder); end
A=load(fullfile(base,'static_matlab_final.mat'),'S'); S=A.S;
A=load(fullfile(base,'faults_nonideal.mat'),'report'); faults=A.report;
A=load(fullfile(base,'target_900k_final.mat'),'R'); high=A.R;
A=load(fullfile(base,'target_100k_final.mat'),'R'); low=A.R;
A=load(fullfile(base,'original_900k_final.mat'),'R'); original=A.R;
A=load(fullfile(base,'simulink_900k_final.mat'),'R'); native=A.R;
blue=[.03 .36 .65]; orange=[.86 .35 .08]; green=[.10 .52 .35]; gray=[.55 .58 .62];
set(groot,'DefaultAxesFontName','Arial','DefaultTextFontName','Arial', ...
    'DefaultAxesFontSize',9,'DefaultLineLineWidth',1.1,'DefaultFigureColor','w');
n=S.samples; B=zeros(n,20);
for j=1:20, B(:,j)=2*double(bitget(S.packed_decisions,j))-1; end
weighted=max(0,min(65535,floor(B*double(S.parameters.loadedW)'/65536+32768)));
primary=double(S.primary_codes); first=find(diff(weighted)<0,1);
idx=max(1,first-18):min(n,first+25);
x=((idx-first)*S.parameters.rampStep)/S.parameters.q;
f=figure('Visible','off','Units','inches','Position',[1 1 11.5 7.6]);
tl=tiledlayout(2,2,'TileSpacing','compact','Padding','compact');
nexttile; stairs(x,weighted(idx),'Color',orange); hold on;
stairs(x,primary(idx),'Color',blue); grid on;
xlabel('Input relative to selected transition (LSB)'); ylabel('Output code');
title('a  First legacy backstep, same physical comparison words');
legend('Legacy weighted','V2 primary','Location','northwest');
nexttile; plot((1:n-1)/1e3,diff(weighted),'Color',orange); hold on;
plot((1:n-1)/1e3,diff(primary),'Color',blue); grid on; ylim([-1.25 2.25]);
xlabel('Ramp sample index (thousands)'); ylabel('Successive code difference');
title(sprintf('b  Full scan: weighted %d / V2 %d backward steps', ...
    S.weighted.summary.nonmonotonic_steps,S.corrected.summary.nonmonotonic_steps));
nexttile; rows=faults.rows; Y=zeros(12,3);
for bit=1:12
    r=rows([rows.bit]==bit);
    Y(bit,:)=[max([r.weighted_max_delta_code]) max([r.clipped_max_delta_code]) max([r.corrected_max_delta_code])];
end
b=bar(Y); b(1).FaceColor=gray; b(2).FaceColor=orange; b(3).FaceColor=blue;
set(gca,'YScale','log'); ylim([.5 1e3]); grid on;
xlabel('Injected comparison stage'); ylabel('Worst change from fault-free code');
title('c  48 full-transient bounded-error cases');
legend('Weighted','Unconditional clip','V2 primary','Location','northwest','FontSize',8);
nexttile; bar(1:12,high.last.cal.sem(1:12),'FaceColor',green); hold on;
yline(high.parameters.calMaxSEM,'--','Acceptance limit');
ylim([0 1.15*high.parameters.calMaxSEM]);
xlabel('Calibrated weight index'); ylabel('Block-mean SEM (output LSB)'); grid on;
title('d  ABBA observations, M = 4096 per polarity');
title(tl,{'V2 static monotonicity and retained redundant correction', ...
    '529,532-point full scan; sensitive regions additionally checked at 1/64 LSB'},'FontWeight','normal');
writeFigure(f,folder,'static_and_redundancy');

f=figure('Visible','off','Units','inches','Position',[1 1 11.5 4.6]);
tl=tiledlayout(1,2,'TileSpacing','compact','Padding','compact');
nexttile; [freq,p]=spectrum(high.frames(:,2),high.parameters); plot(freq/1e6,p,'Color',gray); hold on;
[freq,p]=spectrum(original.frames(:,3),original.parameters); plot(freq/1e6,p,'Color',orange);
[freq,p]=spectrum(high.frames(:,3),high.parameters); plot(freq/1e6,p,'Color',blue);
ylim([-165 5]); xlim([0 1]); grid on; xlabel('Frequency (MHz)'); ylabel('Relative power (dBc)');
title('a  Full-Nyquist FFT, final 16-bit integer codes');
legend('Nominal weights','Original Ron(V)','V2 target','Location','southoutside');
nexttile; Y=[low.metrics.nominal.SNDR_dB low.metrics.weighted.SNDR_dB low.metrics.corrected.SNDR_dB; ...
    high.metrics.nominal.SNDR_dB high.metrics.weighted.SNDR_dB high.metrics.corrected.SNDR_dB];
b=bar(Y); b(1).FaceColor=gray; b(2).FaceColor=green; b(3).FaceColor=blue;
set(gca,'XTick',[1 2],'XTickLabel',{'99.85 kHz','900.15 kHz'}); ylim([70 100]); grid on;
ylabel('SNDR (dB)'); title('b  Same plant and noisy foreground coefficients');
legend('Nominal','Weighted','V2 primary','Location','southoutside');
title(tl,'8192 samples at 2 MSPS; target Ron nonlinearity remains an unverified circuit assumption','FontWeight','normal');
writeFigure(f,folder,'dynamic');

f=figure('Visible','off','Units','inches','Position',[1 1 11 8]);
tl=tiledlayout(4,1,'TileSpacing','compact','Padding','compact');
t=native.trace.time; v=native.trace.signals.values; take=t>=t(end)-2e-6;
x=(t(take)-t(find(take,1)))*1e6; v=v(take,:);
nexttile; plot(x,v(:,1),'Color',gray); hold on; plot(x,v(:,2),'Color',blue);
ylabel('Voltage (V)'); title('a  Continuous stimulus and physical track/hold');
legend('Input','Track/hold','Location','eastoutside'); grid on;
xlim([0 x(end)]);
nexttile; plot(x,v(:,3),'Color',blue); hold on; plot(x,v(:,4),'Color',green);
ylabel('Voltage (V)'); title('b  Comparator residue and DAC dynamics');
legend('Residue','DAC','Location','eastoutside'); grid on;
xlim([0 x(end)]);
nexttile; plot(x,v(:,6),'Color',blue); hold on; plot(x,v(:,7),'Color',orange);
ylabel('Voltage (V)'); title('c  Preamp and latch');
legend('Preamp','Latch','Location','eastoutside'); grid on;
xlim([0 x(end)]);
nexttile; yyaxis left; stairs(x,v(:,9)); ylabel('Comparison stage');
yyaxis right; stairs(x,v(:,11)); ylabel('Valid'); ylim([-.1 1.2]); grid on;
xlabel('Elapsed time in displayed window (microseconds)');
title('d  20 comparisons and one completed conversion every 500 ns');
xlim([0 x(end)]);
title(tl,'Native Simulink V2: full foreground calibration followed by actual 1 ns transient execution','FontWeight','normal');
writeFigure(f,folder,'native_time_domain');
load_system(fullfile(root,'models','sar16_time_domain.slx'));
print('-ssar16_time_domain','-dpng','-r140',fullfile(folder,'simulink_model.png'));
fprintf('V2 figures: %s\n',folder);
end

function [frequency,db]=spectrum(codes,P)
y=(double(codes(:))+.5)*P.q-P.peak; y=y-mean(y); n=numel(y);
z=fft(y); p=abs(z(1:n/2+1)).^2; p(1)=0;
db=max(10*log10(max(p,realmin)/p(P.toneBin+1)),-180);
frequency=(0:n/2)'*P.fs/n;
end

function writeFigure(fig,folder,name)
exportgraphics(fig,fullfile(folder,[name '.png']),'Resolution',180);
exportgraphics(fig,fullfile(folder,[name '.pdf']),'ContentType','vector'); close(fig);
end
