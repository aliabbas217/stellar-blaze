#!/usr/bin/env bash
# Rebuild the numbers ledger, render every submission template, lint templates and rendered text.
# Usage: bash build_all.sh [EVAL_DIR]   (default: the integration worktree's 2026 result files)
#   SKIP_LEDGER_REBUILD=1 bash build_all.sh   keeps the existing numbers.json (no read of the 2026 result files)
# Templates render and lint against numbers-extended.json (numbers.json plus the development slots) when it exists.
set -euo pipefail
cd "$(dirname "$0")"
EVAL_DIR="${1:-/d/dev/stellar-blaze-int/artifacts/eval/2026}"
SUB=..
if [ "${SKIP_LEDGER_REBUILD:-0}" != "1" ]; then
  python3 -I build_numbers.py --eval-dir "$EVAL_DIR" --out "$SUB"
fi
LEDGER="$SUB/numbers.json"
if [ -f "$SUB/numbers-extended.json" ]; then
  python3 -I check_ledger_extension.py "$SUB/numbers.json" "$SUB/numbers-extended.json"
  LEDGER="$SUB/numbers-extended.json"
fi
templates=("$SUB"/*.tpl.md)
for t in "${templates[@]}"; do
  out="${t%.tpl.md}.md"
  python3 -I render.py --ledger "$LEDGER" "$t" "$out"
done
python3 -I lint_claims.py --templates --ledger "$LEDGER" --allow lint_allow.txt "${templates[@]}"
rendered=()
for t in "${templates[@]}"; do rendered+=("${t%.tpl.md}.md"); done
python3 -I lint_claims.py --ledger "$LEDGER" --allow lint_allow.txt "${rendered[@]}"
python3 -I make_video_description.py "$SUB"
python3 -I lint_claims.py --ledger "$LEDGER" --allow lint_allow.txt "$SUB/video-description.md"
python3 -I check_budget.py "$SUB"
