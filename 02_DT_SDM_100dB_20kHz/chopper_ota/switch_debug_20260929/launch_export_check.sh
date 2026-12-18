set -eu
cd $PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929
nohup python3 check_export.py > export_tg4_smoke.log 2>&1 < /dev/null &
printf 'exported first-stage six-cycle check PID %s\n' "$!"
