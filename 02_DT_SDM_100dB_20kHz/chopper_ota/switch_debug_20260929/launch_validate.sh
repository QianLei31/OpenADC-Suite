set -eu
cd $PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929
nohup python3 validate_v3c.py > validate_v3c.log 2>&1 < /dev/null &
printf '32-cycle measured-clock and chopper checks PID %s\n' "$!"
