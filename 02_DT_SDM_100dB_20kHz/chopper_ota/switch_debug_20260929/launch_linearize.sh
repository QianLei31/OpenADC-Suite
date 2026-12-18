set -eu
cd $PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929
nohup python3 debug_int1.py --tag replay_tg4_r150_64 --replay replay_peak64.json --cycles 64 --int-scale 4 --int-series 150 > replay_tg4_r150_64.log 2>&1 < /dev/null &
printf 'TG x4 + 150 ohm PID %s\n' "$!"
nohup python3 debug_int1.py --tag replay_tg4_r300_64 --replay replay_peak64.json --cycles 64 --int-scale 4 --int-series 300 > replay_tg4_r300_64.log 2>&1 < /dev/null &
printf 'TG x4 + 300 ohm PID %s\n' "$!"
