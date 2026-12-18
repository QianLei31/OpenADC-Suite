set -eu
cd $PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929
nohup python3 debug_int1.py --tag r3_real_tol6 --ota real --u 0.6 --code 6 --cycles 12 --reltol 1e-6 --maxstep 1e-10 > r3_real_tol6.log 2>&1 < /dev/null &
printf '1e-6 PID %s\n' "$!"
nohup python3 debug_int1.py --tag r3_real_tol7 --ota real --u 0.6 --code 6 --cycles 12 --reltol 1e-7 --maxstep 5e-11 > r3_real_tol7.log 2>&1 < /dev/null &
printf '1e-7 PID %s\n' "$!"
python3 capture_cycle.py r2_real r2_ideal r2_boost r2_daclin
