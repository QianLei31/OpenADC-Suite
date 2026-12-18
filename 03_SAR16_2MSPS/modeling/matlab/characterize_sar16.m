function characterize_sar16
% Current dynamic characterization, with full foreground calibration.
P=sar16_config('target'); P.N=8192; P.toneBin=3687;
run_sar16_matlab(P,'v2/target_900k_final');
verify_sar16_dynamic_v2;
end
