set -eu
cd $PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929
nohup python3 debug_int1.py --tag replay_linear64 --replay replay_peak64.json --cycles 64 --ota linear > replay_linear64.log 2>&1 < /dev/null &
printf '64-cycle linear OTA control PID %s\n' "$!"
nohup python3 debug_int1.py --tag replay_tg2_64 --replay replay_peak64.json --cycles 64 --int-scale 2 > replay_tg2_64.log 2>&1 < /dev/null &
printf '64-cycle TG x2 PID %s\n' "$!"
nohup python3 debug_int1.py --tag replay_tg4_64 --replay replay_peak64.json --cycles 64 --int-scale 4 > replay_tg4_64.log 2>&1 < /dev/null &
printf '64-cycle TG x4 PID %s\n' "$!"
