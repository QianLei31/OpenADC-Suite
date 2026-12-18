set -eu
cd $PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929
nohup python3 debug_int1.py --tag r4_linear --ota linear --u 0.6 --code 6 --cycles 12 > r4_linear.log 2>&1 < /dev/null &
printf 'linear OTA PID %s\n' "$!"
nohup python3 debug_int1.py --tag r4_earlydac --dac-advance 8e-9 --u 0.6 --code 6 --cycles 12 > r4_earlydac.log 2>&1 < /dev/null &
printf 'early DAC PID %s\n' "$!"
nohup python3 debug_int1.py --tag r4_intlin --ideal integrate --ron 200 --u 0.6 --code 6 --cycles 12 > r4_intlin.log 2>&1 < /dev/null &
printf 'linear transfer switch PID %s\n' "$!"
nohup python3 debug_int1.py --tag r4_early_intlin --dac-advance 8e-9 --ideal integrate --ron 200 --u 0.6 --code 6 --cycles 12 > r4_early_intlin.log 2>&1 < /dev/null &
printf 'combined PID %s\n' "$!"
