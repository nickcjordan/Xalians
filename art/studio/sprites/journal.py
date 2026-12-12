"""Finish each timing line before publishing its corresponding PNG."""
import json
import os


def records(path):
    with path.open("rb") as log:
        for line in log:
            if line.endswith(b"\n"):
                yield json.loads(line)


def recover(path):
    if path.exists():
        with path.open("r+b") as log:
            data = log.read()
            if not data.endswith(b"\n"):
                log.truncate(data.rfind(b"\n") + 1)


def publish(folder, row, target):
    with (folder / "times.jsonl").open("ab") as log:
        log.write((json.dumps(row) + "\n").encode())
        log.flush()
        os.fsync(log.fileno())
    target.with_suffix(".part.png").replace(target)
    print("SPRITE", json.dumps(row), flush=True)


def control_state(path):
    control = json.loads(path.read_text("utf-8-sig"))
    if control.get("stop"):
        return 0
    threads = control["threads"]
    if type(threads) is not int or not 1 <= threads <= 24:
        raise ValueError("Set threads to an integer between 1 and 24")
    return None if control.get("pause") else threads

