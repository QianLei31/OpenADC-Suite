set -eu
cd $PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929
nohup python3 debug_int1.py --tag replay_staged2_64 --replay replay_peak64.json --cycles 64 --int-scale 4 --boost-delay 2e-9 > replay_staged2_64.log 2>&1 < /dev/null &
printf 'staged transfer 2 ns PID %s\n' "$!"
nohup python3 debug_int1.py --tag replay_staged4_64 --replay replay_peak64.json --cycles 64 --int-scale 4 --boost-delay 4e-9 > replay_staged4_64.log 2>&1 < /dev/null &
printf 'staged transfer 4 ns PID %s\n' "$!"
