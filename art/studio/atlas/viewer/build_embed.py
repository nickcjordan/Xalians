"""Bundle the reader and viewer without a transpiler."""
import argparse
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent


def build(output):
    output.mkdir(parents=True, exist_ok=True)
    reader = (HERE.parent/"runtime"/"atlas-v2.mjs").read_text(encoding="utf-8")
    viewer = (HERE/"viewer.mjs").read_text(encoding="utf-8")
    viewer = re.sub(r"^import \{[^}]*\} from '\.\./runtime/atlas-v2\.mjs';\n", "", viewer)
    code = re.sub(r"^export ", "", reader + "\n" + viewer, flags=re.MULTILINE)
    if re.search(r"^(?:import|export)\b|</script", code, re.MULTILINE | re.IGNORECASE):
        raise ValueError("Unexpected module syntax or closing tag")
    bundle = "(() => {\n'use strict';\n" + code + "\nwindow.XaliansAtlasViewer = { mount };\n})();\n"
    # Keep inline playback symbols intact even in an unlabelled host document.
    (output/"viewer-embed.js").write_bytes(bundle.encode("ascii", "backslashreplace"))
    (output/"viewer-embed.css").write_bytes((HERE/"viewer.css").read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", default=HERE)
    build(parser.parse_args().output)
