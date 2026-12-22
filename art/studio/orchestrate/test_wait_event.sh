#!/bin/bash
# usage: test_wait_event.sh <scratch-dir>
# Self-test of wait_event.sh and run_status.sh on a simulated run folder. Takes about 15 s.
# It creates <scratch-dir>/run-test-<pid> and leaves it there.
HERE="$(cd "$(dirname "$0")" && pwd)"
T="${1:?scratch dir}/run-test-$$"; mkdir -p "$T"
fail=0
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: expected '$3', got '$2'"; fail=1; fi; }

printf 'STARTED\nFOUND old line\nWAITING old\n' > "$T/progress.txt"; : > "$T/codex.log"
sleep 120 & BUILDER=$!; echo $BUILDER > "$T/pid"

# 1. Informational lines do not fire. A WAITING line does, and old lines are not replayed.
( sleep 2; printf 'FOUND info\nPASS 100/968\n' >> "$T/progress.txt"; sleep 3; printf 'PREVIEW x.jpg\nWAITING E2 board ready\n' >> "$T/progress.txt" ) &
start=$SECONDS; out=$(bash "$HERE/wait_event.sh" "$T" --poll 1); code=$?
check "exit code on a decision event" "$code" 0
check "event line" "$(echo "$out" | head -n 1)" "EVENT WAITING E2 board ready"
check "old WAITING not replayed" "$(echo "$out" | grep -c '^EVENT')" 1
check "quiet lines counted" "$(echo "$out" | grep -c '^QUIET 3 ')" 1
check "position for the next wait" "$(echo "$out" | tail -n 1)" "NEXT --after 7"
[ $((SECONDS-start)) -ge 4 ] && echo "ok   waited through the informational lines" || { echo "FAIL fired early"; fail=1; }

# 2. --after carries the position. A usage limit in the builder log ends the wait with code 3.
( sleep 2; echo "ERROR: You have hit your usage limit" >> "$T/codex.log" ) &
out=$(bash "$HERE/wait_event.sh" "$T" --after 7 --poll 1); code=$?
check "exit code on a limit" "$code" 3
check "limit line" "$(echo "$out" | grep -c '^LIMIT ')" 1

# 3. No event and no exit: it keeps waiting until --max-min, with code 6.
out=$(bash "$HERE/wait_event.sh" "$T" --poll 1 --max-min 0 --stall-min 0 & W=$!; sleep 3; kill -0 $W 2>/dev/null && echo alive; kill $W 2>/dev/null)
check "still waiting with nothing to report" "$out" "alive"

# 4. Builder exit ends the wait with code 4.
( sleep 2; kill $BUILDER ) 2>/dev/null &
out=$(bash "$HERE/wait_event.sh" "$T" --poll 1); code=$?
check "exit code when the builder is gone" "$code" 4

# 5. Status is short.
lines=$(bash "$HERE/run_status.sh" "$T" | wc -l | tr -d ' ')
[ "$lines" -le 7 ] && echo "ok   status is $lines lines" || { echo "FAIL status is $lines lines"; fail=1; }
bash "$HERE/run_status.sh" "$T" | sed 's/^/     /'
[ $fail = 0 ] && echo "ALL PASS" || echo "FAILURES"
exit $fail
