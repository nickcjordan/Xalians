"""Run a GPU render under a graphics-memory limit. This laptop has crashed three times at its 8 GB ceiling.

The whole machine's used graphics memory is read twice a second. The command is not started when no reading
is available or the limit is already passed, and its process tree is stopped as soon as a reading passes the
limit. The limit is never raised to make a render fit: a render that trips it belongs on the CPU.
"""
import subprocess
import time

LIMIT_MIB = 6000
LOST = 10      # consecutive failed readings, about five seconds, before the render is stopped


def reading():
    """Used graphics memory in MiB, the largest across the cards nvidia-smi lists."""
    done = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                          capture_output=True, text=True, timeout=10, check=True)
    return max(int(value) for value in done.stdout.split())


def stop_tree(proc):
    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    proc.kill()


def run_guarded(command, log, limit=LIMIT_MIB, read=reading, poll=0.5, start=subprocess.Popen, stop=stop_tree):
    """Run command to its end and return the peak reading. Raise when the guard refuses or stops it."""
    try:
        peak = read()
    except Exception as exc:
        raise RuntimeError(f"No graphics memory reading, so the GPU render was not started: {exc}") from exc
    if peak > limit:
        raise RuntimeError(f"Graphics memory already holds {peak} MiB, above the {limit} MiB limit. Not started.")
    proc, missed = start(command), 0
    try:
        with open(log, "a", encoding="utf-8") as lines:
            lines.write(f"{time.strftime('%H:%M:%S')} start {peak} limit {limit}\n")
            while proc.poll() is None:
                time.sleep(poll)
                try:
                    used, missed = read(), 0
                except Exception as exc:
                    missed += 1
                    if missed >= LOST:
                        stop(proc)
                        raise RuntimeError(f"Lost the graphics memory reading, render stopped: {exc}") from exc
                    continue
                if used > peak:
                    peak = used
                    lines.write(f"{time.strftime('%H:%M:%S')} {used}\n")
                    lines.flush()
                if used > limit:
                    stop(proc)
                    lines.write(f"{time.strftime('%H:%M:%S')} stopped at {used}\n")
                    raise RuntimeError(f"Graphics memory reached {used} MiB, above the {limit} MiB limit. "
                                       "Render stopped. Do not raise the limit; render this product on the CPU.")
            lines.write(f"{time.strftime('%H:%M:%S')} end peak {peak}\n")
    finally:
        if proc.poll() is None:
            stop(proc)
    if proc.returncode:
        raise subprocess.CalledProcessError(proc.returncode, command)
    return peak
