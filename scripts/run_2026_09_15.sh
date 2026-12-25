#!/bin/zsh
# The 2026-09-15 "daily work" run: five contestants over all 50 tasks, sharded workers
# sharing results/scores.sqlite (busy_timeout 60 s). Transcripts land in
# results/transcripts-<date>-<model>-shardIofK.jsonl (gitignored, back up with backup.sh).
# Usage: scripts/run_2026_09_15.sh [date]
cd "$(dirname "$0")/.."
# Optional machine env file providing DEEPSEEK_API_KEY; source before `set -u`
# so key resolvers that reference unset variables do not abort early.
# Never export ANTHROPIC_API_KEY here: the CLI judge must stay on the Claude subscription.
if [ -n "${ECON_EVAL_ENV_FILE:-}" ] && [ -f "$ECON_EVAL_ENV_FILE" ]; then
  source "$ECON_EVAL_ENV_FILE" >/dev/null 2>&1 || true
fi
export DEEPSEEK_API_KEY   # ensure child shards inherit if assigned without export
unset ANTHROPIC_API_KEY
set -u
[ -n "${DEEPSEEK_API_KEY:-}" ] || echo "WARN: DEEPSEEK_API_KEY unset; deepseek-flash shards will fail"
DATE=${1:-2026-09-15}
LOG="results/logs-$DATE"
mkdir -p "$LOG"
for m in fable astra gemini-3.8-flash muse; do
  for i in 0 1 2; do
    uv run python -m econ_eval --date "$DATE" eval --models "$m" --shard "$i/3" > "$LOG/$m-$i.log" 2>&1 &
  done
done
for i in 0 1; do
  uv run python -m econ_eval --date "$DATE" eval --models deepseek-flash --shard "$i/2" > "$LOG/deepseek-flash-$i.log" 2>&1 &
done
wait
echo "all shards done $(date '+%F %H:%M')"
tail -n 1 "$LOG"/*.log
