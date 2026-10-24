"""Export every diagrams/*.mmd to .png and .svg next to it, plus a landscape copy (_landscape).

Run:  python -I -X utf8 scripts/export_diagrams.py      (from the repo root; needs Node.js)
Uses Mermaid CLI (pinned below) through npx, with the Chrome or Edge already installed, so no browser
is downloaded. Set CHROME=<path to chrome.exe> if yours is somewhere else.
"""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                    # repo root
DIAGRAMS = ROOT / "diagrams"
MMDC = "@mermaid-js/mermaid-cli@11.17.0"
BROWSERS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
]


def browser():
    for p in [os.environ.get("CHROME")] + BROWSERS:
        if p and Path(p).exists():
            return p
    raise SystemExit("No Chrome or Edge found: set CHROME=<path>")


def main():
    npx = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx:
        raise SystemExit("npx not found: install Node.js")
    env = {**os.environ, "PUPPETEER_SKIP_DOWNLOAD": "true"}
    with tempfile.TemporaryDirectory() as tmp:
        pup = Path(tmp) / "puppeteer.json"
        pup.write_text(json.dumps({"executablePath": browser()}), encoding="utf-8")
        for mmd in sorted(DIAGRAMS.glob("*.mmd")):
            # same source, turned left-to-right, for wide formats (board, slide strip)
            wide = Path(tmp) / f"{mmd.stem}_landscape.mmd"
            wide.write_text(mmd.read_text(encoding="utf-8").replace("flowchart TB", "flowchart LR", 1), encoding="utf-8")
            for src, stem, width in ((mmd, mmd.stem, "800"), (wide, f"{mmd.stem}_landscape", "2400")):
                for ext, extra in ((".svg", []), (".png", ["-s", "3"])):
                    out = DIAGRAMS / f"{stem}{ext}"
                    subprocess.run([npx, "-y", MMDC, "-i", str(src), "-o", str(out), "-b", "white",
                                    "-w", width, "-c", str(DIAGRAMS / "mermaid.config.json"), "-p", str(pup), *extra],
                                   check=True, env=env)
                    print("  wrote", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
