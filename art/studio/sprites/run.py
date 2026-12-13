"""Studio Blender entry point with a strict exit code and optional Cycles counters."""
import argparse
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import runner


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", default="sprites1")
    parser.add_argument("--limit", type=int, choices=range(1, 25))
    parser.add_argument("--timing", action="store_true")
    parser.add_argument("script", choices=["assemble", "extend", "measure", "sweep", "crossing_trial", "render"])
    parser.add_argument("rest", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    flags = ["--factory-startup"]
    if args.limit:
        flags.extend(["--threads", str(args.limit)])
    if args.timing:
        flags.extend(["--debug-cycles", "--log", "render,cycles*", "--log-level", "debug"])
    flags.extend(["--python-exit-code", "1", "--python", str(HERE / (args.script + ".py")), "--", *args.rest])
    if args.timing:
        flags.append("--cycles-print-stats")
    log = runner.load_config()["work"] / "logs" / (args.log + ".log")
    runner.run_blender(flags, log)
    print("Finished", log)


if __name__ == "__main__":
    main()
