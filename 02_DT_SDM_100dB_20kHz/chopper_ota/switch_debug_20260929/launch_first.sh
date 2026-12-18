set -eu
cd $PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929
nohup python3 debug_int1.py --tag real_u06_c6 --ota real --u 0.6 --code 6 --cycles 16 > real_u06_c6.log 2>&1 < /dev/null &
printf 'real runner PID %s\n' "$!"
nohup python3 debug_int1.py --tag ideal_u06_c6 --ota ideal --u 0.6 --code 6 --cycles 16 > ideal_u06_c6.log 2>&1 < /dev/null &
printf 'ideal runner PID %s\n' "$!"
