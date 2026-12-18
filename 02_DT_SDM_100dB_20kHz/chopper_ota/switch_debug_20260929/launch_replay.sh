set -eu
cd $PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929
nohup python3 debug_int1.py --tag replay_base64 --replay replay_peak64.json --cycles 64 > replay_base64.log 2>&1 < /dev/null &
printf '64-cycle baseline replay PID %s\n' "$!"
nohup python3 debug_int1.py --tag replay_early64 --replay replay_peak64.json --cycles 64 --dac-advance 8e-9 > replay_early64.log 2>&1 < /dev/null &
printf '64-cycle DAC advance replay PID %s\n' "$!"
nohup python3 debug_int1.py --tag replay_delay64 --replay replay_peak64.json --cycles 64 --int-delay 8e-9 > replay_delay64.log 2>&1 < /dev/null &
printf '64-cycle transfer delay replay PID %s\n' "$!"
