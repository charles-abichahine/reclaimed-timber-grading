"""One shed from the stock, solved as a whole in OpenSees.

Run:  python -I -X utf8 scripts/shed_check.py 500      (from the repo root, in the .venv; 500 = sheds per way)

The shed: 1.8 m wide, 3.0 m long, every structural member one batten used as it is.
  6 floor joists, 0.60 m apart, span 1.8 m          need C24
  11 rafters, 0.30 m apart, span 1.8 m              need C14
  12 studs, 0.60 m apart on the two long walls      need C14
Top plates (two 47 x 97 laid flat, new C24 timber), boards and cladding are not from the stock.
Loads and limits as in 09_DesignCheck (02-proposal/session-07/shed-and-floor.md): snow 2.8 kN/m2 on the
roof, 2.0 kN/m2 on the floor, deflection at once <= span / 300 and long term <= span / 250.

Two ways of placing the battens, many random placements each:
  C24 grading          any batten anywhere (the grading says they are all C24)
  Vibration + moisture   battens graded C24 to the floor, graded C14 to the roof and walls, rejects left out
Each batten keeps its stiffness from the bending test; joists and rafters deform in bending and in shear
(G = E / 16, shear area 5/6 of the section), as in 09_DesignCheck. A member's deflection is measured against the line
between its two ends. Sideways stability is left to the cladding (nodes are held in x and y).
Writes csv/shed_check_sheds.csv (one row per shed), csv/shed_check_summary.csv and
csv/shed_check_examples.csv (every member of one shed per way, for the drawings).
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
EXE = os.environ.get("OPENSEES_EXE", str(Path.home() / "OpenSees" / "OpenSees3.8.0" / "bin" / "OpenSees.exe"))

SPAN, NEL = 1.8, 10                                   # m; elements per joist or rafter
N_JOIST, S_JOIST = 6, 0.60
N_RAFTER, S_RAFTER = 11, 0.30
N_STUD_WALL, S_STUD, H_STUD = 6, 0.60, 1.9
LIMIT_AT_ONCE, LIMIT_LONG = SPAN / 300 * 1000, SPAN / 250 * 1000        # mm
FLOOR = dict(g=0.3, q=2.0, psi2=0.3, kdef=0.6)
ROOF = dict(g=0.2, q=2.8, psi2=0.2, kdef=0.8)
E_PLATE, B_PLATE, H_PLATE = 11.0e6, 0.097, 0.094      # kN/m2, m: two 47 x 97 flat


def load_battens():
    zones = pd.read_csv(ROOT / "csv" / "zones.csv")
    zones = zones[zones.valid].dropna(subset=["E_bending"])
    out = {}
    for ID, z in zones.groupby("ID"):
        E = z.E_bending.to_numpy()
        off = (z.L.iloc[0] / 1000 - SPAN) / 2                             # span centred on the batten
        a, b = z.x_start_m.to_numpy() - off, z.x_end_m.to_numpy() - off
        Es = []
        for m in (np.arange(NEL) + 0.5) * SPAN / NEL:                     # as in 09_DesignCheck: overlap = mean
            inside = (a <= m) & (m <= b)
            Es.append((E[inside].mean() if inside.any() else E[np.argmin(np.minimum(abs(a - m), abs(b - m)))]) * 1000)
        bb, hh = z.b.iloc[0] / 1000, z.h.iloc[0] / 1000
        out[ID] = dict(E=Es, E_mean=E.mean() * 1000, b=bb, h=hh, sw=z.density.iloc[0] * bb * hh * 9.81 / 1000)
    return out


def line_load(use, spacing, sw, long_term):
    g, q = use["g"] * spacing + sw, use["q"] * spacing
    return g * (1 + use["kdef"]) + q * (1 + use["psi2"] * use["kdef"]) if long_term else g + q


def deck(sheds, BAT):
    """One model file for all sheds, each solved for the two load cases."""
    L, dx = [], SPAN / NEL
    for s, shed in enumerate(sheds):
        for case, long_term in enumerate((False, True)):
            L.append("wipe; model BasicBuilder -ndm 3 -ndf 6")
            L.append("geomTransf Linear 1 0 1 0; geomTransf Linear 2 0 0 1")
            tag, loads = 0, []
            # floor joists: on the foundation at both ends
            for j, (ID, flip) in enumerate(shed["joists"]):
                B = BAT[ID]
                Es = B["E"][::-1] if flip else B["E"]
                for i in range(NEL + 1):
                    end = int(i in (0, NEL))
                    L.append(f"node {1000 + j * 100 + i} {i * dx} {j * S_JOIST} 0; fix {1000 + j * 100 + i} 1 1 {end} 1 0 1")
                w = line_load(FLOOR, S_JOIST, B["sw"], long_term)
                for i in range(NEL):
                    tag += 1
                    L.append(f"element ElasticTimoshenkoBeam {tag} {1000 + j * 100 + i} {1000 + j * 100 + i + 1} {Es[i]} {Es[i] / 16} {B['b'] * B['h']} {0.3 * B['h'] * B['b'] ** 3} {B['h'] * B['b'] ** 3 / 12} {B['b'] * B['h'] ** 3 / 12} {5 / 6 * B['b'] * B['h']} {5 / 6 * B['b'] * B['h']} 1")
                    loads.append(f"eleLoad -ele {tag} -type -beamUniform {w} 0")
            # rafters: their ends sit on the two top plates
            for r, (ID, flip) in enumerate(shed["rafters"]):
                B = BAT[ID]
                Es = B["E"][::-1] if flip else B["E"]
                for i in range(NEL + 1):
                    end = i in (0, NEL)
                    L.append(f"node {3000 + r * 100 + i} {i * dx} {r * S_RAFTER} {H_STUD}; fix {3000 + r * 100 + i} 1 1 0 {0 if end else 1} 0 1")
                w = line_load(ROOF, S_RAFTER, B["sw"], long_term)
                for i in range(NEL):
                    tag += 1
                    L.append(f"element ElasticTimoshenkoBeam {tag} {3000 + r * 100 + i} {3000 + r * 100 + i + 1} {Es[i]} {Es[i] / 16} {B['b'] * B['h']} {0.3 * B['h'] * B['b'] ** 3} {B['h'] * B['b'] ** 3 / 12} {B['b'] * B['h'] ** 3 / 12} {5 / 6 * B['b'] * B['h']} {5 / 6 * B['b'] * B['h']} 1")
                    loads.append(f"eleLoad -ele {tag} -type -beamUniform {w} 0")
            # top plates along the two walls, from rafter end to rafter end
            for wall, i_end in enumerate((0, NEL)):
                for r in range(N_RAFTER - 1):
                    tag += 1
                    L.append(f"element elasticBeamColumn {tag} {3000 + r * 100 + i_end} {3000 + (r + 1) * 100 + i_end} {B_PLATE * H_PLATE} {E_PLATE} {E_PLATE / 16} 1e-9 {B_PLATE * H_PLATE ** 3 / 12} {H_PLATE * B_PLATE ** 3 / 12} 2")
            # studs: one under every second rafter, carrying load along their length only
            for wall, i_end in enumerate((0, NEL)):
                for k in range(N_STUD_WALL):
                    ID, _ = shed["studs"][wall * N_STUD_WALL + k]
                    B = BAT[ID]
                    bottom = 5000 + wall * 10 + k
                    L.append(f"node {bottom} {i_end * dx} {k * S_STUD} 0; fix {bottom} 1 1 1 1 1 1")
                    L.append(f"uniaxialMaterial Elastic {bottom} {B['E_mean']}")
                    tag += 1
                    L.append(f"element truss {tag} {bottom} {3000 + (2 * k) * 100 + i_end} {B['b'] * B['h']} {bottom}")
            L.append("timeSeries Linear 1; pattern Plain 1 1 {")
            L += loads
            L.append("}")
            L.append("constraints Plain; numberer RCM; system BandGeneral; test EnergyIncr 1e-10 10 0; algorithm Linear; integrator LoadControl 1; analysis Static")
            L.append("set ok [analyze 1]; reactions")
            for j in range(N_JOIST):
                L.append(f'set o {{}}; for {{set i 0}} {{$i <= {NEL}}} {{incr i}} {{ lappend o [nodeDisp [expr {1000 + j * 100}+$i] 3] }}; puts "J {s} {case} {j} $ok $o"')
            for r in range(N_RAFTER):
                L.append(f'set o {{}}; for {{set i 0}} {{$i <= {NEL}}} {{incr i}} {{ lappend o [nodeDisp [expr {3000 + r * 100}+$i] 3] }}; puts "R {s} {case} {r} $ok $o"')
            for k in range(2 * N_STUD_WALL):
                L.append(f'puts "S {s} {case} {k} $ok [nodeReaction {5000 + (k // N_STUD_WALL) * 10 + k % N_STUD_WALL} 3]"')
    L.append("exit")
    return "\n".join(L)


def solve(sheds, BAT):
    os.chdir(tempfile.mkdtemp(prefix="shed_check_"))
    Path("sheds.tcl").write_text(deck(sheds, BAT))
    p = subprocess.run([EXE, "sheds.tcl"], capture_output=True, text=True, timeout=3600)
    n = len(sheds)
    joist = np.zeros((n, 2, N_JOIST)); rafter = np.zeros((n, 2, N_RAFTER)); stud = np.zeros((n, 2, 2 * N_STUD_WALL))
    seen = 0
    x = np.arange(NEL + 1) / NEL
    for line in (p.stdout + p.stderr).splitlines():
        t = line.replace("{", " ").replace("}", " ").split()      # Tcl wraps some values in braces
        if not t or t[0] not in "JRS" or len(t[0]) != 1:
            continue
        s, case, k, ok = int(t[1]), int(t[2]), int(t[3]), t[4]
        if ok != "0":
            raise RuntimeError("OpenSees did not solve shed %d" % s)
        v = np.array([float(a) for a in t[5:]])
        seen += 1
        if t[0] == "S":
            stud[s, case, k] = v[0]                                       # kN, load along the stud
        else:
            sag = np.abs(v - (v[0] + (v[-1] - v[0]) * x)).max() * 1000    # mm, against the line between its ends
            (joist if t[0] == "J" else rafter)[s, case, k] = sag
    if seen != n * 2 * (N_JOIST + N_RAFTER + 2 * N_STUD_WALL):
        raise RuntimeError("OpenSees output incomplete:\n" + (p.stdout + p.stderr)[-800:])
    use = lambda d: np.maximum(d[:, 0] / LIMIT_AT_ONCE, d[:, 1] / LIMIT_LONG)       # use of the limit, 1 or less passes
    return use(joist), use(rafter), stud[:, 0]


def floor_deck(floors, BAT):
    """One model file for floors on their own: joists only, 0.60 m apart, each solved for the two load cases."""
    L, dx = [], SPAN / NEL
    for s, joists in enumerate(floors):
        for case, long_term in enumerate((False, True)):
            L.append("wipe; model BasicBuilder -ndm 3 -ndf 6")
            L.append("geomTransf Linear 1 0 1 0")
            tag, loads = 0, []
            for j, (ID, flip) in enumerate(joists):
                B = BAT[ID]
                Es = B["E"][::-1] if flip else B["E"]
                for i in range(NEL + 1):
                    end = int(i in (0, NEL))
                    L.append(f"node {j * 100 + i + 1} {i * dx} {j * S_JOIST} 0; fix {j * 100 + i + 1} 1 1 {end} 1 0 1")
                w = line_load(FLOOR, S_JOIST, B["sw"], long_term)
                for i in range(NEL):
                    tag += 1
                    L.append(f"element ElasticTimoshenkoBeam {tag} {j * 100 + i + 1} {j * 100 + i + 2} {Es[i]} {Es[i] / 16} {B['b'] * B['h']} {0.3 * B['h'] * B['b'] ** 3} {B['h'] * B['b'] ** 3 / 12} {B['b'] * B['h'] ** 3 / 12} {5 / 6 * B['b'] * B['h']} {5 / 6 * B['b'] * B['h']} 1")
                    loads.append(f"eleLoad -ele {tag} -type -beamUniform {w} 0")
            L.append("timeSeries Linear 1; pattern Plain 1 1 {")
            L += loads
            L.append("}")
            L.append("constraints Plain; numberer RCM; system BandGeneral; test EnergyIncr 1e-10 10 0; algorithm Linear; integrator LoadControl 1; analysis Static")
            L.append("set ok [analyze 1]")
            for j in range(len(joists)):
                L.append(f'set o {{}}; for {{set i 1}} {{$i <= {NEL + 1}}} {{incr i}} {{ lappend o [nodeDisp [expr {j * 100}+$i] 3] }}; puts "J {s} {case} {j} $ok $o"')
    L.append("exit")
    return "\n".join(L)


def solve_floors(floors, BAT):
    """Use of the limit of every joist of every floor (floors x joists). All floors must have the same number of joists."""
    os.chdir(tempfile.mkdtemp(prefix="floor_check_"))
    Path("floors.tcl").write_text(floor_deck(floors, BAT))
    p = subprocess.run([EXE, "floors.tcl"], capture_output=True, text=True, timeout=3600)
    n = len(floors[0])
    sag = np.zeros((len(floors), 2, n))
    seen = 0
    x = np.arange(NEL + 1) / NEL
    for line in (p.stdout + p.stderr).splitlines():
        t = line.replace("{", " ").replace("}", " ").split()
        if not t or t[0] != "J":
            continue
        if t[4] != "0":
            raise RuntimeError("OpenSees did not solve floor %s" % t[1])
        v = np.array([float(a) for a in t[5:]])
        sag[int(t[1]), int(t[2]), int(t[3])] = np.abs(v - (v[0] + (v[-1] - v[0]) * x)).max() * 1000
        seen += 1
    if seen != len(floors) * 2 * n:
        raise RuntimeError("OpenSees output incomplete:\n" + (p.stdout + p.stderr)[-800:])
    return np.maximum(sag[:, 0] / LIMIT_AT_ONCE, sag[:, 1] / LIMIT_LONG)


def solve_rafters(BAT, plan_per_length=1.0):
    """Use of the limit of every batten as a rafter on its own: {ID: use}. plan_per_length is 1 for a flat roof and the cosine
    of the pitch for a sloped one: snow is per square metre of plan, and only the load across the rafter bends it."""
    L, dx, ids = [], SPAN / NEL, sorted(BAT)
    for s, ID in enumerate(ids):
        B = BAT[ID]
        for case, long_term in enumerate((False, True)):
            g, q = ROOF["g"] * S_RAFTER + B["sw"], ROOF["q"] * S_RAFTER * plan_per_length
            w = (g * (1 + ROOF["kdef"]) + q * (1 + ROOF["psi2"] * ROOF["kdef"]) if long_term else g + q) * plan_per_length
            L.append("wipe; model BasicBuilder -ndm 3 -ndf 6; geomTransf Linear 1 0 1 0")
            for i in range(NEL + 1):
                L.append(f"node {i + 1} {i * dx} 0 0; fix {i + 1} 1 1 {int(i in (0, NEL))} 1 0 1")
            for i in range(NEL):
                E = B["E"][i]
                L.append(f"element ElasticTimoshenkoBeam {i + 1} {i + 1} {i + 2} {E} {E / 16} {B['b'] * B['h']} {0.3 * B['h'] * B['b'] ** 3} {B['h'] * B['b'] ** 3 / 12} {B['b'] * B['h'] ** 3 / 12} {5 / 6 * B['b'] * B['h']} {5 / 6 * B['b'] * B['h']} 1")
            L.append("timeSeries Linear 1; pattern Plain 1 1 {")
            L += [f"eleLoad -ele {i + 1} -type -beamUniform {w} 0" for i in range(NEL)]
            L.append("}")
            L.append("constraints Plain; numberer RCM; system BandGeneral; algorithm Linear; integrator LoadControl 1; analysis Static; set ok [analyze 1]")
            L.append(f'set o {{}}; for {{set i 1}} {{$i <= {NEL + 1}}} {{incr i}} {{ lappend o [nodeDisp $i 3] }}; puts "J {s} {case} $ok $o"')
    L.append("exit")
    folder = tempfile.mkdtemp(prefix="rafter_check_")
    Path(folder, "rafters.tcl").write_text("\n".join(L))
    p = subprocess.run([EXE, "rafters.tcl"], capture_output=True, text=True, timeout=3600, cwd=folder)
    sag, seen = np.zeros((len(ids), 2)), 0
    for line in (p.stdout + p.stderr).splitlines():
        t = line.replace("{", " ").replace("}", " ").split()
        if not t or t[0] != "J":
            continue
        if t[3] != "0":
            raise RuntimeError("OpenSees did not solve rafter %s" % t[1])
        sag[int(t[1]), int(t[2])] = np.abs([float(v) for v in t[4:]]).max() * 1000
        seen += 1
    if seen != 2 * len(ids):
        raise RuntimeError("OpenSees output incomplete:\n" + (p.stdout + p.stderr)[-800:])
    return dict(zip(ids, np.maximum(sag[:, 0] / LIMIT_AT_ONCE, sag[:, 1] / LIMIT_LONG)))


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 500
    BAT = load_battens()
    beams = pd.read_csv(ROOT / "csv" / "design_check_beams.csv").set_index("ID")
    c24 = list(beams.index[beams.use_predicted == "floor"])
    c14 = list(beams.index[beams.use_predicted == "shed"])
    everything = list(beams.index)
    rng = np.random.default_rng(42)
    flips = lambda ids: [(int(i), bool(f)) for i, f in zip(ids, rng.integers(0, 2, len(ids)))]
    n_roof_wall = N_RAFTER + 2 * N_STUD_WALL

    def place(way):
        if way == "C24 grading":
            ids = rng.choice(everything, N_JOIST + n_roof_wall, replace=False)
            j, rest = ids[:N_JOIST], ids[N_JOIST:]
        else:
            j, rest = rng.choice(c24, N_JOIST, replace=False), rng.choice(c14, n_roof_wall, replace=False)
        return dict(joists=flips(j), rafters=flips(rest[:N_RAFTER]), studs=flips(rest[N_RAFTER:]))

    rows, examples, summary = [], [], []
    for way in ("C24 grading", "Vibration + moisture"):
        sheds = [place(way) for _ in range(n)]
        uj, ur, ns = solve(sheds, BAT)
        # studs: load along the stud against the load at which a slender stud buckles (weak axis, no help from cladding)
        euler = np.array([[np.pi ** 2 * BAT[i]["E_mean"] * BAT[i]["h"] * BAT[i]["b"] ** 3 / 12 / H_STUD ** 2 for i, _ in sh["studs"]] for sh in sheds])
        us = ns / euler
        d = pd.DataFrame(dict(way=way, joists_over=(uj > 1).sum(1), rafters_over=(ur > 1).sum(1),
                              worst_joist=uj.max(1), worst_rafter=ur.max(1), worst_stud=us.max(1)))
        d["members_over"] = d.joists_over + d.rafters_over
        d["shed_passes"] = d.members_over == 0
        rows.append(d)
        summary.append(dict(way=way, sheds=n, sheds_that_pass=d.shed_passes.mean(),
                            members_over_per_shed=d.members_over.mean(), joists_over_per_shed=d.joists_over.mean(),
                            rafters_over_per_shed=d.rafters_over.mean(), worst_joist_use=uj.max(), worst_rafter_use=ur.max(),
                            worst_stud_load_over_buckling=us.max(), battens_c24=len(c24), battens_c14=len(c14)))
        # one typical shed for the drawing: the one with the median number of members over
        k = int(np.argsort(d.members_over.to_numpy(), kind="stable")[len(d) // 2])
        for kind, ids, use in (("joist", sheds[k]["joists"], uj[k]), ("rafter", sheds[k]["rafters"], ur[k]), ("stud", sheds[k]["studs"], us[k])):
            for pos, ((ID, flip), u) in enumerate(zip(ids, use)):
                examples.append(dict(way=way, member=kind, position=pos, ID=ID, flipped=flip, E_mean_GPa=BAT[ID]["E_mean"] / 1e6,
                                     use_of_limit=u, over=bool(u > 1), use_alone=float(beams.loc[ID, "use_of_limit_floor_real" if kind == "joist" else "use_of_limit_shed_real"]) if kind != "stud" else np.nan))
    sheds_df, summary, examples = pd.concat(rows), pd.DataFrame(summary), pd.DataFrame(examples)
    sheds_df.to_csv(ROOT / "csv" / "shed_check_sheds.csv", index=False)
    summary.to_csv(ROOT / "csv" / "shed_check_summary.csv", index=False)
    examples.to_csv(ROOT / "csv" / "shed_check_examples.csv", index=False)
    pd.set_option("display.width", 250)
    print(summary.round(3).T.to_string())
    print(sheds_df.groupby("way").members_over.value_counts().unstack(fill_value=0).to_string())
    e = examples[examples.member != "stud"]
    print("solved in the shed against alone (use of the limit), largest difference:", round(float((e.use_of_limit - e.use_alone).abs().max()), 4))


if __name__ == "__main__":
    main()
