"""Check of 09_DesignCheck in OpenSees, the solver Alpaca4d runs.

Run:  python -I -X utf8 scripts/opensees_check.py      (from the repo root, in the .venv)
Reads csv/design_check_alpaca.csv (the sample beams of 09_DesignCheck). For each beam it writes a model
file the way Alpaca4d does (elastic sections, forceBeamColumn elements, a beam on two supports), runs it
in OpenSees, and compares the largest deflection with the notebook's. Each beam runs twice: with shear
deformation (G = E / 16, shear area 5/6 of the section), as the notebook, and without it.
Writes csv/design_check_opensees.csv. The model files go to a temporary folder.

OpenSees 3.8.0 for Windows: https://opensees.berkeley.edu/OpenSees/code/OpenSees3.8.0-x64.exe.zip
Set OPENSEES_EXE if it is not in <home>/OpenSees/OpenSees3.8.0/bin/.
"""
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
EXE = os.environ.get("OPENSEES_EXE", str(Path.home() / "OpenSees" / "OpenSees3.8.0" / "bin" / "OpenSees.exe"))


def deck(g, shear):
    """The model file of one beam, in N and mm. g = the rows of one beam (one per piece of constant stiffness)."""
    b, h, w = g.b_mm.iloc[0], g.h_mm.iloc[0], g.line_load_N_per_mm.iloc[0]
    A, Iz, Iy, J = b * h, b * h**3 / 12, h * b**3 / 12, 0.3 * h * b**3      # on edge: bending about the strong axis
    lines = ["model BasicBuilder -ndm 3 -ndf 6"]
    x, piece_of = [0.0], []
    for _, r in g.iterrows():
        n = max(2, int(round((r.x_end_mm - r.x_start_mm) / 50)))            # elements of about 50 mm
        for xi in np.linspace(r.x_start_mm, r.x_end_mm, n + 1)[1:]:
            x.append(float(xi))
            piece_of.append(int(r.piece))
    for i, xi in enumerate(x, 1):
        lines.append(f"node {i} {xi} 0 0")
    N = len(x)
    lines += ["fix 1 1 1 1 1 0 1", f"fix {N} 0 1 1 1 0 1"]                  # two supports, free to rotate
    for _, r in g.iterrows():
        E = r.E_N_per_mm2
        shear_areas = " 0.8333 0.8333" if shear else ""
        lines.append(f"section Elastic {int(r.piece)} {E} {A} {Iz} {Iy} {E / 16} {J}{shear_areas}")
    for e in range(1, N):
        lines.append(f"geomTransf Linear {e} 0 1 0")
        lines.append(f"element forceBeamColumn {e} {e} {e + 1} {e} NewtonCotes {piece_of[e - 1]} 5")
    lines += ["timeSeries Linear 1", "pattern Plain 1 1 {"]
    lines += [f"  eleLoad -ele {e} -type -beamUniform {w} 0" for e in range(1, N)]
    lines += ["}", "constraints Transformation", "numberer RCM", "system BandGen", "test EnergyIncr 1E-08 10 0 2",
              "algorithm Newton", "integrator LoadControl 1", "analysis Static", "set ok [analyze 1]", "set m 0.0",
              f"for {{set i 1}} {{$i <= {N}}} {{incr i}} {{ set d [expr abs([nodeDisp $i 3])]; if {{$d > $m}} {{set m $d}} }}",
              'puts "RESULT $ok $m"', "wipe", "exit"]
    return "\n".join(lines)


def run(g, shear, name):
    Path(name).write_text(deck(g, shear))
    p = subprocess.run([EXE, name], capture_output=True, text=True, timeout=120)
    result = [l for l in (p.stdout + p.stderr).splitlines() if l.startswith("RESULT")]
    if not result or result[0].split()[1] != "0":
        raise RuntimeError(f"OpenSees did not solve {name}:\n{(p.stdout + p.stderr)[-600:]}")
    return float(result[0].split()[2])


def main():
    beams = pd.read_csv(ROOT / "csv" / "design_check_alpaca.csv")
    os.chdir(tempfile.mkdtemp(prefix="opensees_check_"))
    rows = []
    for (ID, way, model), g in beams.groupby(["ID", "way", "model"], sort=False):
        rows.append(dict(ID=ID, way=way, sent_to=g.sent_to.iloc[0], model=model,
                         notebook_mm=g.deflection_notebook_mm.iloc[0],
                         opensees_mm=run(g, False, f"beam_{ID}_{model}.tcl"),
                         opensees_with_shear_mm=run(g, True, f"beam_{ID}_{model}_shear.tcl"),
                         limit_mm=g.limit_mm.iloc[0]))
    r = pd.DataFrame(rows)
    r["difference_%"] = (r.opensees_with_shear_mm / r.notebook_mm - 1) * 100      # the notebook includes shear
    r["shear_adds_%"] = (r.opensees_with_shear_mm / r.opensees_mm - 1) * 100
    r["holds_notebook"] = r.notebook_mm <= r.limit_mm
    r["holds_opensees"] = r.opensees_with_shear_mm <= r.limit_mm
    r.to_csv(ROOT / "csv" / "design_check_opensees.csv", index=False)
    pd.set_option("display.width", 250)
    print(r.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
