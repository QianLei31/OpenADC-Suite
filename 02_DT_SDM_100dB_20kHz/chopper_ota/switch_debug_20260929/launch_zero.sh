set -eu
cd $PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929
nohup python3 zero_charge_matrix.py > zero_matrix.log 2>&1 < /dev/null &
printf 'six-cycle matrix coordinator PID %s\n' "$!"
