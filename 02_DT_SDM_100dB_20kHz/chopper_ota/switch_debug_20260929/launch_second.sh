set -eu
cd $PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929
nohup python3 debug_int1.py --tag r2_real --ota real --u 0.6 --code 6 --cycles 12 > r2_real.log 2>&1 < /dev/null &
printf 'real PID %s\n' "$!"
nohup python3 debug_int1.py --tag r2_ideal --ota ideal --u 0.6 --code 6 --cycles 12 > r2_ideal.log 2>&1 < /dev/null &
printf 'ideal PID %s\n' "$!"
nohup python3 debug_int1.py --tag r2_boost --ota boost --u 0.6 --code 6 --cycles 12 > r2_boost.log 2>&1 < /dev/null &
printf 'gm boost PID %s\n' "$!"
nohup python3 debug_int1.py --tag r2_daclin --ota real --ideal dac --u 0.6 --code 6 --cycles 12 > r2_daclin.log 2>&1 < /dev/null &
printf 'linear DAC switches PID %s\n' "$!"
