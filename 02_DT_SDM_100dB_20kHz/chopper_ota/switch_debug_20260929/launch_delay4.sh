set -eu
cd $PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929
nohup python3 debug_int1.py --tag replay_delay4_64 --replay replay_peak64.json --cycles 64 --int-delay 4e-9 > replay_delay4_64.log 2>&1 < /dev/null &
printf '64-cycle 4 ns transfer-delay replay PID %s\n' "$!"
python3 capture_cycle.py z_real_c6 z_delay4_c6
