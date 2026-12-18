set -eu
cd $PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929
nohup python3 debug_int1.py --tag v3c_zero_base32 --replay replay_zero32.json --cycles 32 --phase-profile phase_v3c.json --real-chop > v3c_zero_base32.log 2>&1 < /dev/null &
printf 'near-zero 32-cycle baseline PID %s\n' "$!"
nohup python3 debug_int1.py --tag v3c_zero_tg4_32 --replay replay_zero32.json --cycles 32 --phase-profile phase_v3c.json --real-chop --int-scale 4 > v3c_zero_tg4_32.log 2>&1 < /dev/null &
printf 'near-zero 32-cycle TG x4 PID %s\n' "$!"
