"""Evidence for laboratory milestone M3 (seams and the O1 + O2 composition, contract v1.2).

RESEARCH ARTEFACT ONLY (owner decisions D-11, D-12, D-13, decision packet section 0.5). Writes
evidence/m3-evidence.json with three sections, kept apart:
- "exact": per fixture, the exact-part digest (or the error code), chi and the edge counts; deterministic,
  recomputed by check_exact_evidence.py in CI;
- "float": closure verdicts, the worst positional residual of closed seams without a declared gap (g = 0), in
  units of tau (a round-off measure), and the
  residuals of the open fixtures against their closed forms, on this platform only (no cross-platform claim);
- "timing": wall-clock medians with their conditions (never compared).
Run from the repository root:
    python3 docs/research/geometry-operator-lab/run_evidence_m3.py
"""
import hashlib
import json
import math
import os
import platform
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import m3  # noqa: E402

M = 10 ** 6


def load(name):
    with open(os.path.join(HERE, name)) as fh:
        return json.load(fh)


def sha(name):
    with open(os.path.join(HERE, name), "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def cases():
    """Every fixture and control of m3-fixtures.json that is one call: (name, kind, args)."""
    fx = load("m3-fixtures.json")
    out = []

    def walk(node, path, stations):
        if not isinstance(node, dict):
            return
        st = node.get("stations", stations)
        if isinstance(node.get("input"), dict) and "sheets" in node["input"]:
            out.append((path, "assemble", (node["input"],)))
        elif "plan" in node and st is not None:
            out.append((path, "compose_o1", (st, node["plan"])))
        for k in sorted(node):
            if k not in ("input", "plan", "stations", "_meta", "generated"):
                walk(node[k], path + "." + k if path else k, st)

    for k in sorted(fx):
        walk(fx[k], k, None)
    return out


def call(kind, args):
    return m3.assemble(*args) if kind == "assemble" else m3.compose_o1(*args)


def m3_exact():
    exact = {}
    for name, kind, args in cases():
        res = call(kind, args)
        if res["ok"]:
            a = res["assembly"]
            exact[name] = {"digest": m3.digest(a), "chi": a["chi"], "edges": a["edges"],
                           "sheets": len(a["sheets"]), "seams": len(a["seams"])}
        else:
            e = res["error"]
            exact[name] = {"code": e["code"]}
            if "cause" in e:
                exact[name]["cause"] = [e["operator"], e["cause"]]
    return exact


def m3_float():
    out = {}
    worst = (0.0, None)
    for name, kind, args in cases():
        res = call(kind, args)
        if not res["ok"]:
            continue
        rep = res["report"]
        seams = rep["seams"]
        entry = {"closure": rep["closure"]}
        gaps = {s["id"]: s["gap_tolerance_q"] for s in res["assembly"]["seams"]}
        closed = [s for sid, s in seams.items() if s["verdict"] == "closed" and gaps[sid] == 0]
        if closed:
            r = max(s["r_pos"] for s in closed) / rep["tau"]
            entry["worst_closed_r_pos_over_tau"] = r
            if r > worst[0]:
                worst = (r, name)
        opened = {sid: {"r_pos_L": s["r_pos"], "r_rot_deg": s["r_rot"]} for sid, s in sorted(seams.items())
                  if s["verdict"] == "open"}
        if opened:
            entry["open_seams"] = opened
        out[name] = entry
    return {"fixtures": out, "worst_closed_r_pos_over_tau": {"value": worst[0], "fixture": worst[1]},
            "closed_forms_L_or_deg": {"Y2.c": [math.sqrt(2), 90.0], "Y3.b": [4 * math.sin(math.radians(5)), 10.0],
                                      "Y4.a": [2 * math.sqrt(2), None], "Y4.c": [4.0, None], "Y5": [0.0, 30.0],
                                      "H6.b": [12 * math.sin(math.radians(10)), 20.0]}}


def zigzag(stations):
    """A waist/bulge chain: squares of half-side 6 L and 3 L alternating, 4 L apart (all rings off-path)."""
    return [{"z": 4 * M * i, "vertices": [[s * M, s * M], [-s * M, s * M], [-s * M, -s * M], [s * M, -s * M]]}
            for i, s in enumerate(6 if i % 2 == 0 else 3 for i in range(stations))]


def tube(k):
    """A regular k-gon tube from one rectangle sheet of width k L, k - 1 mountain creases and one self-seam."""
    w = k * M
    sheet = {"uid": "R", "outline": [[0, 0], [w, 0], [w, M], [0, M]], "creases": [], "angles": []}
    face = "F"
    for i in range(1, k):
        sheet["creases"].append({"face": face, "p": [i * M, 0], "q": [i * M, M], "assignment": "mountain"})
        face = face + ".b"
        sheet["angles"].append({"endpoints": [[[i * M, 1], [0, 1]], [[i * M, 1], [M, 1]]], "angle": -360.0 / k})
    right = {"sheet": "R", "edge": [[w, 0], [w, M]], "t": [[0, 1], [1, 1]]}
    left = {"sheet": "R", "edge": [[0, M], [0, 0]], "t": [[0, 1], [1, 1]]}
    one = [[1, 1], [0, 1], [0, 1]]
    return {"version": "m3-assembly-v1", "sheets": [sheet],
            "root": {"sheet": "R", "rotation": [one, [[0, 1], [1, 1], [0, 1]], [[0, 1], [0, 1], [1, 1]]],
                     "translation": [0, 0, 0]},
            "seams": [{"id": "self", "a": {"sheet": "R", "chain": [right]}, "b": {"sheet": "R", "chain": [left]},
                       "dihedral": -360.0 / k}]}


def median_ms(fn, reps):
    ts = []
    for _ in range(reps):
        t0 = time.perf_counter()
        res = fn()
        ts.append((time.perf_counter() - t0) * 1000.0)
        if not res["ok"]:
            raise RuntimeError(res["error"])
    return statistics.median(ts), res


def fit(xs, ys):
    lx, ly = [math.log(x) for x in xs], [math.log(y) for y in ys]
    mx, my = sum(lx) / len(lx), sum(ly) / len(ly)
    return sum((a - mx) * (b - my) for a, b in zip(lx, ly)) / sum((a - mx) ** 2 for a in lx)


def m3_timing():
    chain = []
    for n in (2, 4, 8, 16, 32, 64):
        ms, res = median_ms(lambda: m3.compose_o1(zigzag(n), {}), 3 if n >= 32 else 5)
        segs = sum(len(s["P"]["chain"]) for s in res["assembly"]["seams"])
        chain.append({"stations": n, "sheets": len(res["assembly"]["sheets"]), "seam_segments": segs,
                      "median_ms": round(ms, 2), "closure": res["report"]["closure"],
                      "worst_r_pos_over_tau": max(s["r_pos"] for s in res["report"]["seams"].values()) / res["report"]["tau"]})
    tubes = []
    for k in (4, 8, 16, 32, 64):
        ms, res = median_ms(lambda: m3.assemble(tube(k)), 5)
        s = res["report"]["seams"]["self"]
        tubes.append({"k": k, "median_ms": round(ms, 2), "closure": res["report"]["closure"],
                      "r_pos_over_tau": s["r_pos"] / res["report"]["tau"], "r_rot_deg": s["r_rot"]})
    return {"conditions": {"python": platform.python_version(), "implementation": platform.python_implementation(),
                           "platform": platform.platform(), "machine": platform.machine(),
                           "note": "wall clock on a shared developer machine; medians; no budget, no performance claim"},
            "zigzag_chain_compose_o1": chain,
            "zigzag_exponent_segments_8_to_64_stations": fit([c["seam_segments"] for c in chain[2:]],
                                                              [c["median_ms"] for c in chain[2:]]),
            "tube_k_gon_assemble": tubes}


def main():
    out = {"artefact": "M3 evidence (D-11, D-12, D-13); research only, not a gate",
           "contract": "m3-seam-composition-contract.md v1.2",
           "script_sha256": {n: sha(n) for n in ("m3.py", "m3-fixtures.json", "test_m3.py", "oracles_m3.py",
                                                 "run_evidence_m3.py")},
           "exact": m3_exact(), "float": m3_float(), "timing": m3_timing()}
    os.makedirs(os.path.join(HERE, "evidence"), exist_ok=True)
    with open(os.path.join(HERE, "evidence", "m3-evidence.json"), "w") as fh:
        fh.write(json.dumps(out, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"exact_cases": len(out["exact"]), "worst": out["float"]["worst_closed_r_pos_over_tau"],
                      "timing": out["timing"]}, indent=1))


if __name__ == "__main__":
    main()
