set -e
root=$PROJECT_ROOT/SKY130_SDM_100dB_20kHz
source "$root/project/spectre/env.sh"
python3 "$root/project/spectre/scripts/run_gmr_load.py"
out="$(cat "$root/project/spectre/results/latest_gmr_load.txt")"
tar czf "$root/project/spectre/results/gmr_load_results.tar.gz" -C "$out" .
