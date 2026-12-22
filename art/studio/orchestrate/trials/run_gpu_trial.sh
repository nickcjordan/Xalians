#!/bin/bash
# usage: run_gpu_trial.sh <run-folder> prepare|S1|S2|S3|compare
#
# The GPU trial's phase 2, one step per call. Every Blender step runs through gpu_guard.sh and the slot-locked
# runner. A step refuses to start unless the step before it passed under its limit. Outcomes go to
# <run-folder>/progress.txt as PASS or BLOCKED lines. Never raises a limit and never retries.
#
# Self-test only: GPU_TRIAL_STUB names a command to run instead of the Blender step (see test_run_gpu_trial.sh).
RUN="$1"; STEP="$2"
[ -d "$RUN" ] && [ -n "$STEP" ] || { echo "usage: run_gpu_trial.sh <run-folder> prepare|S1|S2|S3|N1|N2|compare"; exit 2; }
# With this set, Git Bash passes the guard's "taskkill //PID" on unconverted and taskkill rejects it.
unset MSYS_NO_PATHCONV MSYS2_ARG_CONV_EXCL
RUN=$(cygpath -m "$RUN")
HERE=$(cd "$(dirname "$0")" && pwd -W)
RUN_E=C:/dev/art-data/studio/blockout/hypnopet/sprites/v1/run-e
SPRITES=C:/dev/src/xalians-studio-sprites3/art/studio/sprites
LOCKS=C:/dev/art-data/pipeline/locks
SCENE_SHA=ba3a7e939d2b0ba62be43509a648105e6400ebf710f8503f396b0d4095c407d4
# Compiled GPU kernels go in the run folder, so the user's caches stay untouched and the first load is a cold one.
export OPTIX_CACHE_PATH="$RUN/kernel-cache" CUDA_CACHE_PATH="$RUN/kernel-cache" PYTHONDONTWRITEBYTECODE=1

say() { echo "$1"; echo "$1" | cut -c1-299 >> "$RUN/progress.txt"; }
blocked() { say "BLOCKED $1"; exit 1; }
peak_of() { cat "$RUN/$1/peak" 2>/dev/null; }
require() {   # <step> <highest peak in MiB that still allows the next step>
  local peak; peak=$(peak_of "$1")
  [ -n "$peak" ] || blocked "$STEP needs a passed $1"
  [ "$peak" -le "$2" ] || blocked "$STEP not started: $1 peaked at $peak MiB, above $2"
}

guarded() {   # <limit-mib> <views file> <percent> [device] [layer]
  local limit="$1" views="$2" percent="$3" device="${4:-OPTIX}" layer="${5:-1}" out="$RUN/$STEP" start code peak said
  [ -e "$out" ] && blocked "$STEP already has output in $out; not running it twice"
  if [ -z "$GPU_TRIAL_STUB" ]; then
    [ -z "$GPU_GUARD_READING" ] || blocked "GPU_GUARD_READING is set, the guard would not read the GPU"
    # The runner would start beside another job at low priority, which spoils the timings and may share the GPU.
    if ls "$LOCKS"/blender/*.json > /dev/null 2>&1 || ls "$LOCKS"/gpu/*.json > /dev/null 2>&1; then
      blocked "$STEP not started: another job holds the shared Blender or GPU slot"
    fi
  fi
  mkdir -p "$out" "$RUN/kernel-cache"
  start=$(date +%s)
  bash "$HERE/../gpu_guard.sh" "$limit" "$out/gpu-memory.log" -- \
    ${GPU_TRIAL_STUB:-python -B $HERE/trial_blender.py} run --log "$out/blender.log" --out "$out/frames" -- \
    --scene "$RUN/scene-copy.blend" --run-e "$RUN_E" --sprites "$SPRITES" --views "$RUN/$views" \
    --percent "$percent" --device "$device" --layer "$layer" > "$out/guard.txt" 2>&1
  code=$?
  cat "$out/guard.txt"
  said=$(grep GUARD "$out/guard.txt" | tail -n 1 | tr -d '\r')
  peak=$(sed -n 's/^PEAK //p' "$out/guard.txt" | tail -n 1 | tr -d '\r')
  if [ $code -eq 99 ] || [ $code -eq 98 ]; then blocked "guard $STEP exit $code: $said, PEAK ${peak:-none}"; fi
  [ $code -eq 0 ] || blocked "$STEP failed with exit $code, peak ${peak:-none} MiB; see $out/guard.txt"
  echo "$peak" > "$out/peak"
  say "PASS $STEP $(( $(date +%s) - start )) s, peak $peak MiB (limit $limit)"
}

case "$STEP" in
  prepare)
    [ -e "$RUN/scene-copy.blend" ] || cp "$RUN_E/scene.blend" "$RUN/scene-copy.blend" || blocked "scene copy failed"
    [ "$(sha256sum < "$RUN/scene-copy.blend" | cut -d' ' -f1)" = "$SCENE_SHA" ] || blocked "scene copy hash differs from run E"
    python -B "$HERE/trial_blender.py" views --run-e "$RUN_E" --out "$RUN" || blocked "views list failed"
    say "PASS prepare: scene copy matches run E, 26 views listed";;
  S1) [ -e "$RUN/scene-copy.blend" ] || blocked "S1 needs prepare"; guarded 4000 views-one.json 25;;
  S2) require S1 3000; guarded 6000 views-one.json 100;;
  S3) require S1 3000; require S2 5000; guarded 6000 views-all.json 100;;
  # Noise floor: the same view with run E's second seed, once per device, to tell noise from a device difference.
  N1) require S3 5000; guarded 6000 views-one.json 100 OPTIX 2;;
  N2) require S3 5000; guarded 6000 views-one.json 100 CPU 2;;
  compare)
    [ -n "$(peak_of S3)" ] || blocked "compare needs a passed S3"
    python -B "$HERE/compare.py" --gpu "$RUN/S3/frames" --run-e "$RUN_E" --sprites "$SPRITES" \
      --views "$RUN/views-all.json" --out "$RUN/compare" || blocked "compare failed"
    say "PASS compare: board and tables in compare/";;
  *) echo "unknown step $STEP"; exit 2;;
esac
