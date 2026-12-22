#!/bin/bash
# usage: wait_event.sh <run-dir> [--after N] [--events REGEX] [--stall-min M] [--max-min M] [--poll S]
#
# Blocks until a builder run needs the orchestrator, prints one short block and exits.
# Start it as ONE background command per wait. It replaces a streaming monitor: progress lines
# that need no decision (FOUND, PREVIEW, PASS, COST and the rest) never wake the orchestrator.
#
# It only reads. It keeps no offset file in the run folder, so two waiters cannot steal each
# other's lines (the 2026-12-11 orphan fault). The caller carries the position: the last output
# line is "NEXT --after <n>", and the next wait passes that value.
#
# Run folder protocol (same as launch.sh and launch-claude.sh): progress.txt, codex.log, pid.
#
# Exit codes: 0 decision event, 3 builder log shows a usage or rate limit, 4 builder exited,
#             5 stall (no file in the run folder changed for --stall-min), 6 --max-min reached.

R="$1"; shift || { echo "usage: wait_event.sh <run-dir> [--after N] [--events REGEX] [--stall-min M] [--max-min M] [--poll S]"; exit 2; }
AFTER=""; EVENTS='^(WAITING|BLOCKED|DONE)'; STALL=45; MAXMIN=0; POLL=15
while [ $# -gt 0 ]; do
  case "$1" in
    --after) AFTER="$2"; shift 2;;
    --events) EVENTS="$2"; shift 2;;
    --stall-min) STALL="$2"; shift 2;;
    --max-min) MAXMIN="$2"; shift 2;;
    --poll) POLL="$2"; shift 2;;
    *) echo "unknown option $1"; exit 2;;
  esac
done
[ -d "$R" ] || { echo "no run folder $R"; exit 2; }
P="$R/progress.txt"; L="$R/codex.log"
count() { [ -f "$P" ] && wc -l < "$P" | tr -d ' ' || echo 0; }
[ -n "$AFTER" ] || AFTER=$(count)
LOGOFF=$([ -f "$L" ] && wc -c < "$L" | tr -d ' ' || echo 0)
LIMITS='usage limit|rate limit reached|rate_limit_exceeded|insufficient_quota|stream disconnected|unexpected status [45]|hit your usage|try again at [0-9]'

finish() { echo "NEXT --after $(count)"; exit "$1"; }

while true; do
  n=$(count)
  if [ "$n" -gt "$AFTER" ]; then
    new=$(sed -n "$((AFTER+1)),${n}p" "$P" | tr -d '\r')
    hits=$(printf '%s\n' "$new" | grep -E "$EVENTS")
    if [ -n "$hits" ]; then
      printf '%s\n' "$hits" | tail -n 5 | cut -c1-400 | sed 's/^/EVENT /'
      quiet=$(printf '%s\n' "$new" | grep -v -E "$EVENTS" | grep -c .)
      echo "QUIET $quiet other progress lines since line $AFTER (read them with run_status.sh only if the event needs them)"
      finish 0
    fi
  fi
  if [ -f "$L" ]; then
    s=$(wc -c < "$L" | tr -d ' ')
    if [ "$s" -gt "$LOGOFF" ]; then
      bad=$(tail -c +$((LOGOFF+1)) "$L" | tr -d '\r' | grep -E -i "$LIMITS" | head -n 2 | cut -c1-300)
      LOGOFF=$s
      if [ -n "$bad" ]; then printf '%s\n' "$bad" | sed 's/^/LIMIT /'; finish 3; fi
    fi
  fi
  if [ -f "$R/pid" ] && ! kill -0 "$(cat "$R/pid")" 2>/dev/null; then
    echo "EXITED builder process $(cat "$R/pid") is gone"
    tail -n 3 "$P" 2>/dev/null | tr -d '\r' | cut -c1-300 | sed 's/^/LAST /'
    finish 4
  fi
  if [ "$STALL" -gt 0 ] && [ -z "$(find "$R" -maxdepth 2 -type f -mmin "-$STALL" 2>/dev/null | head -n 1)" ]; then
    echo "STALL no file in the run folder changed for $STALL minutes"
    tail -n 2 "$P" 2>/dev/null | tr -d '\r' | cut -c1-300 | sed 's/^/LAST /'
    finish 5
  fi
  if [ "$MAXMIN" -gt 0 ] && [ "$SECONDS" -ge $((MAXMIN*60)) ]; then
    echo "REARM waited $MAXMIN minutes with no event"
    finish 6
  fi
  sleep "$POLL"
done
