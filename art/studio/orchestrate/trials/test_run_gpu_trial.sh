#!/bin/bash
# usage: test_run_gpu_trial.sh <scratch-dir>    Checks the step gates with a stub. No Blender, no GPU.
HERE=$(cd "$(dirname "$0")" && pwd -W)
D="$(cygpath -m "$1")/gates"; fail=0
[ -e "$D" ] && { echo "$D already exists"; exit 2; }
mkdir -p "$D"; READ="$D/reading"; echo 0 > "$D/code"
cat > "$D/stub.sh" <<STUB
sleep 2
exit \$(cat "$D/code")
STUB
new() { mkdir -p "$D/$1"; : > "$D/$1/scene-copy.blend"; }
step() { GPU_TRIAL_STUB="bash $D/stub.sh" GPU_GUARD_READING="$READ" bash "$HERE/run_gpu_trial.sh" "$D/$1" "$2" > /dev/null 2>&1; }
check() {
  local last; last=$(tail -n 1 "$D/$2/progress.txt")
  if echo "$last" | grep -q "$3"; then echo "ok   $1"; else echo "FAIL $1: $last"; fail=1; fi
}
new a; step a S2; check "S2 refuses without S1" a "BLOCKED S2 needs a passed S1"
echo 2500 > "$READ"; step a S1; check "S1 passes and records its peak" a "PASS S1 .* peak 2500 MiB"
step a S1; check "a step never runs twice" a "BLOCKED S1 already"
echo 5500 > "$READ"; step a S2; check "S2 passes under 6000" a "PASS S2 .* peak 5500"
step a S3; check "S3 refuses after S2 above 5000" a "BLOCKED S3 not started: S2 peaked at 5500"
new b; echo 3500 > "$READ"; step b S1; step b S2; check "S2 refuses after S1 above 3000" b "BLOCKED S2 not started: S1 peaked at 3500"
new c; echo 100 > "$READ"; ( sleep 1; echo 4500 > "$READ" ) & step c S1; check "a guard stop is reported" c "BLOCKED guard S1 exit 99.*PEAK 4500"
new d; echo "" > "$READ"; step d S1; check "a missing reading is reported" d "BLOCKED guard S1 exit 98"
new e; echo 100 > "$READ"; echo 1 > "$D/code"; step e S1; check "a failed render is reported" e "BLOCKED S1 failed with exit 1"
[ $fail = 0 ] && echo "ALL PASS"
exit $fail
