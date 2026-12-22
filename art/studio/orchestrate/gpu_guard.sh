#!/bin/bash
# usage: gpu_guard.sh <limit-mib> <log-file> -- <command...>
#
# Runs a command and watches GPU memory twice a second. If the GPU's used memory passes the
# limit, it stops the command's whole process tree and exits 99. This laptop crashed three
# times at the 8 GB ceiling in 2026, so nothing renders on the GPU outside this guard.
#
# Prints "PEAK <mib>" at the end either way. The log gets one "HH:MM:SS <mib>" line per poll.
# Exit code: the command's own, or 99 when the guard stopped it, or 98 when nvidia-smi fails.
LIMIT="$1"; LOG="$2"
[ "$3" = "--" ] || { echo "usage: gpu_guard.sh <limit-mib> <log-file> -- <command...>"; exit 2; }
shift 3
# GPU_GUARD_READING names a file to read the value from instead (self-test only).
used() { if [ -n "$GPU_GUARD_READING" ]; then tr -d " \r\n" < "$GPU_GUARD_READING"; return; fi; nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits 2>/dev/null | head -n 1 | tr -d ' \r'; }
start=$(used)
case "$start" in ''|*[!0-9]*) echo "GUARD cannot read GPU memory, not starting"; exit 98;; esac
echo "GUARD limit $LIMIT MiB, GPU holds $start MiB before the start"
if [ "$start" -gt "$LIMIT" ]; then echo "GUARD GPU already above the limit, not starting"; exit 99; fi
: > "$LOG"
"$@" &
PID=$!
peak=$start
stop_tree() {
  local w; w=$(cat "/proc/$PID/winpid" 2>/dev/null)
  # MSYS_NO_PATHCONV keeps /PID literal whether or not the caller set it (found by the gpu1 builder).
  if [ -n "$w" ]; then MSYS_NO_PATHCONV=1 taskkill /PID "$w" /T /F > /dev/null 2>&1; fi
  kill "$PID" 2>/dev/null
}
while kill -0 "$PID" 2>/dev/null; do
  u=$(used)
  case "$u" in ''|*[!0-9]*) stop_tree; echo "GUARD lost GPU memory readings, command stopped"; echo "PEAK $peak"; exit 98;; esac
  [ "$u" -gt "$peak" ] && peak=$u
  echo "$(date +%H:%M:%S) $u" >> "$LOG"
  if [ "$u" -gt "$LIMIT" ]; then
    stop_tree
    echo "GUARD stopped the command at $u MiB (limit $LIMIT)"; echo "PEAK $peak"; exit 99
  fi
  sleep 0.5
done
wait "$PID"; code=$?
echo "PEAK $peak"
exit $code
