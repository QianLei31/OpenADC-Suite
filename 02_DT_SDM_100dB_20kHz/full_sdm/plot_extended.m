function plot_extended(folder)
% Full MOS transient, retained after 64 startup clocks. Spectrum is qualitative.
root=fileparts(mfilename('fullpath'));
if nargin<1
    dirs=dir(fullfile(root,'results','fast_extended_320_20000Hz_klu_t4_*'));
    assert(numel(dirs)==1);folder=fullfile(dirs(1).folder,dirs(1).name);
end
m=jsondecode(fileread(fullfile(folder,'metrics.json')));
s=readmatrix(fullfile(folder,'samples.csv'));
d=readmatrix(fullfile(folder,'full.dat'),'FileType','text','NumHeaderLines',1);
fs=5.12e6;fin=m.input_frequency_Hz;
keep=d(:,1)>=1e-6;t=d(keep,1);d=d(keep,:);
f=figure('Visible','off','Color','white','Position',[40 40 1500 1050]);
tl=tiledlayout(f,3,2,'TileSpacing','compact','Padding','compact');
nexttile;plot(t*1e6,m.input_peak_V*sin(2*pi*fin*t),'LineWidth',1.5);hold on
stairs(s(:,1)*1e6,s(:,4),'LineWidth',.8);grid on
xlabel('Time (us)');ylabel('Differential voltage (V)');title('Input and sampled 3-bit output');legend('Input','Decoded code','Location','best');
nexttile;plot(t*1e6,d(:,2:4),'LineWidth',.9);grid on
xlabel('Time (us)');ylabel('Differential state (V)');title('All three transistor-level integrators');legend('x1','x2','x3','Location','best');
nexttile;
L=32;v=filter(ones(L,1)/L,1,s(:,4));delay=(L-1)/(2*fs);
plot((s(L:end,1)-delay)*1e6,v(L:end),'LineWidth',1.4);hold on
plot(t*1e6,m.input_peak_V*sin(2*pi*fin*t),'--','LineWidth',1);grid on
xlabel('Delay-aligned time (us)');ylabel('Voltage (V)');title('32-sample moving average (display only)');legend('Smoothed output','Input');
nexttile;plot(t*1e6,d(:,5:7),'LineWidth',.7);hold on;yline(.9,'--');grid on
xlabel('Time (us)');ylabel('Common mode (V)');title('Common-mode response including switching spikes');legend('CM1','CM2','CM3','VCM','Location','best');
nexttile;
N=2^floor(log2(size(s,1)));x=s(end-N+1:end,4);w=.5-.5*cos(2*pi*(0:N-1)'/N);
X=fft(x.*w);P=abs(X(1:N/2+1)).^2/(N*sum(w.^2));P(2:end-1)=2*P(2:end-1);
freq=(0:N/2)'*fs/N;
semilogx(freq(2:end),10*log10(max(P(2:end)/(.8^2/2),realmin)),'LineWidth',1.1);hold on;xline(20e3,'--','20 kHz');grid on
xlabel('Frequency (Hz)');ylabel('Bin power (dBFS)');xlim([1e4 fs/2]);
title(sprintf('%d-point Hann spectrum; resolution %.0f Hz',N,fs/N));
text(.04,.12,'Too short for in-band SNDR','Units','normalized','Color',[.7 .1 .1],'FontWeight','bold');
nexttile;idx=t>max(t)-2/fs;
v=d(idx,[18 19 20 21]);for k=1:4,plot(t(idx)*1e6,v(:,k)+2*(4-k),'LineWidth',1);hold on;end
yticks([.9 2.9 4.9 6.9]);yticklabels({'Integrate','Quantize','Sum','Sample'});ylim([-.2 8]);grid on
xlabel('Time (us)');title('Final two clock cycles');
sgtitle(tl,sprintf('Full SKY130 transistor SDM | %d clocks | %.0f kHz input | TT, 1.8 V\nFunctional transient; intrinsic random device noise is not included',m.post_reset_clock_cycles,fin/1e3),'FontSize',17);
exportgraphics(f,fullfile(folder,'extended.png'),'Resolution',150);savefig(f,fullfile(folder,'extended.fig'));close(f);
end
