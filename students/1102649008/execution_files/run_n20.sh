#!/usr/bin/env bash
# Reduced run (20 cases per category, 4 conditions) that fits one day of free-tier quota.
# Waits until 08:05 UTC (free quota resets at midnight Pacific), retries every 10 min until
# every condition has 140 cases or 12:00 UTC, then writes the report.
#   tmux new -s n20 'bash execution_files/run_n20.sh 2>&1 | tee -a run_n20.log; exec bash'

set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/src" || exit 1
source .venv/bin/activate

CONDITIONS=(none cot template template_reval)
EXPECTED=140
OUT=results_n20
START=$(date -u -d "today 08:05" +%s)
DEADLINE=$(date -u -d "today 12:00" +%s)
log() { echo "- $(date -u '+%F %T') UTC $*"; }

count_done() {
  [ -f "$OUT/$1.jsonl" ] || { echo 0; return; }
  python -c "import json,sys;print(len({json.loads(l)['id'] for l in open(sys.argv[1]) if l.strip()}))" "$OUT/$1.jsonl"
}

now=$(date -u +%s)
if [ "$now" -lt "$START" ]; then
  log "waiting until 08:05 UTC ($(( (START - now) / 60 )) min)"
  sleep $(( START - now ))
fi

while true; do
  log "run_eval start"
  python -m gst.run_eval --backend adk --subset-file data/subset_n20.json --n 20 \
    --conditions "${CONDITIONS[@]}" --rpm 12 --out "$OUT"
  missing=0
  for c in "${CONDITIONS[@]}"; do
    d=$(count_done "$c"); log "   $c: $d/$EXPECTED"
    [ "$d" -lt "$EXPECTED" ] && missing=1
  done
  [ "$missing" -eq 0 ] && { log "complete"; break; }
  [ "$(date -u +%s)" -ge "$DEADLINE" ] && { log "12:00 UTC reached, some cases still missing"; break; }
  log "incomplete, retry in 10 min"; sleep 600
done

python -m gst.report --results "$OUT" && log "report written to src/$OUT/summary.md"
log "DONE"
