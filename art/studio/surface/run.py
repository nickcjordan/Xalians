"""Launch the surface applicator with studio slot locking and strict exit status."""

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import runner

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timing", action="store_true")
    parser.add_argument("--script", default="apply.py")
    parser.add_argument("--log", default="hypnopet-look")
    parser.add_argument("args", nargs=argparse.REMAINDER)
    opts = parser.parse_args()
    runner.run_blender(
        [
            "--factory-startup",
            *(
                ["--debug-cycles", "--log", "render,cycles*", "--log-level", "debug"]
                if opts.timing
                else []
            ),
            "--python-exit-code",
            "1",
            "--python",
            str(HERE / opts.script),
            "--",
            *opts.args,
            *(["--cycles-print-stats"] if opts.timing else []),
        ],
        runner.load_config()["work"] / "logs" / (opts.log + ".log"),
    )
