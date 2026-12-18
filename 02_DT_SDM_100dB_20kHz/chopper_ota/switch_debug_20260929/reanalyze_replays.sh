set -eu
cd $PROJECT_ROOT/SKY130_SDM_100dB_20kHz/project/spectre/review_chop/switch_debug_20260929
python3 debug_int1.py --tag replay_base64 --analyse-only
python3 debug_int1.py --tag replay_early64 --analyse-only
python3 debug_int1.py --tag replay_delay64 --analyse-only
python3 debug_int1.py --tag replay_delay4_64 --analyse-only
