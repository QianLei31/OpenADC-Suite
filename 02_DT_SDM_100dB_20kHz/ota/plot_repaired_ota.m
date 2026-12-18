function plot_repaired_ota()
root=fileparts(mfilename('fullpath'));out=fullfile(root,'repaired');
s=jsondecode(fileread(fullfile(out,'verification.json')));
before=readmatrix(fullfile(root,'repair','hybrid','ugb10_i8uA_samplefirst_nt1_n4096','sampled.dat'),'NumHeaderLines',1);
after=readmatrix(fullfile(s.hybrid(1).raw_folder,'sampled.dat'),'NumHeaderLines',1);
a0=readmatrix(fullfile(root,'repair','original_same_load','ac_tt_1.80_+27','ac.dat'),'NumHeaderLines',1);
a1=readmatrix(fullfile(root,'repair','selected_integration_load','ac_tt_1.80_+27','ac.dat'),'NumHeaderLines',1);
fig=figure('Visible','off','Color','w','Position',[70 70 1200 800]);
tiledlayout(2,2,'Padding','compact','TileSpacing','compact');
nexttile;
[f,p0]=spectrum(before(:,2));[~,p1]=spectrum(after(:,2));
plot(f/1e3,p0,'Color',[.7 .35 .15]);hold on;plot(f/1e3,p1,'Color',[0 .35 .65]);
xlim([0 20]);ylim([-160 0]);grid on;
xlabel('Frequency (kHz)');ylabel('Power per Hann bin (dBFS)');
title('Real first OTA in ideal remaining loop; no device noise');
legend('Bias reduction only: 71.8 dB','Repaired: 109.4 dB','Location','southwest');
nexttile;
semilogx(a0(:,1),20*log10(abs(complex(a0(:,2),a0(:,3)))),'LineWidth',1.3);hold on;
semilogx(a1(:,1),20*log10(abs(complex(a1(:,2),a1(:,3)))),'LineWidth',1.3);
yline(0,'k:');grid on;xlim([10 1e8]);
xlabel('Frequency (Hz)');ylabel('Open-loop differential gain (dB)');
title('Same external output load: 31.3 pF / side');
legend('Original: 28.5 MHz UGB','Repaired: 5.0 MHz UGB','Location','southwest');
nexttile;
bar([s.original_same_load.power_mW s.repaired_same_load.power_mW]);
xticklabels({'Original','Repaired'});ylabel('DC power (mW)');grid on;
title(sprintf('Power reduced %.1f%%',s.power_reduction_fraction*100));
nexttile;
plot((0:149)/5.12,after(1:150,3:5));grid on;
xlabel('Time (us)');ylabel('Sampled state (V differential)');
title('Repaired TT loop: bounded integrator states');legend('First, transistor','Second, ideal','Third, ideal','Location','best');
sgtitle('SKY130 first-integrator circuit repair | 10 uA reference | 1.8 V');
exportgraphics(fig,fullfile(out,'circuit_repair.png'),'Resolution',160);
exportgraphics(fig,fullfile(out,'circuit_repair.pdf'),'ContentType','vector');
savefig(fig,fullfile(out,'circuit_repair.fig'));close(fig);
end
function [f,p]=spectrum(x)
N=numel(x);w=.5-.5*cos(2*pi*(0:N-1)'/N);X=fft(x.*w);
P=abs(X(1:N/2+1)).^2/(N*sum(w.^2));P(2:end-1)=2*P(2:end-1);
p=10*log10(max(P/(.8^2/2),1e-25));f=(0:N/2)'*5.12e6/N;
end
