"""Trial: a floor bay of 6 battens tied by floor boards, in OpenSees. Does load sharing change who is over the limit?

Run:  python -I -X utf8 scripts/floor_bay_trial.py . 300      (from the repo root, in the .venv; 300 = floors per way)
Six battens at 0.60 m, span 1.8 m, drawn at random from the battens each way of grading sends to the floor,
each with its stiffness from the bending test. Solved twice: every batten alone, and tied by 22 mm board
strips across the battens (no gluing, so no composite action). Board stiffness 3 and 1.5 GPa are assumed values.
Writes floor_trial.csv in the working folder (kept as csv/design_check_floor_bay_trial.csv).
"""
import subprocess, sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(sys.argv[1]); EXE = str(Path.home() / "OpenSees" / "OpenSees3.8.0" / "bin" / "OpenSees.exe")
SPAN, NEL, NJ, SPACING = 1.8, 10, 6, 0.60          # m
LIMIT = SPAN / 250 * 1000                           # mm, long term
T_BOARD = 0.022                                     # m, chipboard
zones = pd.read_csv(ROOT / "csv" / "zones.csv"); zones = zones[zones.valid].dropna(subset=["E_bending"])
beams = pd.read_csv(ROOT / "csv" / "design_check_beams.csv").set_index("ID")

def element_E(z):
    """Stiffness of the 10 elements of a batten [kN/m2], as in 09_DesignCheck (span centred, overlap = mean)."""
    E = z.E_bending.to_numpy(); off = (z.L.iloc[0] / 1000 - SPAN) / 2
    a, b = z.x_start_m.to_numpy() - off, z.x_end_m.to_numpy() - off
    out = []
    for m in (np.arange(NEL) + 0.5) * SPAN / NEL:
        ins = (a <= m) & (m <= b)
        out.append((E[ins].mean() if ins.any() else E[np.argmin(np.minimum(abs(a - m), abs(b - m)))]) * 1000)
    return out
BAT = {}
for ID, z in zones.groupby("ID"):
    b, h, rho = z.b.iloc[0] / 1000, z.h.iloc[0] / 1000, z.density.iloc[0]
    sw = rho * b * h * 9.81 / 1000                                   # kN/m
    w = (0.4 * SPACING + sw) * 1.6 + 2.0 * SPACING * (1 + 0.3 * 0.6)  # long-term line load, as in the notebook
    BAT[ID] = dict(E=element_E(z), b=b, h=h, w=w)

def deck(floors, E_board):
    L = []
    dx = SPAN / NEL
    for f, (ids, flips) in enumerate(floors):
        L.append("wipe; model BasicBuilder -ndm 3 -ndf 6")
        for j in range(NJ):
            for i in range(NEL + 1):
                end = i in (0, NEL)
                L.append(f"node {j*100+i+1} {i*dx} {j*SPACING} 0")
                L.append(f"fix {j*100+i+1} 1 1 {1 if end else 0} {1 if end else 0} 0 1")
        tag = 0
        L.append("geomTransf Linear 1 0 1 0"); L.append("geomTransf Linear 2 0 0 1")
        for j, (ID, flip) in enumerate(zip(ids, flips)):
            B = BAT[ID]; Es = B["E"][::-1] if flip else B["E"]; b, h = B["b"], B["h"]
            for i in range(NEL):
                tag += 1; E = Es[i]
                L.append(f"element elasticBeamColumn {tag} {j*100+i+1} {j*100+i+2} {b*h} {E} {E/16} {0.3*h*b**3} {h*b**3/12} {b*h**3/12} 1")
        njoist = tag
        if E_board > 0:
            for j in range(NJ - 1):
                for i in range(1, NEL):                       # board strips between the supports
                    tag += 1; wd = dx
                    L.append(f"element elasticBeamColumn {tag} {j*100+i+1} {(j+1)*100+i+1} {wd*T_BOARD} {E_board} {E_board/2.6} {wd*T_BOARD**3/3} {wd*T_BOARD**3/12} {T_BOARD*wd**3/12} 2")
        L.append("timeSeries Linear 1; pattern Plain 1 1 {")
        t = 0
        for j, ID in enumerate(ids):
            for i in range(NEL):
                t += 1; L.append(f"  eleLoad -ele {t} -type -beamUniform {BAT[ID]['w']} 0")
        L.append("}")
        L += ["constraints Plain; numberer RCM; system BandGeneral; test EnergyIncr 1e-10 10 0; algorithm Linear; integrator LoadControl 1; analysis Static", "set ok [analyze 1]"]
        L.append("set out {}")
        for j in range(NJ):
            L.append(f"set m 0.0; for {{set i 1}} {{$i <= {NEL+1}}} {{incr i}} {{ set d [expr abs([nodeDisp [expr {j*100}+$i] 3])]; if {{$d > $m}} {{set m $d}} }}; lappend out $m")
        L.append(f'puts "R {f} $ok $out"')
    L.append("exit")
    return "\n".join(L)

def run(floors, E_board, name):
    Path(name).write_text(deck(floors, E_board))
    p = subprocess.run([EXE, name], capture_output=True, text=True, timeout=1800)
    rows = [l.split() for l in (p.stdout + p.stderr).splitlines() if l.startswith("R ")]
    assert len(rows) == len(floors) and all(r[2] == "0" for r in rows), (p.stdout + p.stderr)[-800:]
    return np.array([[float(v) for v in r[3:]] for r in rows]) * 1000      # mm

rng = np.random.default_rng(42)
NFLOORS = int(sys.argv[2]) if len(sys.argv) > 2 else 300
pools = {"C24 grading": list(beams.index), "Vibration + moisture": list(beams.index[beams.use_predicted == "floor"])}
res = []
for way, pool in pools.items():
    floors = [(list(rng.choice(pool, NJ, replace=False)), list(rng.integers(0, 2, NJ).astype(bool))) for _ in range(NFLOORS)]
    alone = run(floors, 0.0, "alone.tcl")
    for name, Eb in [("boards 3 GPa", 3.0e6), ("boards 1.5 GPa", 1.5e6)]:
        tied = run(floors, Eb, "tied.tcl")
        res.append(dict(way=way, boards=name, floors=NFLOORS, pool=len(pool),
            battens_over_alone=(alone > LIMIT).mean(), battens_over_tied=(tied > LIMIT).mean(),
            floors_fail_alone=(alone.max(1) > LIMIT).mean(), floors_fail_tied=(tied.max(1) > LIMIT).mean(),
            worst_alone_mm=alone.max(), worst_tied_mm=tied.max(),
            median_floor_max_alone=np.median(alone.max(1)), median_floor_max_tied=np.median(tied.max(1))))
    if way == "C24 grading":
        f0 = floors[0]; print("example floor", f0[0]); print(" alone mm", np.round(alone[0], 2)); print(" tied  mm", np.round(tied[0], 2))
        print(" notebook use of limit x 7.2:", [round(float(beams.loc[i, 'use_of_limit_floor_real']) * LIMIT, 2) for i in f0[0]])
r = pd.DataFrame(res); pd.set_option("display.width", 250); print(r.round(3).to_string(index=False)); r.to_csv("floor_trial.csv", index=False)
