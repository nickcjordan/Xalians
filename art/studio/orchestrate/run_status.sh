#!/bin/bash
# usage: run_status.sh <run-dir> [--tail N]
#
# The state of a builder run in at most seven short lines. Use it instead of tailing
# progress.txt or a log: a tail puts hundreds of tokens of old lines into the orchestrator's
# context on every look, and the context is re-read on every later turn.
R="$1"; N=0
[ "$2" = "--tail" ] && N="$3"
[ -d "$R" ] || { echo "no run folder $R"; exit 2; }
P="$R/progress.txt"
if [ -f "$R/pid" ] && kill -0 "$(cat "$R/pid")" 2>/dev/null; then echo "BUILDER running (pid $(cat "$R/pid"))"; else echo "BUILDER not running"; fi
if [ -f "$P" ]; then
  echo "LINES $(wc -l < "$P" | tr -d ' ')"
  d=$(grep -n -E '^(WAITING|BLOCKED|DONE)' "$P" | tail -n 1 | tr -d '\r' | cut -c1-240)
  echo "DECISION ${d:-none yet}"
  echo "LATEST $(tail -n 1 "$P" | tr -d '\r' | cut -c1-240)"
fi
if [ -f "$R/orchestrator-note.md" ]; then
  echo "ANSWERED $(grep -E '^(REVIEWED|ACCEPT|GO|STOP)' "$R/orchestrator-note.md" | tail -n 1 | tr -d '\r' | cut -c1-120)"
fi
newest=$(find "$R" -maxdepth 2 -type f -printf '%T@ %f\n' 2>/dev/null | sort -n | tail -n 1)
if [ -n "$newest" ]; then
  age=$(( ($(date +%s) - ${newest%%.*}) / 60 ))
  echo "CHANGED $age min ago (${newest#* })"
fi
[ "$N" -gt 0 ] && [ -f "$P" ] && tail -n "$N" "$P" | tr -d '\r' | cut -c1-240 | sed 's/^/  /'
exit 0
