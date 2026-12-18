set -e
root=$PROJECT_ROOT/SKY130_SDM_100dB_20kHz
source "$root/project/spectre/env.sh"
python3 "$root/project/spectre/scripts/run_gm_experiment.py"
