"""Run a GPU render under a graphics-memory limit. This laptop has crashed three times at its 8 GB ceiling.

The whole machine's used graphics memory is read twice a second. The command is not started when no reading
is available or the limit is already passed, and its process tree is stopped as soon as a reading passes the
limit. The limit is never raised to make a render fit: a render that trips it belongs on the CPU.

Every half minute the card's temperature, load and power draw go into the log, with the driver's own headroom
to its thermal limit. A render that sits at that limit for two minutes is stopped as well. The job resumes from
its cache, so a stop costs only the view in progress.
"""
import subprocess
import time

LIMIT_MIB = 6000
LOST = 10      # consecutive failed memory readings, about five seconds, before the render is stopped
EVERY = 30     # seconds between temperature, load and power readings
HOT = 4        # consecutive readings with no thermal headroom, about two minutes, before the render is stopped


def query(fields):
    done = subprocess.run(["nvidia-smi", "--query-gpu=" + fields, "--format=csv,noheader,nounits"],
                          capture_output=True, text=True, timeout=10, check=True)
    return [line.split(", ") for line in done.stdout.strip().splitlines()]


def reading():
    """Used graphics memory in MiB, the largest across the cards nvidia-smi lists."""
    return max(int(row[0]) for row in query("memory.used"))


def vitals():
    """Temperature in C, the driver's headroom to its thermal limit in C, load in percent and power in W.
    None for the whole reading or for a value this card does not report."""
    def number(text):
        try:
            return float(text)
        except ValueError:
            return None
    try:
        temp, headroom, load, watts = (number(value) for value in
                                       query("temperature.gpu,temperature.gpu.tlimit,utilization.gpu,power.draw")[0])
    except Exception:
        return None
    return dict(tempC=temp, headroomC=headroom, loadPercent=load, watts=watts)


def stop_tree(proc):
    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
    proc.kill()


def run_guarded(command, log, limit=LIMIT_MIB, read=reading, poll=0.5, start=subprocess.Popen, stop=stop_tree,
                health=vitals, every=EVERY):
    """Run command to its end and return dict(peakMiB, maxTempC, minHeadroomC). Raise when the guard refuses
    or stops it."""
    try:
        peak = read()
    except Exception as exc:
        raise RuntimeError(f"No graphics memory reading, so the GPU render was not started: {exc}") from exc
    if peak > limit:
        raise RuntimeError(f"Graphics memory already holds {peak} MiB, above the {limit} MiB limit. Not started.")
    proc, missed, hot, checked = start(command), 0, 0, time.monotonic()
    temps, rooms = [], []
    stamp = lambda: time.strftime("%H:%M:%S")
    try:
        with open(log, "a", encoding="utf-8") as lines:
            lines.write(f"{stamp()} start {peak} limit {limit}\n")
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
                    lines.write(f"{stamp()} {used}\n")
                    lines.flush()
                if used > limit:
                    stop(proc)
                    lines.write(f"{stamp()} stopped at {used}\n")
                    raise RuntimeError(f"Graphics memory reached {used} MiB, above the {limit} MiB limit. "
                                       "Render stopped. Do not raise the limit; render this product on the CPU.")
                if time.monotonic() - checked >= every:
                    checked, state = time.monotonic(), health()
                    if state:
                        lines.write(f"{stamp()} memory {used} temp {state['tempC']} headroom {state['headroomC']} "
                                    f"load {state['loadPercent']} watts {state['watts']}\n")
                        lines.flush()
                        if state["tempC"] is not None:
                            temps.append(state["tempC"])
                        if state["headroomC"] is not None:
                            rooms.append(state["headroomC"])
                            hot = hot + 1 if state["headroomC"] <= 0 else 0
                            if hot >= HOT:
                                stop(proc)
                                lines.write(f"{stamp()} stopped at the thermal limit\n")
                                raise RuntimeError("The GPU sat at its thermal limit for about two minutes. Render "
                                                   "stopped; let it cool and start the job again to resume.")
            lines.write(f"{stamp()} end peak {peak}\n")
    finally:
        if proc.poll() is None:
            stop(proc)
    if proc.returncode:
        raise subprocess.CalledProcessError(proc.returncode, command)
    return dict(peakMiB=peak, maxTempC=max(temps, default=None), minHeadroomC=min(rooms, default=None))
