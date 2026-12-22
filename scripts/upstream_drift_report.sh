#!/usr/bin/env bash
# Print a Markdown report on how far this fork is from upstream.
#   scripts/upstream_drift_report.sh <akashic-agent checkout> <akashic-plugins checkout>
# Upstream files are parsed, never executed. The core checkout needs full history.
set -euo pipefail

core=$1
extra=$2
root=$(cd "$(dirname "$0")/.." && pwd)
pin=$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["commit"])' "$root/third_party/UPSTREAM.json")

echo "## Upstream drift"
echo
echo "| | |"
echo "| --- | --- |"
echo "| Pinned commit | \`${pin:0:8}\` ($(git -C "$core" show -s --format=%cs "$pin")) |"
echo "| Upstream HEAD | \`$(git -C "$core" rev-parse --short=8 HEAD)\` ($(git -C "$core" show -s --format=%cs HEAD)) |"
echo "| Commits behind | $(git -C "$core" rev-list --count "$pin..HEAD") |"
echo
echo "### Model-callable tools"
echo
echo '```text'
python3 -I "$root/scripts/diff_upstream_tools.py" "$core" "$extra"
echo '```'
echo
echo "### Patch records"
echo
echo '```text'
# Exits non-zero when a digest is stale; CI already fails on that, so report it here.
python3 -I "$root/scripts/regenerate_upstream_patch.py" "$core" --check 2>&1 || true
echo '```'
