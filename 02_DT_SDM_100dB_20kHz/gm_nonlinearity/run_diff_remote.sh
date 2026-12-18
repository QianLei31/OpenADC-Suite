set -e
root=$PROJECT_ROOT/SKY130_SDM_100dB_20kHz
source "$root/project/spectre/env.sh"
python3 "$root/project/spectre/scripts/run_diff_pair.py"
out="$(cat "$root/project/spectre/results/latest_diff_pair_gm.txt")"
tar czf "$root/project/spectre/results/diff_pair_gm_results.tar.gz" -C "$out" .
