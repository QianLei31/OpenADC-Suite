% Small interactive demonstration. Increase N/calM for characterization.
run(fullfile(fileparts(mfilename('fullpath')),'startup_sar16.m'));
P=sar16_config('target'); P.N=1024; P.toneBin=461;
P.calM=4096; P.trimN=512;
R=run_sar16(P,'v2/demo_target','rapid-accelerator');
open_system('sar16_time_domain');
