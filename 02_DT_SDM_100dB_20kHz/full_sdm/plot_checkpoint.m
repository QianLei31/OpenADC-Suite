function plot_checkpoint
root=fileparts(mfilename('fullpath'));a=dir(fullfile(root,'results','fast_extended_320_20000Hz_klu_t4_*'));
folder=fullfile(a(1).folder,a(1).name);
d=readmatrix(fullfile(folder,'checkpoint.dat'),'FileType','text','NumHeaderLines',1);
t=d(:,1);x=d(:,[2 4 6])-d(:,[3 5 7]);cycles=round((t(end)-1e-6)*5.12e6);
ix=find(d(1:end-1,11)<.9 & d(2:end,11)>=.9)+1;
at=t(ix)+20e-9;at=at(at>3e-6 & at<t(end));
bits=interp1(t,d(:,8:10),at)>.9;code=double(bits)*[4;2;1];v=(2*code-7)*.8/7;
f=figure('Visible','off','Color','white','Position',[50 50 1350 700]);tl=tiledlayout(2,1,'TileSpacing','compact');
nexttile;keep=t>1e-6;plot(t(keep)*1e6,.4*sin(2*pi*20000*t(keep)),'LineWidth',1.5);hold on;stairs(at*1e6,v,'LineWidth',.9);
grid on;xlabel('Time (us)');ylabel('Voltage (V)');legend('Input','3-bit output','Location','best');title('Full transistor SDM: input and decoded output');
nexttile;plot(t(keep)*1e6,x(keep,:),'LineWidth',.9);grid on;xlabel('Time (us)');ylabel('Differential state (V)');legend('x1','x2','x3','Location','best');
title('Three SC integrator outputs, including switching transients');
sgtitle(tl,sprintf('Simulation in progress | %d / 320 clocks | 20 kHz, 0.4 V peak differential',cycles),'FontSize',17);
exportgraphics(f,fullfile(folder,'progress.png'),'Resolution',120);close(f);
end
