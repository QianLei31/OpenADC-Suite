set -eu
cd $PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929
nohup python3 transfer_switch_matrix.py > transfer_switch_matrix.log 2>&1 < /dev/null &
printf 'six-cycle switch matrix PID %s\n' "$!"
