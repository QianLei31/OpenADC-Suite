function plot_current
% Raw MOS transient data. No FFT/SNDR is inferred from this short record.
root=fileparts(mfilename('fullpath'));
folder=fullfile(root,'results','fast_full_tt_32_b4ec9d4d27');
d=readmatrix(fullfile(folder,'full.dat'),'FileType','text','NumHeaderLines',1);
t=d(:,1);keep=t>=1e-6;t=t(keep);d=d(keep,:);
fig=figure('Visible','off','Color','white','Position',[80 80 1400 850]);
tl=tiledlayout(fig,2,2,'TileSpacing','compact','Padding','compact');
nexttile;plot(t*1e6,.4*sin(2*pi*20000*t),'LineWidth',1.5);hold on
count=sum(d(:,8:14)>.9,2);stairs(t*1e6,(2*count-7)*.8/7,'LineWidth',.9);
xlabel('Time (us)');ylabel('Differential voltage (V)');grid on
title('Input and raw 3-bit DAC code');legend('Input','Decoded output','Location','northwest');
nexttile;plot(t*1e6,d(:,2:4),'LineWidth',1);grid on
xlabel('Time (us)');ylabel('Differential state (V)');title('Three transistor-level integrators');legend('x1','x2','x3');
nexttile;plot(t*1e6,d(:,5:7),'LineWidth',1);hold on;yline(.9,'--');grid on
xlabel('Time (us)');ylabel('Common-mode voltage (V)');title('Actual switched common-mode response');legend('CM1','CM2','CM3','VCM');
nexttile;
idx=t>max(t)-2/5.12e6;tv=t(idx)*1e6;
signals=d(idx,[18,19,20,21]);
for k=1:4,plot(tv,signals(:,k)+2*(4-k),'LineWidth',1.2);hold on;end
yticks([.9 2.9 4.9 6.9]);yticklabels({'Integrate','Quantize','Sum','Sample'});
xlabel('Time (us)');ylim([-.2 8]);grid on;title('Final two clock cycles; traces offset vertically');
sgtitle(tl,{'Conventional OTA SDM | SKY130 TT, 1.8 V, 27 C','32-clock functional transient; NOT a 100 dB SNDR measurement'},'FontSize',17);
exportgraphics(fig,fullfile(root,'transient.png'),'Resolution',150);
savefig(fig,fullfile(root,'transient.fig'));close(fig);
end
