#!/bin/bash
# usage: test_gpu_guard.sh <scratch-dir>
# Self-test of gpu_guard.sh with a faked memory reading. Takes about 8 s. Uses no GPU.
HERE="$(cd "$(dirname "$0")" && pwd)"
T="${1:?scratch dir}/guard-test-$$"; mkdir -p "$T"
fail=0
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: expected '$3', got '$2'"; fail=1; fi; }
export GPU_GUARD_READING="$T/reading"

# 1. Under the limit: the command's own exit code comes back and the peak is reported.
echo 1200 > "$T/reading"
out=$(bash "$HERE/gpu_guard.sh" 6000 "$T/log1" -- bash -c 'sleep 2; exit 7'); code=$?
check "exit code passes through" "$code" 7
check "peak reported" "$(echo "$out" | tail -n 1)" "PEAK 1200"

# 2. Memory passes the limit mid-run: the command is stopped within about a second, exit 99.
echo 1200 > "$T/reading"
( sleep 2; echo 6400 > "$T/reading" ) &
start=$SECONDS
out=$(bash "$HERE/gpu_guard.sh" 6000 "$T/log2" -- sleep 60); code=$?
check "exit code when the guard stops it" "$code" 99
check "peak is the reading that tripped it" "$(echo "$out" | tail -n 1)" "PEAK 6400"
[ $((SECONDS-start)) -le 5 ] && echo "ok   stopped after $((SECONDS-start)) s, not 60" || { echo "FAIL took $((SECONDS-start)) s"; fail=1; }

# 3. Already above the limit: it never starts the command.
echo 7000 > "$T/reading"
out=$(bash "$HERE/gpu_guard.sh" 6000 "$T/log3" -- bash -c "echo ran > '$T/ran'"); code=$?
check "refuses to start above the limit" "$code" 99
[ ! -f "$T/ran" ] && echo "ok   command was not run" || { echo "FAIL command ran"; fail=1; }

# 4. Unreadable memory: it does not start.
echo "N/A" > "$T/reading"
bash "$HERE/gpu_guard.sh" 6000 "$T/log4" -- true > /dev/null; check "refuses to start without a reading" "$?" 98
[ $fail = 0 ] && echo "ALL PASS" || echo "FAILURES"
exit $fail
