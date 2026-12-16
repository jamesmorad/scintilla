"""Build one board end to end, failing on any check.

    python3 tools/build_board.py <board> [--no-render | --render-only]

Steps, all from the repository root:
  1. schematic       hardware/<board>/make_sch.py               (uv environment)
  2. ERC             kicad-cli sch erc                         (errors fail the build)
  3. netlist, PDF    kicad-cli sch export netlist / pdf / svg
  4. layout          hardware/<board>/make_pcb.py               (KiCad's bundled Python, for pcbnew)
  5. DRC             kicad-cli pcb drc --schematic-parity     (violations, unconnected items or parity issues fail)
  6. fabrication     Gerbers and Excellon drill into hardware/<board>/fab/
  7. renders         top, bottom and isometric PNGs (skipped with --no-render)

Set KICAD_CLI and KICAD_PYTHON to override the default macOS application paths.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = Path("/Applications/KiCad/KiCad.app/Contents")
KC = os.environ.get("KICAD_CLI", str(APP / "MacOS/kicad-cli"))
KPY = os.environ.get("KICAD_PYTHON", str(APP / "Frameworks/Python.framework/Versions/Current/bin/python3"))
LAYERS = "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
RENDERS = {
    "render_top": ["--side", "top", "--zoom", "0.7"],
    "render_bottom": ["--side", "bottom", "--zoom", "0.7"],
    "render_iso": ["--side", "top", "--rotate", "-55,0,30", "--perspective", "--zoom", "0.5"],
}



def run(cmd, cwd=ROOT, quiet=True):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit(f"failed: {' '.join(map(str, cmd))}")
    return r.stdout


# KiCad's ray-traced renders leave a faint, blurred copy of the board in the transparent background
# (alpha <= ~196); the board itself is opaque. Clear everything below the cut-off.
CLEAN = """
import sys
from PIL import Image
for p in sys.argv[1:]:
    im = Image.open(p).convert("RGBA")
    a = im.getchannel("A").point(lambda v: v if v >= 200 else 0)
    im.putalpha(a)
    im.save(p, optimize=True)
"""


# Build timestamps KiCad writes into its outputs. Removing them makes a rebuild of unchanged sources byte-identical.
STAMPS = [
    (re.compile(r"^%TF\.CreationDate,[^*]*\*%\n", re.M), ""),
    (re.compile(r"^; #@! TF\.CreationDate,.*\n", re.M), ""),
    (re.compile(r" date \d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(?:[+-]\d\d:\d\d)?"), ""),
    (re.compile(r'\(date "[^"]*"\)'), '(date "")'),
    (re.compile(r'"CreationDate":\s*"[^"]*"'), '"CreationDate": ""'),
    (re.compile(re.escape(str(ROOT) + "/")), ""),            # machine paths (netlist sources and library uris)
]


PDF_DATE = re.compile(rb"/CreationDate \(D:[0-9:+\-' ]*\)")


def normalise(paths):
    for p in paths:
        if p.suffix == ".pdf":   # blank the entry with spaces of the same length, so the xref offsets stay valid
            data = p.read_bytes()
            p.write_bytes(PDF_DATE.sub(lambda m: b" " * len(m.group(0)), data))
            continue
        text = p.read_text(errors="surrogateescape")
        for rx, sub in STAMPS:
            text = rx.sub(sub, text)
        p.write_text(text, errors="surrogateescape")


def step(msg):
    print(f"  {msg}", flush=True)


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    b = sys.argv[1]
    d = ROOT / "hardware" / b
    if not (d / "make_sch.py").exists():
        raise SystemExit(f"no board '{b}' in hardware/")
    print(f"{b}")
    if "--render-only" in sys.argv:
        return render(b, d)

    step("schematic")
    run(["uv", "run", "--quiet", "python", f"hardware/{b}/make_sch.py"])
    run([KC, "sch", "erc", "--format", "json", "--severity-error", "-o", "erc.json", f"{b}.kicad_sch"], cwd=d)
    errs = sum(len(s["violations"]) for s in json.loads((d / "erc.json").read_text())["sheets"])
    if errs:
        raise SystemExit(f"ERC: {errs} error(s), see hardware/{b}/erc.json")
    step("ERC clean")
    run([KC, "sch", "export", "netlist", "-o", f"{b}.net", f"{b}.kicad_sch"], cwd=d)
    run([KC, "sch", "export", "pdf", "-o", f"{b}_sch.pdf", f"{b}.kicad_sch"], cwd=d)
    run([KC, "sch", "export", "svg", "--no-background-color", "-o", ".", f"{b}.kicad_sch"], cwd=d)

    step("layout")
    run([KPY, f"hardware/{b}/make_pcb.py"])
    run([KC, "pcb", "drc", "--schematic-parity", "--format", "json", "-o", "drc.json", f"{b}.kicad_pcb"], cwd=d)
    rep = json.loads((d / "drc.json").read_text())
    n = (len(rep["violations"]), len(rep["unconnected_items"]), len(rep["schematic_parity"]))
    if any(n):
        raise SystemExit(f"DRC: {n[0]} violation(s), {n[1]} unconnected, {n[2]} parity issue(s); see hardware/{b}/drc.json")
    step("DRC clean, schematic parity clean")
    (d / "checks.json").write_text(json.dumps({
        "kicad": rep.get("kicad_version", ""), "erc_errors": errs, "drc_violations": n[0], "unconnected": n[1],
        "parity_issues": n[2]}, indent=1) + "\n")

    step("fabrication files")
    fab = d / "fab"
    shutil.rmtree(fab, ignore_errors=True)
    fab.mkdir()
    run([KC, "pcb", "export", "gerbers", "--layers", LAYERS, "--subtract-soldermask", "-o", "fab", f"{b}.kicad_pcb"], cwd=d)
    run([KC, "pcb", "export", "drill", "--generate-map", "--map-format", "gerberx2", "-o", "fab/", f"{b}.kicad_pcb"], cwd=d)

    normalise([d / f"{b}.net", d / f"{b}.svg", d / f"{b}_sch.pdf", *sorted(fab.iterdir())])

    if "--no-render" not in sys.argv:
        render(b, d)
    print(f"{b}: ok")


def render(b, d):
    step("renders")
    for name, args in RENDERS.items():
        run([KC, "pcb", "render", "--quality", "high", "--background", "transparent", "-w", "2000", "-h", "1400",
             *args, "-o", f"{name}.png", f"{b}.kicad_pcb"], cwd=d)
    run(["uv", "run", "--quiet", "python", "-c", CLEAN, *[str(d / f"{n}.png") for n in RENDERS]])


if __name__ == "__main__":
    main()
