#!/bin/bash
# usage: launch_claude.sh <run-dir> <worktree> [model] [--resume <session-id>] [message...]
#
# Starts a headless Claude Code builder on <run-dir>/brief.md, detached, with the run folder
# protocol the orchestration tools read: progress.txt, codex.log, pid. Wait for it with
# wait_event.sh <run-dir>. <run-dir> is a POSIX path such as /c/dev/art-data/studio-lean/runs/x.
#
# With --resume the same session continues (it keeps its context) and gets the message instead
# of the brief pointer; the log is appended.
R="$1"; WT="$2"; shift 2
MODEL="claude-opus-5-6"; RESUME=""
case "$1" in claude-*) MODEL="$1"; shift;; esac
if [ "$1" = "--resume" ]; then RESUME="$2"; shift 2; fi
[ -f "$R/brief.md" ] || { echo "no brief at $R/brief.md"; exit 2; }
RW=$(cygpath -w "$R")
MSG="${*:-Read and follow the brief at $RW\\brief.md. You are a headless builder: nobody answers questions in this session, the run folder files are your only channel.}"
cd "$WT" || exit 1
touch "$R/progress.txt"
if [ -n "$RESUME" ]; then
  MSYS_NO_PATHCONV=1 nohup claude -p --model "$MODEL" --permission-mode bypassPermissions --resume "$RESUME" "$MSG" < /dev/null >> "$R/codex.log" 2>&1 &
else
  MSYS_NO_PATHCONV=1 nohup claude -p --model "$MODEL" --permission-mode bypassPermissions "$MSG" < /dev/null > "$R/codex.log" 2>&1 &
fi
echo $! > "$R/pid"
echo "launched $(basename "$R") on $MODEL pid $(cat "$R/pid")"
