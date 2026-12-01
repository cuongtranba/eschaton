"""Laboratory M3 tests for seams and the O1 + O2 composition, against the frozen contract
(m3-seam-composition-contract.md v1.2: v1.1 frozen at ce3330b plus the v1.2 interface amendment of section 16.2,
which adopts the output keys below as contract section 9.1).

RESEARCH ARTEFACT ONLY (owner decisions D-11, D-12, D-13). Written before any implementation (freeze-first
TDD). Tests call only the public functions of m3.py: sheet_boundary, remap_boundary, assemble, compose_o1,
canonical_json and digest. o2.py is used only to build O2 sheet inputs (make_sheet, insert_crease), never to
compute an expected value. Expected values come from m3-fixtures.json (closed forms of contract section 11)
and from the independent oracles of oracles_m3.py. No mocks, spies, patches or sleeps; seeded generators
only (random.Random). Run from the repository root:
    python3 -m unittest discover -s docs/research/geometry-operator-lab -p 'test_*.py'

Output keys the tests rely on (contract v1.2 section 9.1; first written here as the tests' reading of v1.1 section 9 and
reported as a contract issue with the red run):
- result["assembly"] (exact): "version" = "m3-contract-v1"; "sheets" sorted by uid, each {"uid", "outline"
  (integer ring), "faces" (canonical rings of rational points, sorted), "creases" ([{"endpoints": [P0, P1],
  "assignment"}]), "geometry_digest", "intervals" (ids in boundary order)}; "seams" sorted by id, each {"id",
  "P": {"sheet", "chain"}, "Q": {"sheet", "chain"}, "kind" ("tree" | "closing"), "anchor",
  "gap_tolerance_q", "tolerance_source"}; "root" {"sheet", "rotation", "translation"}; "tree" [{"sheet",
  "depth", "seam" (null for the root)}] in BFS order; "classes" [{"members": [[uid, point], ...], "interior"}];
  "edges" {"creases", "seam_pairs", "free"}; "chi".
- result["report"] (floats): "seams" (a dict by seam id, or a list of entries with "id"), each {"declared_dihedral",
  "measured_dihedral" (one per segment, in P's chain order), "r_pos", "r_rot", "tol_pos", "tol_rot", "M_e",
  "verdict", "locally_dissolvable"}; "placements" {uid: {"rotation": 3 x 3 floats, "translation": [x, y, z]
  in L}} mapping a sheet's posed rest frame (O2 pose, default root face) to the assembled frame; "classes"
  (one total in degrees per entry of assembly["classes"], as a number or {"total"}); "closure"; "S"; "tau".
- result["provenance"]: not canonical; compose_o1 records the dissolved stations there.
- sheet_boundary -> {"ok": True, "intervals": [...]}; remap_boundary -> {"ok": True, "kept", "split"} or the
  error code "not-a-refinement"; errors are {"ok": False, "error": {"code", "detail"[, "operator", "cause"]}}.
"""
import ast
import hashlib
import json
import math
import os
import random
import subprocess
import sys
import unittest
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import oracles_m3 as orc  # noqa: E402
import o2  # noqa: E402  (input building only)
import m3  # noqa: E402

with open(os.path.join(HERE, "m3-fixtures.json")) as _f:
    FX = json.load(_f)
M = 10 ** 6
ANGLE_BAND = 1e-4
FLAT_BAND = 1e-9
ROT_STEP = 1e-7
FORBIDDEN = {"m3", "o1", "o1v2", "o2"}


# ------------------------------------------------------------------ calling the implementation

def frozen(args):
    return json.dumps(args, sort_keys=True)


def run(test, fn, *args):
    """Call a public m3 function and check that the canonical JSON of every input is unchanged (P6)."""
    before = frozen(args)
    res = fn(*args)
    test.assertEqual(frozen(args), before, "%s changed its input" % fn.__name__)
    return res


def ok(res):
    if not isinstance(res, dict) or res.get("ok") is not True:
        raise AssertionError("expected ok, got %r" % (res.get("error") if isinstance(res, dict) else res,))
    return res


def error(res):
    if not isinstance(res, dict) or res.get("ok") is not False:
        raise AssertionError("expected an error, got %r" % (res,) if not isinstance(res, dict) else "expected an error, got ok")
    return res["error"]


def deep(x):
    return json.loads(json.dumps(x))


def fx(name):
    node = FX
    for part in name.split("."):
        node = node[part]
    return node


def by_id(container):
    if isinstance(container, dict):
        return container
    return {e["id"]: e for e in container}


def seam_report(res):
    return by_id(res["report"]["seams"])


def seam_exact(res):
    return by_id(res["assembly"]["seams"])


def verdicts(res):
    return res["report"]["closure"], {sid: r["verdict"] for sid, r in seam_report(res).items()}


def norm_member(m):
    uid, p = (m["sheet"], m["point"]) if isinstance(m, dict) else (m[0], m[1])
    return (uid, orc.point(p))


def impl_classes(test, res):
    exact, totals = res["assembly"]["classes"], res["report"]["classes"]
    test.assertEqual(len(exact), len(totals))
    out = []
    for c, t in zip(exact, totals):
        out.append((sorted(norm_member(m) for m in c["members"]), c["interior"], t["total"] if isinstance(t, dict) else t))
    return sorted(out, key=lambda c: c[0])


def placement(res, uid):
    p = res["report"]["placements"][uid]
    rot, t = p["rotation"], p["translation"]
    return lambda v: tuple(sum(rot[i][k] * v[k] for k in range(3)) + t[i] for i in range(3))


def edge_counts(res):
    e = res["assembly"]["edges"]
    return {"creases": e["creases"], "seam_pairs": e["seam_pairs"], "free": e["free"]}


def has_float(obj):
    if isinstance(obj, float):
        return True
    if isinstance(obj, dict):
        return any(has_float(v) for v in obj.values())
    if isinstance(obj, list):
        return any(has_float(v) for v in obj)
    return False


def mentions(detail, value):
    """True when the error detail contains value (as a sub-object, or as canonical JSON inside a string)."""
    if detail == value:
        return True
    if isinstance(detail, dict):
        return any(mentions(v, value) for v in detail.values())
    if isinstance(detail, list):
        return any(mentions(v, value) for v in detail)
    if isinstance(detail, str):
        return any(json.dumps(value, **kw) in detail for kw in ({"sort_keys": True}, {}, {"sort_keys": True, "separators": (",", ":")}))
    return False


def o2_sheet(outline, creases=()):
    """Build an O2 sheet value with o2 (input building only)."""
    res = o2.make_sheet(outline)
    if not res["ok"]:
        raise AssertionError(res["error"])
    sh = res["sheet"]
    for c in creases:
        res = o2.insert_crease(sh, c["face"], c["p"], c["q"], c["assignment"])
        if not res["ok"]:
            raise AssertionError(res["error"])
        sh = res["sheet"]
    return sh


def bi_of(sheet_value):
    """Oracle BI on an O2 sheet value: its outline and its crease endpoints only."""
    ring = orc.canonical_ring([orc.point(v) for v in sheet_value["outline"]])
    extra = [orc.point(e) for c in sheet_value["creases"] for e in c["endpoints"]]
    return ring, extra


def id_set(ids):
    return sorted(json.dumps(i, sort_keys=True) for i in ids)


def split_map(split):
    return {json.dumps(s["id"], sort_keys=True): s["children"] for s in split}


def code_of(res):
    return error(res)["code"]


# ------------------------------------------------------------------ implementation against the oracles

def check_against_oracle(test, inp, res, oracle=None):
    """QP, RES, TOP and ANG: the implementation's assembly against the independent oracle (contract 12.2)."""
    o = oracle or orc.assemble_oracle(inp)
    asm, rep = res["assembly"], res["report"]
    test.assertEqual(asm["version"], "m3-contract-v1")
    test.assertFalse(has_float(asm), "floats in the exact part")
    test.assertEqual(asm["root"], inp["root"])
    test.assertLessEqual(abs(rep["S"] - o["S"]), 1e-9 * o["S"])
    test.assertLessEqual(abs(rep["tau"] - o["tau"]), 1e-9 * o["tau"])
    test.assertEqual([(e["sheet"], e["depth"], e["seam"]) for e in asm["tree"]],
                     [(s, o["depth"][s], o["placed_by"][s]) for s in o["order"]])
    sr, se = seam_report(res), seam_exact(res)
    test.assertEqual(sorted(sr), sorted(o["seams"]))
    test.assertEqual([e["id"] for e in asm["seams"]], sorted(o["seams"]))
    given = {e["id"]: e for e in inp["seams"]}
    for sid, os_ in o["seams"].items():
        e, r = se[sid], sr[sid]
        test.assertEqual(e["kind"], os_["kind"], sid)
        test.assertEqual((e["P"]["sheet"], e["Q"]["sheet"]), (os_["P"], os_["Q"]), sid)
        test.assertEqual((e["P"]["chain"], e["Q"]["chain"]), (os_["P_chain"], os_["Q_chain"]), sid)
        test.assertEqual(e["gap_tolerance_q"], given[sid].get("gap_tolerance_q", 0), sid)
        test.assertLessEqual(abs(r["r_pos"] - os_["r_pos"]), os_["tol_pos"], sid)
        if os_["kind"] == "closing":
            test.assertLessEqual(abs(r["r_rot"] - os_["r_rot"]), os_["tol_rot"], sid)
            test.assertLessEqual(abs(r["tol_rot"] - os_["tol_rot"]), 1e-9 * os_["tol_rot"], sid)
        test.assertLessEqual(abs(r["tol_pos"] - os_["tol_pos"]), 1e-9 * os_["tol_pos"], sid)
        test.assertLessEqual(abs(r["M_e"] - os_["M_e"]), 1e-9 * os_["M_e"], sid)
        test.assertEqual(r["verdict"], os_["verdict"], sid)
        test.assertEqual(r["locally_dissolvable"], os_["locally_dissolvable"], sid)
        test.assertEqual(r["declared_dihedral"], given[sid]["dihedral"], sid)
        test.assertEqual(len(r["measured_dihedral"]), len(os_["measured"]), sid)
        for got, want in zip(r["measured_dihedral"], os_["measured"]):
            if want is None:
                test.assertIsNone(got, sid)
            else:
                test.assertLessEqual(abs(got - want), os_["depth_sum"] * ROT_STEP, sid)
    test.assertEqual(rep["closure"], o["closure"])
    for uid, g in o["placements"].items():
        f = placement(res, uid)
        band = (o["depth"][uid] + 1) * o["tau"]
        for verts in o["sheets"][uid]["posed"].values():
            for v in verts:
                test.assertLessEqual(orc.dist3(f(v), orc.g_apply(g, v)), band, uid)
    mine = impl_classes(test, res)
    test.assertEqual([(m, i) for m, i, _ in mine], [(c["members"], c["interior"]) for c in o["classes"]])
    for (_, _, total), c in zip(mine, o["classes"]):
        test.assertLessEqual(abs(total - c["total"]), FLAT_BAND)
    test.assertEqual(asm["chi"], o["chi"])
    test.assertEqual(edge_counts(res), o["edges"])
    sheets = {s["uid"]: s for s in asm["sheets"]}
    test.assertEqual([s["uid"] for s in asm["sheets"]], sorted(o["sheets"]))
    for uid, st in o["sheets"].items():
        s = sheets[uid]
        test.assertEqual(s["outline"], [orc.int_point_out(p) for p in st["ring"]], uid)
        test.assertEqual([[orc.point(p) for p in ring] for ring in s["faces"]], sorted(st["faces"].values()), uid)
        test.assertEqual(sorted((tuple(orc.point(p) for p in c["endpoints"]), c["assignment"]) for c in s["creases"]),
                         sorted(st["creases"]), uid)
        test.assertEqual(s["intervals"], st["intervals"], uid)
        test.assertRegex(s["geometry_digest"], "^[0-9a-f]{64}$")
    return o


def check_compose_against_oracle(test, stations, plan, res):
    """The generated assemble input equals the one rebuilt from oracle H and the M3 chart (CH, OP), then QP,
    RES, TOP and ANG on the assembly."""
    want = orc.compose_oracle(stations, plan)["input"]
    got = res["assembly_input"]
    test.assertEqual(got["root"], want["root"])
    gs, ws = {s["uid"]: s for s in got["sheets"]}, {s["uid"]: s for s in want["sheets"]}
    test.assertEqual(sorted(gs), sorted(ws))
    for uid, w in ws.items():
        g = gs[uid]
        test.assertEqual(orc.canonical_ring([orc.point(p) for p in g["outline"]]),
                         orc.canonical_ring([orc.point(p) for p in w["outline"]]), uid)
        test.assertEqual(g.get("creases", []), w["creases"], uid)
        angle_key = lambda a: (sorted(orc.point(p) for p in a["endpoints"]), a["angle"])
        test.assertEqual(sorted(map(angle_key, g.get("angles", []))), sorted(map(angle_key, w["angles"])), uid)
    gseams, wseams = {e["id"]: e for e in got["seams"]}, {e["id"]: e for e in want["seams"]}
    test.assertEqual(sorted(gseams), sorted(wseams))
    for sid, w in wseams.items():
        g = gseams[sid]
        test.assertEqual([s["chain"] for s in orc.canonical_sides(g)], [s["chain"] for s in orc.canonical_sides(w)], sid)
        test.assertLessEqual(abs(g["dihedral"] - w["dihedral"]), 1e-9, sid)
        test.assertEqual(g.get("gap_tolerance_q", 0), w.get("gap_tolerance_q", 0), sid)
    return check_against_oracle(test, got, res)


def compose(test, stations, plan):
    return run(test, m3.compose_o1, stations, plan)


def assemble(test, inp):
    return run(test, m3.assemble, inp)


def seam_of_kind(res, kind):
    return [sid for sid, e in seam_exact(res).items() if e["kind"] == kind]


def declared(res, sid):
    return seam_report(res)[sid]["declared_dihedral"]


def interior_totals(test, res):
    return [t for _, interior, t in impl_classes(test, res) if interior]


# ------------------------------------------------------------------ inputs built by the tests

SIGNED_PERMUTATIONS = []
for _perm in ((0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)):
    for _signs in ((1, 1, 1), (1, 1, -1), (1, -1, 1), (1, -1, -1), (-1, 1, 1), (-1, 1, -1), (-1, -1, 1), (-1, -1, -1)):
        _m = [[0] * 3 for _ in range(3)]
        for _i in range(3):
            _m[_i][_perm[_i]] = _signs[_i]
        _det = (_m[0][0] * (_m[1][1] * _m[2][2] - _m[1][2] * _m[2][1]) - _m[0][1] * (_m[1][0] * _m[2][2] - _m[1][2] * _m[2][0])
                + _m[0][2] * (_m[1][0] * _m[2][1] - _m[1][1] * _m[2][0]))
        if _det == 1 and _m != [[1, 0, 0], [0, 1, 0], [0, 0, 1]]:
            SIGNED_PERMUTATIONS.append(_m)


def rerooted(inp, s, shift=(1234567, -2345678, 3456789)):
    """R0 -> S R0 and t0 -> S t0 + shift, exactly (P4)."""
    out = deep(inp)
    r0 = [[orc.rat(c) for c in row] for row in out["root"]["rotation"]]
    out["root"]["rotation"] = [[orc.rat_out(sum(s[i][k] * r0[k][j] for k in range(3))) for j in range(3)] for i in range(3)]
    t0 = out["root"]["translation"]
    out["root"]["translation"] = [sum(s[i][k] * t0[k] for k in range(3)) + shift[i] for i in range(3)]
    return out


def recipe_in_order(outline, creases, order):
    """The same creases inserted in another order, with the O2 face ids that order produces (found with the
    independent replay of oracles_m3; input building only)."""
    recipe = []
    for i in order:
        c = creases[i]
        rep = orc.replay(outline, recipe)
        p, q = orc.point(c["p"]), orc.point(c["q"])
        fid = [f for f, ring in sorted(rep["faces"].items())
               if any(orc.cross(p, q, v) > 0 for v in ring) and any(orc.cross(p, q, v) < 0 for v in ring)][0]
        recipe.append(dict(c, face=fid))
    return recipe


def permuted(inp, rng):
    """One random allowed input permutation of contract 9."""
    out = deep(inp)
    rng.shuffle(out["sheets"])
    rng.shuffle(out["seams"])
    for e in out["seams"]:
        if rng.random() < 0.5:
            e["a"], e["b"] = e["b"], e["a"]
    for s in out["sheets"]:
        k = rng.randrange(len(s["outline"]))
        ring = s["outline"][k:] + s["outline"][:k]
        if rng.random() < 0.5:
            ring.reverse()
        if len(s.get("creases", [])) > 1:
            order = list(range(len(s["creases"])))
            rng.shuffle(order)
            s["creases"] = recipe_in_order(s["outline"], s["creases"], order)
        s["outline"] = ring
    return out


def tri_id(uid, a, b):
    return {"sheet": uid, "edge": [[a[0] * M, a[1] * M], [b[0] * M, b[1] * M]], "t": [[0, 1], [1, 1]]}


def gen_too_many_sheets(n=257):
    tri = [[0, 0], [M, 0], [0, M]]
    names = ["T%03d" % i for i in range(n)]
    sheets = [{"uid": u, "outline": tri, "creases": [], "angles": []} for u in names]
    seams = [{"id": "c%03d" % i, "a": {"sheet": names[i], "chain": [tri_id(names[i], (0, 0), (1, 0))]},
              "b": {"sheet": names[i + 1], "chain": [tri_id(names[i + 1], (0, 1), (0, 0))]}, "dihedral": -90}
             for i in range(n - 1)]
    ident = [[[1, 1], [0, 1], [0, 1]], [[0, 1], [1, 1], [0, 1]], [[0, 1], [0, 1], [1, 1]]]
    return {"version": "m3-assembly-v1", "sheets": sheets, "root": {"sheet": names[0], "rotation": ident, "translation": [0, 0, 0]},
            "seams": seams}


def gen_too_many_seams(n=1025):
    names = ["K%02d" % i for i in range(17)]
    outline = [[0, 0], [65 * M, 0], [65 * M, M], [0, M]]
    creases = [{"face": "F" + ".b" * (k - 1), "p": [k * M, 0], "q": [k * M, M], "assignment": "mountain"} for k in range(1, 65)]
    sheets = [{"uid": u, "outline": outline, "creases": creases, "angles": []} for u in names]

    def iv(uid, edge, k):
        return {"sheet": uid, "edge": edge, "t": [orc.rat_out(Fraction(k, 65)), orc.rat_out(Fraction(k + 1, 65))]}

    seams = []
    for j in range(n):
        s, k = j // 65, j % 65
        seams.append({"id": "m%04d" % j, "a": {"sheet": names[s], "chain": [iv(names[s], [[65 * M, M], [0, M]], k)]},
                      "b": {"sheet": names[s + 1], "chain": [iv(names[s + 1], [[0, 0], [65 * M, 0]], 64 - k)]}, "dihedral": 0})
    ident = [[[1, 1], [0, 1], [0, 1]], [[0, 1], [1, 1], [0, 1]], [[0, 1], [0, 1], [1, 1]]]
    return {"version": "m3-assembly-v1", "sheets": sheets, "root": {"sheet": names[0], "rotation": ident, "translation": [0, 0, 0]},
            "seams": seams}


def gen_chain_too_long(n=1025):
    vecs = []
    span = 1
    while len(vecs) < 512:
        cand = [(x, y) for x in range(-span, span + 1) for y in range(0, span + 1)
                if max(abs(x), abs(y)) == span and math.gcd(abs(x), abs(y)) == 1 and (y > 0 or x > 0)]
        cand.sort(key=lambda v: math.atan2(v[1], v[0]))
        vecs.extend(cand[:512 - len(vecs)])
        span += 1
    edges = sorted(vecs + [(-x, -y) for x, y in vecs], key=lambda v: math.atan2(v[1], v[0]) % (2 * math.pi))
    verts = [(0, 0)]
    for x, y in edges[:-1]:
        verts.append((verts[-1][0] + 2000 * x, verts[-1][1] + 2000 * y))
    mid = lambda i: [(verts[i][0] + verts[(i + 1) % 1024][0]) // 2, (verts[i][1] + verts[(i + 1) % 1024][1]) // 2]
    p, q = mid(0), mid(512)
    a_sheet = {"uid": "A", "outline": [list(v) for v in verts], "creases": [{"face": "F", "p": p, "q": q, "assignment": "valley"}], "angles": []}
    b_sheet = {"uid": "B", "outline": [[-x, y] for x, y in verts],
               "creases": [{"face": "F", "p": [-p[0], p[1]], "q": [-q[0], q[1]], "assignment": "valley"}], "angles": []}
    st = orc.sheet_state(a_sheet)
    chain_a = orc.interval_ids("A", st["ring"], st["extra"])[:n]

    def mirror(iid):
        (ax, ay), (bx, by) = iid["edge"]
        t0, t1 = orc.rat(iid["t"][0]), orc.rat(iid["t"][1])
        return {"sheet": "B", "edge": [[-bx, by], [-ax, ay]], "t": [orc.rat_out(1 - t1), orc.rat_out(1 - t0)]}

    chain_b = [mirror(i) for i in reversed(chain_a)]
    ident = [[[1, 1], [0, 1], [0, 1]], [[0, 1], [1, 1], [0, 1]], [[0, 1], [0, 1], [1, 1]]]
    return {"version": "m3-assembly-v1", "sheets": [a_sheet, b_sheet], "root": {"sheet": "A", "rotation": ident, "translation": [0, 0, 0]},
            "seams": [{"id": "w", "a": {"sheet": "A", "chain": chain_a}, "b": {"sheet": "B", "chain": chain_b}, "dihedral": 0}]}


def control_input(c):
    """A negative control's input; NaN and infinity are not JSON, so they are set here."""
    if "input" in c:
        return deep(c["input"])
    inp = deep(fx(c["base"])["input"])
    path, value = (c["nan_at"], float("nan")) if "nan_at" in c else (c["inf_at"], float("inf"))
    node = inp
    for k in path[:-1]:
        node = node[k]
    node[path[-1]] = value
    return inp


CLOSED_SYNTHETIC = ["Y2.a", "Y2.b", "Y3.a", "Y4.b", "Y4.a_gap_closed", "Y6"]
CLOSED_COMPOSED = [("H1", "plan"), ("H2", "plan"), ("H2prime", "plan"), ("H3", "plan"), ("H4", "plan"), ("H4", "creases_plan"),
                   ("H5", "plan"), ("H6", "a.plan"), ("H7", "second.plan")]


def composed(name, plan_path="plan"):
    return fx(name)["stations"], fx(name + "." + plan_path)


def assert_code(test, res, c):
    """Exactly the control's error and nothing else (P6)."""
    err = error(res)
    test.assertEqual(set(res), {"ok", "error"})
    test.assertEqual(err["code"], c["code"], err.get("detail"))
    if c["code"] == "operator-rejected":
        test.assertEqual(set(err), {"code", "detail", "operator", "cause"})
        if "operator" in c:
            test.assertEqual((err["operator"], err["cause"]), (c["operator"], c["cause"]))
    else:
        test.assertEqual(set(err), {"code", "detail"})


# ================================================================== section 11.1 Y1: identity

class Identity(unittest.TestCase):
    def sheets(self):
        y = FX["Y1"]
        return o2_sheet(y["outline"], y["order_a"][:1]), o2_sheet(y["outline"], y["order_a"]), o2_sheet(y["outline"], y["order_b"])

    def test_y1_bottom_edge_intervals_are_two_thirds_then_thirds(self):
        first, after, _ = self.sheets()
        for sh, key in ((first, "bottom_t_before"), (after, "bottom_t_after")):
            ids = ok(run(self, m3.sheet_boundary, "S", sh))["intervals"]
            self.assertEqual([i["t"] for i in ids if i["edge"] == FX["Y1"]["bottom_edge"]], FX["Y1"][key])

    def test_y1_sheet_boundary_lists_every_interval_in_boundary_order_as_oracle_bi(self):
        first, after, _ = self.sheets()
        for sh, key in ((first, "boundary_before"), (after, "boundary_after")):
            ids = ok(run(self, m3.sheet_boundary, "S", sh))["intervals"]
            self.assertEqual(ids, FX["Y1"][key])
            ring, extra = bi_of(sh)
            self.assertEqual(ids, orc.interval_ids("S", ring, extra))

    def test_y1_remap_keeps_the_far_interval_with_the_same_id_and_splits_the_crossed_one(self):
        first, after, _ = self.sheets()
        res = ok(run(self, m3.remap_boundary, "S", first, after))
        self.assertEqual(id_set(res["kept"]), id_set(FX["Y1"]["remap_kept"]))
        self.assertEqual(split_map(res["split"]), split_map(FX["Y1"]["remap_split"]))
        new_ids = ok(run(self, m3.sheet_boundary, "S", after))["intervals"]
        for kept in res["kept"]:
            self.assertIn(json.dumps(kept, sort_keys=True), {json.dumps(i, sort_keys=True) for i in new_ids})

    def test_y1_the_other_insertion_order_gives_the_same_interval_ids(self):
        _, a, b = self.sheets()
        self.assertEqual(ok(run(self, m3.sheet_boundary, "S", b))["intervals"], ok(run(self, m3.sheet_boundary, "S", a))["intervals"])

    def test_sheet_boundary_does_not_depend_on_outline_rotation_or_orientation(self):
        y = FX["Y1"]
        base = ok(run(self, m3.sheet_boundary, "S", o2_sheet(y["outline"], y["order_a"])))["intervals"]
        for outline in (y["outline"][2:] + y["outline"][:2], list(reversed(y["outline"]))):
            self.assertEqual(ok(run(self, m3.sheet_boundary, "S", o2_sheet(outline, y["order_a"])))["intervals"], base)

    def test_y1_a_seam_on_a_split_interval_is_stale_and_names_its_children(self):
        c = FX["Y1"]["stale_seam"]
        res = assemble(self, c["input"])
        assert_code(self, res, c)
        self.assertTrue(mentions(error(res)["detail"], c["children"]), error(res)["detail"])

    def test_y1_a_union_never_current_is_stale_regression_review_finding_13(self):
        c = FX["Y1"]["never_current_union"]
        res = assemble(self, c["input"])
        assert_code(self, res, c)
        self.assertTrue(mentions(error(res)["detail"], c["children"]), error(res)["detail"])

    def test_remap_to_another_outline_is_not_a_refinement(self):
        first, _, _ = self.sheets()
        other = o2_sheet([[0, 0], [6 * M, 0], [6 * M, 7 * M], [0, 7 * M]], FX["Y1"]["order_a"][:1])
        self.assertEqual(code_of(run(self, m3.remap_boundary, "S", first, other)), "not-a-refinement")

    def test_remap_that_loses_a_breakpoint_is_not_a_refinement(self):
        first, after, _ = self.sheets()
        self.assertEqual(code_of(run(self, m3.remap_boundary, "S", after, first)), "not-a-refinement")


# ================================================================== section 11.1 Y2-Y6: synthetic assemblies

class SyntheticAssemblies(unittest.TestCase):
    def test_y2a_cube_corner_closes_with_tree_seams_s12_s31_and_closing_seam_s23(self):
        f = fx("Y2.a")
        res = ok(assemble(self, f["input"]))
        self.assertEqual(res["report"]["closure"], "closed")
        self.assertEqual({sid: e["kind"] for sid, e in seam_exact(res).items()}, f["kinds"])
        self.assertEqual({sid: e["P"]["sheet"] for sid, e in seam_exact(res).items()}, f["canonical_P"])
        self.assertEqual([[e["sheet"], e["depth"], e["seam"]] for e in res["assembly"]["tree"]], f["tree"])
        for r in seam_report(res).values():
            self.assertEqual(r["verdict"], "closed")
            for m in r["measured_dihedral"]:
                self.assertLessEqual(abs(m - f["measured_dihedral_deg"]["value"]), ANGLE_BAND)
        check_against_oracle(self, f["input"], res)

    def test_y2a_places_the_triangles_at_the_closed_form_coordinates(self):
        f = fx("Y2.a")
        res = ok(assemble(self, f["input"]))
        tau = res["report"]["tau"]
        depth = {e["sheet"]: e["depth"] for e in res["assembly"]["tree"]}
        for uid, want in f["placed_L"].items():
            g = placement(res, uid)
            for p, w in zip(f["rest_points"], want):
                self.assertLessEqual(orc.dist3(g((p[0] / M, p[1] / M, 0.0)), tuple(w)), (depth[uid] + 1) * tau, uid)

    def test_y2a_has_one_interior_apex_of_270_degrees_three_boundary_corners_of_90_and_chi_1(self):
        f = fx("Y2.a")
        res = ok(assemble(self, f["input"]))
        classes = impl_classes(self, res)
        self.assertEqual(len(classes), f["classes"])
        interior = [t for _, i, t in classes if i]
        boundary = [t for _, i, t in classes if not i]
        self.assertEqual(len(interior), 1)
        self.assertLessEqual(abs(interior[0] - f["interior_totals_deg"][0]["value"]), ANGLE_BAND)
        self.assertEqual(len(boundary), 3)
        for t in boundary:
            self.assertLessEqual(abs(t - 90.0), ANGLE_BAND)
        self.assertEqual((res["assembly"]["chi"], edge_counts(res)), (f["chi"], f["edges"]))

    def test_y2b_mirror_corner_with_fronts_inward_closes(self):
        f = fx("Y2.b")
        res = ok(assemble(self, f["input"]))
        self.assertEqual(res["report"]["closure"], "closed")
        for r in seam_report(res).values():
            for m in r["measured_dihedral"]:
                self.assertLessEqual(abs(m - f["measured_dihedral_deg"]["value"]), ANGLE_BAND)
        check_against_oracle(self, f["input"], res)

    def test_y2c_flat_corner_is_open_with_root2_and_90_degrees_on_s23(self):
        f = fx("Y2.c")
        res = ok(assemble(self, f["input"]))
        self.assertEqual(res["report"]["closure"], "open")
        r = seam_report(res)[f["closing_seam"]]
        self.assertEqual(seam_exact(res)[f["closing_seam"]]["kind"], "closing")
        self.assertLessEqual(abs(r["r_pos"] - f["r_pos_L"]["value"]), r["tol_pos"])
        self.assertLessEqual(abs(r["r_rot"] - f["r_rot_deg"]["value"]), ANGLE_BAND)
        self.assertEqual(r["verdict"], "open")
        check_against_oracle(self, f["input"], res)

    def test_y2_declared_angles_do_not_enter_the_exact_part_or_the_digest(self):
        parts = [ok(assemble(self, fx("Y2." + k)["input"]))["assembly"] for k in "abc"]
        self.assertEqual(len({m3.canonical_json(p) for p in parts}), 1)
        self.assertEqual(len({m3.digest(p) for p in parts}), 1)

    def test_y2a_translated_by_1000_l_stays_judged_and_closed_regression_review_finding_5(self):
        f = fx("Y2.translated_1000L")
        res = ok(assemble(self, f["input"]))
        self.assertEqual(res["report"]["closure"], "closed")
        o = check_against_oracle(self, f["input"], res)
        self.assertTrue(o["seams"]["s23"]["judged"])
        self.assertEqual(seam_report(res)["s23"]["M_e"], 1.0)

    def test_y3a_tube_self_seam_closes_with_chi_0(self):
        f = fx("Y3.a")
        res = ok(assemble(self, f["input"]))
        self.assertEqual(res["report"]["closure"], "closed")
        self.assertEqual(seam_exact(res)["self"]["kind"], "closing")
        self.assertEqual((res["assembly"]["chi"], edge_counts(res), len(res["assembly"]["classes"])), (f["chi"], f["edges"], f["classes"]))
        check_against_oracle(self, f["input"], res)

    def test_y3a_posed_faces_are_the_2_by_1_rectangles_of_f2(self):
        f = fx("Y3.a")
        res = ok(assemble(self, f["input"]))
        o = check_against_oracle(self, f["input"], res)
        g = placement(res, "R")
        for verts in o["sheets"]["R"]["posed"].values():
            w = [g(v) for v in verts]
            d = sorted(orc.dist3(w[i], w[j]) for i in range(4) for j in range(i + 1, 4))
            for got, want in zip(d, f["face_pairwise_L"]["value"]):
                self.assertLessEqual(abs(got - want), 2 * res["report"]["tau"])

    def test_y3b_one_crease_at_minus_80_opens_the_tube_by_4_sin_5_and_10_degrees(self):
        f = fx("Y3.b")
        res = ok(assemble(self, f["input"]))
        self.assertEqual(res["report"]["closure"], "open")
        r = seam_report(res)["self"]
        self.assertLessEqual(abs(r["r_pos"] - f["r_pos_L"]["value"]), r["tol_pos"])
        self.assertLessEqual(abs(r["r_rot"] - f["r_rot_deg"]["value"]), ANGLE_BAND)
        check_against_oracle(self, f["input"], res)

    def test_y3_every_commuting_insertion_order_gives_the_same_exact_part_regression_review_finding_2(self):
        base = fx("Y3.a")["input"]
        ref = ok(assemble(self, base))["assembly"]
        sheet = base["sheets"][0]
        for order in ((0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0)):
            for outline in (sheet["outline"], list(reversed(sheet["outline"]))):
                inp = deep(base)
                inp["sheets"][0]["creases"] = recipe_in_order(sheet["outline"], sheet["creases"], order)
                inp["sheets"][0]["outline"] = outline
                got = ok(assemble(self, inp))["assembly"]
                self.assertEqual(m3.canonical_json(got), m3.canonical_json(ref), order)

    def test_y4a_equal_lengths_bent_against_straight_is_an_open_tree_seam_at_2_root2(self):
        f = fx("Y4.a")
        res = ok(assemble(self, f["input"]))
        self.assertEqual(res["report"]["closure"], "open")
        self.assertEqual(seam_exact(res)["s"]["kind"], f["kind"])
        r = seam_report(res)["s"]
        self.assertLessEqual(abs(r["r_pos"] - f["r_pos_L"]["value"]), r["tol_pos"])
        check_against_oracle(self, f["input"], res)

    def test_y4a_gap_of_2828428_q_closes_and_2828427_q_stays_open(self):
        for key, closure in (("a_gap_closed", "closed"), ("a_gap_open", "open")):
            f = fx("Y4." + key)
            res = ok(assemble(self, f["input"]))
            self.assertEqual(res["report"]["closure"], f["closure"], key)
            self.assertEqual(res["report"]["closure"], closure, key)
            self.assertEqual(seam_exact(res)["s"]["tolerance_source"], f["input"]["seams"][0]["tolerance_source"])
            check_against_oracle(self, f["input"], res)

    def test_y4b_crease_at_90_bends_the_straight_chain_and_closes_at_plus_90(self):
        f = fx("Y4.b")
        res = ok(assemble(self, f["input"]))
        self.assertEqual(res["report"]["closure"], "closed")
        r = seam_report(res)["s"]
        self.assertEqual(len(r["measured_dihedral"]), 2)
        for m in r["measured_dihedral"]:
            self.assertLessEqual(abs(m - f["measured_dihedral_deg"]["value"]), ANGLE_BAND)
        check_against_oracle(self, f["input"], res)

    def test_y4c_bent_against_bent_is_open_at_4_l_regression_review_finding_1(self):
        f = fx("Y4.c")
        res = ok(assemble(self, f["input"]))
        self.assertEqual(res["report"]["closure"], "open")
        r = seam_report(res)["s"]
        self.assertLessEqual(abs(r["r_pos"] - f["r_pos_L"]["value"]), r["tol_pos"])
        check_against_oracle(self, f["input"], res)

    def test_y5_collinear_closing_seam_passes_position_and_fails_rotation_by_30_degrees(self):
        f = fx("Y5")
        res = ok(assemble(self, f["input"]))
        self.assertEqual(res["report"]["closure"], "open")
        r = seam_report(res)[f["closing_seam"]]
        self.assertLessEqual(r["r_pos"], r["tol_pos"])
        self.assertLessEqual(abs(r["r_rot"] - f["r_rot_deg"]["value"]), ANGLE_BAND)
        self.assertEqual(r["verdict"], "open")
        check_against_oracle(self, f["input"], res)

    def test_y6_flat_frame_closes_every_seam_locally_dissolvable_no_interior_class_chi_0(self):
        f = fx("Y6")
        res = ok(assemble(self, f["input"]))
        self.assertEqual(res["report"]["closure"], "closed")
        self.assertEqual({sid: e["kind"] for sid, e in seam_exact(res).items()}, f["kinds"])
        self.assertEqual({sid: r["locally_dissolvable"] for sid, r in seam_report(res).items()}, f["locally_dissolvable"])
        classes = impl_classes(self, res)
        self.assertEqual(sum(1 for _, i, _ in classes if i), f["interior_classes"])
        self.assertEqual(len(classes), f["classes"])
        for _, _, t in classes:
            self.assertTrue(min(abs(t - f["totals_deg"]["outer"]["value"]), abs(t - f["totals_deg"]["inner"]["value"])) <= ANGLE_BAND, t)
        self.assertEqual((res["assembly"]["chi"], edge_counts(res)), (f["chi"], f["edges"]))
        check_against_oracle(self, f["input"], res)

    def test_y7c_sign_flipped_dihedrals_are_open_with_a_half_turn(self):
        f = fx("Y7.c")
        res = ok(assemble(self, f["input"]))
        self.assertEqual(res["report"]["closure"], "open")
        r = seam_report(res)[f["closing_seam"]]
        self.assertLessEqual(abs(r["r_rot"] - f["r_rot_deg"]["value"]), ANGLE_BAND)
        check_against_oracle(self, f["input"], res)

    def test_rotation_denominators_above_1e9_are_accepted_regression_review_finding_7(self):
        f = FX["rotation_denominators_above_1e9"]
        res = ok(assemble(self, f["input"]))
        self.assertEqual(res["report"]["closure"], f["closure"])
        check_against_oracle(self, f["input"], res)

    def test_digest_is_sha256_of_the_canonical_json_of_the_exact_part(self):
        part = ok(assemble(self, fx("Y3.a")["input"]))["assembly"]
        canon = json.dumps(part, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        self.assertEqual(m3.canonical_json(part), canon)
        self.assertEqual(m3.digest(part), hashlib.sha256(canon.encode("ascii")).hexdigest())


# ================================================================== negative controls (sections 8, 11.1 Y7-Y9, 12.3)

class NegativeControls(unittest.TestCase):
    def check(self, c):
        res = assemble(self, control_input(c))
        assert_code(self, res, c)
        return res

    def test_y7a_reflected_root_is_improper_rotation(self):
        self.check(fx("Y7.a"))

    def test_y7b_two_interval_chain_against_boundary_order_is_chain_order_regression_review_finding_3(self):
        self.check(fx("Y7.b"))

    def test_y8a_a_fourth_seam_reusing_s12s_interval_is_boundary_reused(self):
        self.check(fx("Y8.a"))

    def test_y8a_boundary_reused_names_seam_s4_in_its_detail(self):
        res = self.check(fx("Y8.a"))
        self.assertIn(fx("Y8.a")["seam"], json.dumps(error(res)["detail"]))

    def test_y8b_self_seam_with_the_same_interval_on_both_sides_is_boundary_reused(self):
        self.check(fx("Y8.b"))

    def test_y8c_forward_chain_past_the_whole_loop_is_boundary_reused_regression_review_finding_4(self):
        self.check(fx("Y8.c"))

    def test_y8d_chain_with_a_gap_is_chain_discontinuous(self):
        self.check(fx("Y8.d"))

    def test_y8e_empty_interval_is_invalid_boundary_id(self):
        self.check(fx("Y8.e"))

    def test_y8f_endpoint_that_is_not_a_breakpoint_is_invalid_boundary_id(self):
        self.check(fx("Y8.f"))

    def test_y9a_differing_subdivisions_are_count_mismatch(self):
        self.check(fx("Y9.a"))

    def test_y9b_one_quantum_longer_edge_is_length_mismatch(self):
        self.check(fx("Y9.b"))

    def test_malformed_inputs_are_malformed_input(self):
        for name, c in sorted(FX["controls"].items()):
            if name.startswith("malformed"):
                with self.subTest(name):
                    self.check(c)

    def test_bounds_on_gap_translation_and_rotation_entries_are_out_of_bounds(self):
        for name in ("oob_gap", "oob_translation", "oob_rotation_entries"):
            with self.subTest(name):
                self.check(FX["controls"][name])

    def test_257_sheets_are_out_of_bounds_and_256_are_not_the_only_cause(self):
        inp = gen_too_many_sheets()
        self.assertIsNone(orc.classify_assembly(inp, bounds=False))
        assert_code(self, assemble(self, inp), FX["generated"]["too_many_sheets"])

    def test_1025_seams_are_out_of_bounds(self):
        inp = gen_too_many_seams()
        self.assertIsNone(orc.classify_assembly(inp, bounds=False))
        assert_code(self, assemble(self, inp), FX["generated"]["too_many_seams"])

    def test_a_1025_interval_chain_is_out_of_bounds(self):
        inp = gen_chain_too_long()
        self.assertEqual(len(inp["seams"][0]["a"]["chain"]), 1025)
        self.assertIsNone(orc.classify_assembly(inp, bounds=False))
        assert_code(self, assemble(self, inp), FX["generated"]["chain_too_long"])

    def test_a_repeated_uid_is_duplicate_sheet(self):
        self.check(FX["controls"]["duplicate_sheet"])

    def test_o2_rejections_of_make_sheet_insertion_and_pose_are_operator_rejected_with_the_o2_cause(self):
        for name in ("o2_make_sheet", "o2_insertion", "o2_pose_assignment", "o2_pose_angle_range"):
            with self.subTest(name):
                self.check(FX["controls"][name])

    def test_an_angle_naming_no_crease_is_unknown_crease(self):
        self.check(FX["controls"]["unknown_crease"])

    def test_unknown_root_and_unknown_seam_sheet_are_unknown_sheet(self):
        for name in ("unknown_root_sheet", "unknown_seam_sheet", "precedence_unknown_root_before_improper"):
            with self.subTest(name):
                self.check(FX["controls"][name])

    def test_reflection_and_non_orthogonal_root_rotation_are_improper_rotation(self):
        for name in ("improper_reflection", "improper_non_orthogonal"):
            with self.subTest(name):
                self.check(FX["controls"][name])

    def test_a_repeated_seam_id_is_duplicate_seam(self):
        self.check(FX["controls"]["duplicate_seam"])

    def test_reversed_edge_wrong_sheet_and_non_edge_ids_are_invalid_boundary_id_regression_review_finding_16(self):
        for name in ("invalid_reversed_edge", "invalid_wrong_sheet", "invalid_not_an_edge", "invalid_t_equal", "invalid_not_breakpoint"):
            with self.subTest(name):
                self.check(FX["controls"][name])

    def test_seam_theta_of_plus_and_minus_180_is_angle_out_of_range(self):
        for name in ("angle_plus_180", "angle_minus_180"):
            with self.subTest(name):
                self.check(FX["controls"][name])

    def test_an_unreached_sheet_is_disconnected_assembly(self):
        self.check(FX["controls"]["disconnected"])

    def test_precedence_i_out_of_bounds_gap_wins_over_an_unknown_sheet(self):
        self.check(FX["controls"]["precedence_i_oob_gap_and_unknown_sheet"])

    def test_precedence_ii_stale_id_wins_over_count_mismatch_on_the_same_seam(self):
        self.check(FX["controls"]["precedence_ii_stale_and_count"])

    def test_precedence_iii_chain_order_wins_over_length_mismatch(self):
        self.check(FX["controls"]["precedence_iii_chain_order_and_length"])

    def test_precedence_iv_seams_are_checked_seam_major_in_id_order(self):
        self.check(FX["controls"]["precedence_iv_seam_major_length_first"])
        self.check(FX["controls"]["precedence_iv_seam_major_reuse_later"])

    def test_every_assemble_control_returns_exactly_its_code_and_leaves_the_input_unchanged(self):
        for name, c in sorted(FX["controls"].items()):
            with self.subTest(name):
                self.check(c)


# ================================================================== section 11.2 H1-H8: compositions

def kind_counts(res):
    out = {}
    for sid in seam_exact(res):
        k = sid.split(":")[0]
        out[k] = out.get(k, 0) + 1
    return out


def direction_of(uid):
    parts = uid.split(":")
    return (int(parts[3]), int(parts[4]))


def canonical_chart(points):
    return orc.canonical_ring([orc.point(p) for p in points])


class Compositions(unittest.TestCase):
    def composed_ok(self, name, plan_path="plan"):
        st, pl = composed(name, plan_path)
        res = ok(compose(self, st, pl))
        check_compose_against_oracle(self, st, pl, res)
        return res

    def check_root(self, res, f):
        self.assertEqual(res["assembly"]["root"], {"sheet": f["root"], "rotation": f["root_rotation"], "translation": f["root_translation"]})

    def test_h1_box_closes_with_6_sheets_12_seams_at_minus_90_eight_corners_of_270_and_chi_2(self):
        f = FX["H1"]
        res = self.composed_ok("H1")
        self.assertEqual([s["uid"] for s in res["assembly"]["sheets"]], f["sheets"])
        self.assertEqual(kind_counts(res), f["seam_kinds"])
        for sid in seam_exact(res):
            self.assertLessEqual(abs(declared(res, sid) - f["dihedral_deg"]["value"]), ANGLE_BAND, sid)
        self.assertEqual(res["report"]["closure"], f["closure"])
        totals = interior_totals(self, res)
        self.assertEqual(len(totals), f["interior_classes"])
        for t in totals:
            self.assertLessEqual(abs(t - f["interior_total_deg"]["value"]), ANGLE_BAND)
        self.assertLessEqual(abs(sum(360.0 - t for t in totals) - f["defect_sum_deg"]["value"]), ANGLE_BAND)
        self.assertEqual(res["assembly"]["chi"], f["chi"])
        self.check_root(res, f)

    def test_h2_frustum_charts_dihedrals_totals_and_descartes_720(self):
        f = FX["H2"]
        res = self.composed_ok("H2")
        self.assertEqual([s["uid"] for s in res["assembly"]["sheets"]], f["sheets"])
        for s in res["assembly"]["sheets"]:
            if s["uid"].startswith("band"):
                self.assertEqual(canonical_chart(s["outline"]), canonical_chart(f["lateral_chart"]), s["uid"])
        for sid in seam_exact(res):
            want = (f["lateral_dihedral_deg"] if sid.startswith("lateral") else
                    f["bottom_cap_dihedral_deg"] if sid.endswith("|cap:0") else f["top_cap_dihedral_deg"])
            self.assertLessEqual(abs(declared(res, sid) - want["value"]), ANGLE_BAND, sid)
            for m in seam_report(res)[sid]["measured_dihedral"]:
                self.assertLessEqual(abs(m - want["value"]), ANGLE_BAND, sid)
        self.assertEqual(res["report"]["closure"], "closed")
        totals = sorted(interior_totals(self, res))
        self.assertEqual(len(totals), f["interior_classes"])
        for t, want in zip(totals, [f["total_A_deg"]] * 4 + [f["total_B_deg"]] * 4):
            self.assertLessEqual(abs(t - want["value"]), ANGLE_BAND)
        self.assertLessEqual(abs(sum(360.0 - t for t in totals) - 720.0), ANGLE_BAND)
        self.assertEqual(res["assembly"]["chi"], f["chi"])
        self.check_root(res, f)

    def test_h2_prime_without_caps_is_four_sheets_four_seams_closed_with_chi_0(self):
        f = FX["H2prime"]
        res = self.composed_ok("H2prime")
        self.assertEqual([s["uid"] for s in res["assembly"]["sheets"]], f["sheets"])
        self.assertEqual(len(seam_exact(res)), f["seams"])
        self.assertEqual((res["report"]["closure"], res["assembly"]["chi"]), (f["closure"], f["chi"]))

    def test_h3_waist_ring_seams_are_valley_at_acos_7_25_and_k_corners_total_483_855(self):
        f = FX["H3"]
        res = self.composed_ok("H3")
        self.assertEqual([s["uid"] for s in res["assembly"]["sheets"]], f["sheets"])
        self.assertEqual(kind_counts(res), f["seam_kinds"])
        for sid in seam_exact(res):
            want = f["ring_dihedral_deg"] if sid.startswith("ring") else f["lateral_dihedral_deg"]
            self.assertLessEqual(abs(declared(res, sid) - want["value"]), ANGLE_BAND, sid)
        for s in res["assembly"]["sheets"]:
            if s["uid"].startswith("band:4000000"):
                self.assertEqual(canonical_chart(s["outline"]), canonical_chart(f["upper_lateral_chart"]), s["uid"])
        self.assertEqual(res["report"]["closure"], "closed")
        totals = interior_totals(self, res)
        self.assertEqual(len(totals), f["k_classes"])
        for t in totals:
            self.assertLessEqual(abs(t - f["k_total_deg"]["value"]), ANGLE_BAND)
        self.assertEqual(res["assembly"]["chi"], f["chi"])

    def test_h4_on_path_ring_is_dissolved_and_the_exact_part_equals_the_single_band(self):
        f = FX["H4"]
        res = self.composed_ok("H4")
        single = ok(compose(self, f["single_band_stations"], f["plan"]))
        self.assertEqual(m3.canonical_json(res["assembly"]), m3.canonical_json(single["assembly"]))
        self.assertEqual(m3.digest(res["assembly"]), m3.digest(single["assembly"]))
        self.assertEqual([s["uid"] for s in res["assembly"]["sheets"]], f["sheets"])
        for s in res["assembly"]["sheets"]:
            self.assertEqual(canonical_chart(s["outline"]), canonical_chart(f["chart"]), s["uid"])
        station = r"(?<![0-9])%d(?![0-9])" % f["dissolved_station_z"]
        self.assertRegex(json.dumps(res["provenance"]), station)
        self.assertNotRegex(json.dumps(single["provenance"]), station)

    def test_h4_creases_on_the_dissolved_ring_line_stay_creases_and_make_two_interval_seams(self):
        f = FX["H4"]
        res = self.composed_ok("H4", "creases_plan")
        want = sorted(orc.point(p) for p in f["crease_endpoints"])
        for s in res["assembly"]["sheets"]:
            self.assertEqual([sorted(orc.point(p) for p in c["endpoints"]) for c in s["creases"]], [want], s["uid"])
        for sid, e in seam_exact(res).items():
            self.assertEqual((len(e["P"]["chain"]), len(e["Q"]["chain"])), (f["creased_lateral_chain_len"],) * 2, sid)
        self.assertEqual(res["report"]["closure"], "closed")

    def test_h5_mixed_ring_flat_y_seams_are_not_locally_dissolvable_and_k_corners_total_286_26(self):
        f = FX["H5"]
        res = self.composed_ok("H5")
        for s in res["assembly"]["sheets"]:
            n = direction_of(s["uid"])
            want = f["x_chart"] if n[1] == 0 else (f["y_chart_lower"] if s["uid"].startswith("band:0:") else f["y_chart_upper"])
            self.assertEqual(canonical_chart(s["outline"]), canonical_chart(want), s["uid"])
        for sid, e in seam_exact(res).items():
            if not sid.startswith("ring"):
                continue
            along_y = direction_of(e["P"]["sheet"])[0] == 0
            want = f["ring_y_dihedral_deg"] if along_y else f["ring_x_dihedral_deg"]
            self.assertLessEqual(abs(declared(res, sid) - want["value"]), ANGLE_BAND, sid)
            if along_y:
                self.assertIs(seam_report(res)[sid]["locally_dissolvable"], f["ring_y_locally_dissolvable"], sid)
        self.assertEqual(res["report"]["closure"], "closed")
        totals = interior_totals(self, res)
        self.assertEqual(len(totals), f["k_classes"])
        for t in totals:
            self.assertLessEqual(abs(t - f["k_total_deg"]["value"]), ANGLE_BAND)
        self.assertEqual(res["assembly"]["chi"], f["chi"])

    def test_h6a_a_flat_crease_in_a_face_is_kept_and_splits_the_area_exactly_in_half(self):
        f = FX["H6"]
        res = self.composed_ok("H6", "a.plan")
        self.assertEqual(res["report"]["closure"], "closed")
        s = [x for x in res["assembly"]["sheets"] if x["uid"] == f["sheet"]][0]
        self.assertEqual([(sorted(orc.point(p) for p in c["endpoints"]), c["assignment"]) for c in s["creases"]],
                         [(sorted(orc.point(p) for p in f["a"]["crease_endpoints"]), "valley")])
        areas = sorted(abs(orc.area2([orc.point(p) for p in ring])) / 2 for ring in s["faces"])
        self.assertEqual(areas, [orc.rat(a) for a in f["a"]["face_areas_q2"]])
        self.assertEqual(sum(areas), orc.rat(f["a"]["sheet_area_q2"]))
        self.assertEqual(canonical_chart(s["outline"]), canonical_chart(FX["H2"]["lateral_chart"]))

    def test_h6b_crease_at_20_degrees_opens_the_closing_seam_by_12_sin_10_and_20_degrees(self):
        f = FX["H6"]["b"]
        res = self.composed_ok("H6", "b.plan")
        self.assertEqual(res["report"]["closure"], "open")
        closing = seam_of_kind(res, "closing")
        self.assertEqual(len(closing), 1)
        r = seam_report(res)[closing[0]]
        self.assertLessEqual(abs(r["r_pos"] - f["r_pos_L"]["value"]), r["tol_pos"])
        self.assertLessEqual(abs(r["r_rot"] - f["r_rot_deg"]["value"]), ANGLE_BAND)

    def test_h7_one_sided_cap_crease_is_count_mismatch(self):
        f = FX["H7"]["first"]
        res = compose(self, FX["H7"]["stations"], f["plan"])
        assert_code(self, res, f)

    def test_h7_count_mismatch_names_the_first_failing_seam_by_id(self):
        f = FX["H7"]["first"]
        res = compose(self, FX["H7"]["stations"], f["plan"])
        self.assertIn(f["seam"], json.dumps(error(res)["detail"]))

    def test_h7_matched_segmentation_closes_and_only_the_four_y_wall_cap_seams_have_two_intervals(self):
        f = FX["H7"]["second"]
        res = self.composed_ok("H7", "second.plan")
        self.assertEqual(res["report"]["closure"], f["closure"])
        two = sorted(sid for sid, e in seam_exact(res).items() if len(e["P"]["chain"]) == 2 and len(e["Q"]["chain"]) == 2)
        self.assertEqual(two, f["two_interval_seams"])
        for sid, e in seam_exact(res).items():
            if sid not in two:
                self.assertEqual((len(e["P"]["chain"]), len(e["Q"]["chain"])), (1, 1), sid)

    def test_h8_rejections_return_their_codes(self):
        for k in "abcdefg":
            c = FX["H8"][k]
            with self.subTest(k):
                assert_code(self, compose(self, c["stations"], c["plan"]), c)

    def test_h8g_a_face_with_an_integer_chart_other_than_the_m3_chart_is_chart_not_admissible_regression_review_finding_12(self):
        c = FX["H8"]["g"]
        assert_code(self, compose(self, c["stations"], c["plan"]), c)

    def test_composition_controls_return_their_codes_in_contract_8_order(self):
        for name, c in sorted(FX["compose_controls"].items()):
            with self.subTest(name):
                assert_code(self, compose(self, c["stations"], c["plan"]), c)

    def test_an_admissible_chart_beyond_1e9_q_is_operator_rejected_by_o2_regression_review_finding_8(self):
        c = FX["compose_controls"]["o2_chart_out_of_bounds"]
        assert_code(self, compose(self, c["stations"], c["plan"]), c)

    def test_a_300_gon_prism_with_302_admissible_sheets_is_out_of_bounds_in_assembles_order(self):
        c = FX["compose_controls"]["too_many_sheets_300_gon_prism"]
        assert_code(self, compose(self, c["stations"], c["plan"]), c)

    def test_precedence_v_a_tilted_station_wins_over_a_non_admissible_face(self):
        c = FX["compose_controls"]["precedence_v_tilted_and_not_admissible"]
        assert_code(self, compose(self, c["stations"], c["plan"]), c)


# ================================================================== section 12.1 properties P1-P7

def random_convex(rng, max_vertices, span):
    """O2 Q1 outline: the exact hull of randint(3, 36) random points in +-span, kept if 3..max_vertices."""
    while True:
        pts = [(rng.randint(-span, span), rng.randint(-span, span)) for _ in range(rng.randint(3, 36))]
        h = orc.hull([(Fraction(x), Fraction(y)) for x, y in pts])
        if 3 <= len(h) <= max_vertices:
            return [[int(x), int(y)] for x, y in h]


def random_line_in(rng, ring, mode):
    xs = [int(v[0]) for v in ring]
    ys = [int(v[1]) for v in ring]
    cx, cy = (max(xs) + min(xs)) // 2, (max(ys) + min(ys)) // 2
    rx, ry = max(1, max(xs) - min(xs)), max(1, max(ys) - min(ys))
    box = lambda: [cx + rng.randint(-rx, rx), cy + rng.randint(-ry, ry)]
    ints = [[int(v[0]), int(v[1])] for v in ring if v[0].denominator == 1 and v[1].denominator == 1]
    p = ints[rng.randrange(len(ints))] if (mode == 1 and ints) else box()
    q = box()
    while q == p:
        q = box()
    return p, q


P7_BASES = ["Y2.a", "Y3.a", "Y4.a", "Y4.b", "Y4.c", "Y6"]
P7_LENGTH_BASES = ["Y2.a", "Y4.a", "Y4.c", "Y6"]


def p7_case(rng, i):
    """One seeded corruption of a valid fixture (contract 12.1 P7), by case index i mod 5: an id's t perturbed,
    a chain reversed, an interval duplicated, an interval dropped, a length changed by 1 q."""
    kind = i % 5
    inp = deep(fx(rng.choice(P7_LENGTH_BASES if kind == 4 else P7_BASES))["input"])
    sides = [(e, s) for e in inp["seams"] for s in ("a", "b")]
    if kind == 0:
        e, s = rng.choice(sides)
        chain = e[s]["chain"]
        j = rng.randrange(len(chain))
        iid = chain[j]
        state = orc.sheet_state([x for x in inp["sheets"] if x["uid"] == iid["sheet"]][0])
        _, a, b, t0, t1 = orc.id_parts(iid)
        ts = state["breakpoints"][(a, b)]
        modes = ["inner", "collapse"] + (["extend"] if t1 < 1 else []) + (["back"] if t0 > 0 else [])
        mode = rng.choice(modes)
        if mode == "inner":
            t0 = t0 + (t1 - t0) / 3
        elif mode == "collapse":
            t1 = t0
        elif mode == "extend":
            t1 = ts[ts.index(t1) + 1]
        else:
            t0 = ts[ts.index(t0) - 1]
        iid["t"] = [orc.rat_out(t0), orc.rat_out(t1)]
    elif kind == 1:
        long_sides = [x for x in sides if len(x[0][x[1]]["chain"]) > 1] or sides
        e, s = rng.choice(long_sides)
        e[s]["chain"].reverse()
    elif kind == 2 or (kind == 3 and not any(len(e[s]["chain"]) > 1 for e, s in sides)):
        e, s = rng.choice(sides)
        chain = e[s]["chain"]
        j = rng.randrange(len(chain))
        if rng.random() < 0.5:
            chain.insert(rng.randrange(len(chain) + 1), deep(chain[j]))
        else:
            other = "b" if s == "a" else "a"
            e[other] = {"sheet": e[s]["sheet"], "chain": [deep(chain[j])]}
    elif kind == 3:
        e, s = rng.choice([x for x in sides if len(x[0][x[1]]["chain"]) > 1])
        del e[s]["chain"][rng.randrange(len(e[s]["chain"]))]
    else:
        seamed = {e[s]["sheet"] for e, s in sides}
        sheet = rng.choice([x for x in inp["sheets"] if not x["creases"] and x["uid"] in seamed])
        k = rng.randrange(len(sheet["outline"]))
        old = list(sheet["outline"][k])
        dx, dy = rng.choice([(1, 0), (-1, 0), (0, 1), (0, -1)])
        new = [old[0] + dx, old[1] + dy]
        sheet["outline"][k] = new
        for e, s in sides:
            for iid in e[s]["chain"]:
                if iid["sheet"] == sheet["uid"]:
                    iid["edge"] = [new if p == old else p for p in iid["edge"]]
    return inp


class Properties(unittest.TestCase):
    def test_p1_random_insertions_keep_or_split_every_interval_id_exactly_as_oracle_bi(self):
        rng = random.Random(20261201)
        for case in range(100):
            sh = o2_sheet(random_convex(rng, 12, M))
            done = attempts = 0
            while done < 8 and attempts < 400:
                attempts += 1
                faces = {f["id"]: [orc.point(v) for v in f["vertices"]] for f in sh["faces"] if f["children"] is None}
                fid = sorted(faces)[rng.randrange(len(faces))]
                p, q = random_line_in(rng, faces[fid], attempts % 2)
                res = o2.insert_crease(sh, fid, p, q, rng.choice(["valley", "mountain"]))
                if not res["ok"]:
                    continue
                new = res["sheet"]
                done += 1
                old_ids = ok(run(self, m3.sheet_boundary, "S", sh))["intervals"]
                new_ids = ok(run(self, m3.sheet_boundary, "S", new))["intervals"]
                self.assertEqual(old_ids, orc.interval_ids("S", *bi_of(sh)))
                self.assertEqual(new_ids, orc.interval_ids("S", *bi_of(new)))
                got = ok(run(self, m3.remap_boundary, "S", sh, new))
                want = orc.remap("S", *bi_of(sh), *bi_of(new))
                self.assertEqual(id_set(got["kept"]), id_set(want["kept"]))
                self.assertEqual(split_map(got["split"]), split_map(want["split"]))
                current = {json.dumps(i, sort_keys=True) for i in new_ids}
                for kept in got["kept"]:
                    self.assertIn(json.dumps(kept, sort_keys=True), current)
                for s in got["split"]:
                    self.assertEqual(s["children"][0]["t"][0], s["id"]["t"][0])
                    self.assertEqual(s["children"][-1]["t"][1], s["id"]["t"][1])
                sh = new
            self.assertEqual(done, 8, case)

    def p2_bases(self):
        bases = {name: fx(name)["input"] for name in ("Y2.a", "Y3.a", "Y6")}
        for name, plan_path in (("H2", "plan"), ("H3", "plan"), ("H7", "second.plan")):
            st, pl = composed(name, plan_path)
            bases[name] = ok(compose(self, st, pl))["assembly_input"]
        return bases

    def assert_same(self, ref, inp, label):
        got = ok(assemble(self, inp))
        self.assertEqual(m3.canonical_json(got["assembly"]), m3.canonical_json(ref["assembly"]), label)
        self.assertEqual(verdicts(got), verdicts(ref), label)

    def test_p2_sheet_order_seam_order_side_swap_and_outline_rotation_and_orientation_keep_the_exact_part(self):
        for name, inp in sorted(self.p2_bases().items()):
            ref = ok(assemble(self, inp))
            variants = {"sheets reversed": dict(deep(inp), sheets=list(reversed(inp["sheets"]))),
                        "seams reversed": dict(deep(inp), seams=list(reversed(inp["seams"])))}
            swapped = deep(inp)
            for e in swapped["seams"]:
                e["a"], e["b"] = e["b"], e["a"]
            variants["sides swapped"] = swapped
            turned = deep(inp)
            for s in turned["sheets"]:
                s["outline"] = list(reversed(s["outline"][1:] + s["outline"][:1]))
            variants["outlines rotated and reversed"] = turned
            for label, v in variants.items():
                self.assert_same(ref, v, "%s: %s" % (name, label))

    def test_p2_fifty_random_permutations_keep_the_exact_part_and_the_verdicts(self):
        bases = self.p2_bases()
        refs = {name: ok(assemble(self, inp)) for name, inp in bases.items()}
        rng = random.Random(20261202)
        names = sorted(bases)
        for i in range(50):
            name = names[rng.randrange(len(names))]
            self.assert_same(refs[name], permuted(bases[name], rng), "%s #%d" % (name, i))

    def test_p2_station_order_and_vertex_rotation_do_not_change_the_composition(self):
        for name, plan_path in (("H2", "plan"), ("H3", "plan"), ("H7", "second.plan")):
            st, pl = composed(name, plan_path)
            ref = ok(compose(self, st, pl))
            moved = [dict(s, vertices=list(reversed(s["vertices"][1:] + s["vertices"][:1]))) for s in reversed(st)]
            got = ok(compose(self, moved, pl))
            self.assertEqual(m3.digest(got["assembly"]), m3.digest(ref["assembly"]), name)
            self.assertEqual(verdicts(got), verdicts(ref), name)

    def test_p3_the_digest_does_not_depend_on_the_hash_seed(self):
        script = ("import json, sys; sys.path.insert(0, %r); import m3;"
                  "fx = json.load(open(%r)); out = [];"
                  "names = ['Y2.a', 'Y2.b', 'Y2.c', 'Y3.a', 'Y3.b', 'Y4.a', 'Y4.b', 'Y4.c', 'Y4.a_gap_closed', 'Y5', 'Y6', 'Y7.c'];"
                  "get = lambda n: fx[n.split('.')[0]][n.split('.')[1]] if '.' in n else fx[n];"
                  "out += [m3.digest(m3.assemble(get(n)['input'])['assembly']) for n in names];"
                  "comp = [('H1', fx['H1']['plan']), ('H2', fx['H2']['plan']), ('H2prime', fx['H2prime']['plan']), ('H3', fx['H3']['plan']),"
                  "('H4', fx['H4']['plan']), ('H4', fx['H4']['creases_plan']), ('H5', fx['H5']['plan']), ('H6', fx['H6']['a']['plan']),"
                  "('H6', fx['H6']['b']['plan']), ('H7', fx['H7']['second']['plan'])];"
                  "out += [m3.digest(m3.compose_o1(fx[n]['stations'], p)['assembly']) for n, p in comp];"
                  "print(json.dumps(out))") % (HERE, os.path.join(HERE, "m3-fixtures.json"))
        outs = []
        for seed in ("0", "12345"):
            proc = subprocess.run([sys.executable, "-c", script], env=dict(os.environ, PYTHONHASHSEED=seed), capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr[-2000:])
            outs.append(proc.stdout)
        self.assertEqual(outs[0], outs[1])
        self.assertEqual(len(json.loads(outs[0])), 22)

    def test_p4_signed_permutation_roots_keep_every_verdict_and_residual_within_its_band(self):
        self.assertEqual(len(SIGNED_PERMUTATIONS), 23)
        cases = [(name, fx(name)["input"]) for name in CLOSED_SYNTHETIC]
        for name, plan_path in CLOSED_COMPOSED:
            st, pl = composed(name, plan_path)
            cases.append((name + ":" + plan_path, ok(compose(self, st, pl))["assembly_input"]))
        for name, inp in cases:
            ref = ok(assemble(self, inp))
            self.assertEqual(ref["report"]["closure"], "closed", name)
            for s in SIGNED_PERMUTATIONS:
                got = ok(assemble(self, rerooted(inp, s)))
                self.assertEqual(verdicts(got), verdicts(ref), (name, s))
                for sid, r in seam_report(got).items():
                    self.assertLessEqual(r["r_pos"], r["tol_pos"], (name, s, sid))
                    if seam_exact(got)[sid]["kind"] == "closing":
                        self.assertLessEqual(r["r_rot"], r["tol_rot"], (name, s, sid))

    def test_p5_zero_angle_compositions_reproduce_every_o1_vertex_within_d_plus_1_tau(self):
        for name in ("H1", "H2", "H3", "H4", "H5"):
            st, pl = composed(name)
            res = ok(compose(self, st, pl))
            oc = orc.compose_oracle(st, pl)
            allv = [v for face in oc["faces3d"].values() for v in face]
            diag = math.sqrt(sum((max(v[i] for v in allv) - min(v[i] for v in allv)) ** 2 for i in range(3))) / M
            tau = 1e-9 * max(1.0, diag)
            depth = {e["sheet"]: e["depth"] for e in res["assembly"]["tree"]}
            for s in res["assembly_input"]["sheets"]:
                uid = s["uid"]
                g = placement(res, uid)
                hit = set()
                for u, v in s["outline"]:
                    exact = tuple(int(c) for c in orc.chart_inverse(oc["charts"][uid], (Fraction(u), Fraction(v))))
                    self.assertIn(exact, oc["faces3d"][uid], (name, uid))
                    hit.add(exact)
                    got = g((u / M, v / M, 0.0))
                    self.assertLessEqual(orc.dist3(got, tuple(c / M for c in exact)), (depth[uid] + 1) * tau, (name, uid))
                self.assertEqual(hit, set(oc["faces3d"][uid]), (name, uid))

    def test_p6_every_control_returns_only_its_code_and_leaves_its_input_unchanged(self):
        assemble_controls = list(FX["controls"].values()) + [fx(n) for n in ("Y7.a", "Y7.b", "Y8.a", "Y8.b", "Y8.c", "Y8.d", "Y8.e", "Y8.f", "Y9.a", "Y9.b")]
        assemble_controls += [FX["Y1"]["stale_seam"], FX["Y1"]["never_current_union"]]
        for c in assemble_controls:
            assert_code(self, assemble(self, control_input(c)), c)
        compose_controls = list(FX["compose_controls"].values()) + list(FX["H8"].values())
        compose_controls.append(dict(FX["H7"]["first"], stations=FX["H7"]["stations"]))
        for c in compose_controls:
            assert_code(self, compose(self, c["stations"], c["plan"]), c)

    def test_p7_three_hundred_seeded_corruptions_return_the_oracle_classification(self):
        rng = random.Random(20261203)
        cases = [p7_case(rng, i) for i in range(300)]
        expected = [orc.classify_assembly(inp) for inp in cases]
        for inp, want in zip(cases, expected):
            res = assemble(self, inp)
            if want is None:
                ok(res)
            else:
                self.assertEqual(code_of(res), want)


# ================================================================== oracle against the closed forms (CF)

class OracleClosedForms(unittest.TestCase):
    """The independent oracles reproduce the hand-derived values of contract section 11 (CF). These tests do
    not call m3.py; they guard the fixtures and the oracles themselves."""

    def test_cf_oracle_bi_reproduces_y1_intervals_remap_and_stale_children(self):
        y = FX["Y1"]
        first = orc.replay(y["outline"], y["order_a"][:1])
        after = orc.replay(y["outline"], y["order_a"])
        other = orc.replay(y["outline"], y["order_b"])
        ex = lambda st: [e for ends, _ in st["creases"] for e in ends]
        self.assertEqual(orc.interval_ids("S", first["ring"], ex(first)), y["boundary_before"])
        self.assertEqual(orc.interval_ids("S", after["ring"], ex(after)), y["boundary_after"])
        self.assertEqual(orc.interval_ids("S", other["ring"], ex(other)), y["boundary_after"])
        rm = orc.remap("S", first["ring"], ex(first), after["ring"], ex(after))
        self.assertEqual(id_set(rm["kept"]), id_set(y["remap_kept"]))
        self.assertEqual(split_map(rm["split"]), split_map(y["remap_split"]))
        for key in ("stale_seam", "never_current_union"):
            c = y[key]
            iid = c["input"]["seams"][0]["a"]["chain"][0]
            self.assertEqual(orc.classify_id("S", after["ring"], ex(after), iid), ("stale", c["children"]))
            self.assertEqual(orc.classify_assembly(c["input"]), c["code"])

    def test_cf_oracle_reproduces_y2(self):
        f = fx("Y2.a")
        o = orc.assemble_oracle(f["input"])
        self.assertEqual(o["closure"], "closed")
        self.assertEqual({sid: s["kind"] for sid, s in o["seams"].items()}, f["kinds"])
        self.assertEqual({sid: s["P"] for sid, s in o["seams"].items()}, f["canonical_P"])
        self.assertEqual([[s, o["depth"][s], o["placed_by"][s]] for s in o["order"]], f["tree"])
        for uid, want in f["placed_L"].items():
            w = orc.world_vertices(o, uid)
            for p, x in zip(f["rest_points"], want):
                self.assertLessEqual(orc.dist3(w[orc.point(p)], tuple(x)), (o["depth"][uid] + 1) * o["tau"])
        self.assertEqual((len(o["classes"]), o["chi"], o["edges"]), (f["classes"], f["chi"], f["edges"]))
        interior = [c["total"] for c in o["classes"] if c["interior"]]
        self.assertEqual(len(interior), 1)
        self.assertLessEqual(abs(interior[0] - 270.0), ANGLE_BAND)
        for c in o["classes"]:
            self.assertEqual(c["corner_graph"], "cycle" if c["interior"] else "path")
        for s in o["seams"].values():
            self.assertLessEqual(abs(s["measured"][0] - f["measured_dihedral_deg"]["value"]), ANGLE_BAND)
        self.assertEqual(orc.assemble_oracle(fx("Y2.b")["input"])["closure"], "closed")
        c = fx("Y2.c")
        oc = orc.assemble_oracle(c["input"])
        s = oc["seams"][c["closing_seam"]]
        self.assertEqual((oc["closure"], s["kind"]), ("open", "closing"))
        self.assertLessEqual(abs(s["r_pos"] - c["r_pos_L"]["value"]), s["tol_pos"])
        self.assertLessEqual(abs(s["r_rot"] - c["r_rot_deg"]["value"]), ANGLE_BAND)
        self.assertEqual(orc.assemble_oracle(fx("Y2.translated_1000L")["input"])["closure"], "closed")

    def test_cf_oracle_reproduces_y3_tube_and_its_opening(self):
        f = fx("Y3.a")
        o = orc.assemble_oracle(f["input"])
        self.assertEqual((o["closure"], o["chi"], o["edges"], len(o["classes"])), ("closed", f["chi"], f["edges"], f["classes"]))
        for verts in o["sheets"]["R"]["posed"].values():
            w = [orc.g_apply(o["placements"]["R"], v) for v in verts]
            d = sorted(orc.dist3(w[i], w[j]) for i in range(4) for j in range(i + 1, 4))
            for got, want in zip(d, f["face_pairwise_L"]["value"]):
                self.assertLessEqual(abs(got - want), 2 * o["tau"])
        b = fx("Y3.b")
        ob = orc.assemble_oracle(b["input"])
        s = ob["seams"]["self"]
        self.assertEqual(ob["closure"], "open")
        self.assertLessEqual(abs(s["r_pos"] - b["r_pos_L"]["value"]), s["tol_pos"])
        self.assertLessEqual(abs(s["r_rot"] - b["r_rot_deg"]["value"]), ANGLE_BAND)

    def test_cf_oracle_reproduces_y4_y5_y6_and_y7c(self):
        a = fx("Y4.a")
        oa = orc.assemble_oracle(a["input"])
        self.assertEqual((oa["closure"], oa["seams"]["s"]["kind"]), ("open", "tree"))
        self.assertLessEqual(abs(oa["seams"]["s"]["r_pos"] - a["r_pos_L"]["value"]), oa["seams"]["s"]["tol_pos"])
        for key in ("a_gap_closed", "a_gap_open"):
            self.assertEqual(orc.assemble_oracle(fx("Y4." + key)["input"])["closure"], fx("Y4." + key)["closure"])
        b = orc.assemble_oracle(fx("Y4.b")["input"])
        self.assertEqual(b["closure"], "closed")
        for m in b["seams"]["s"]["measured"]:
            self.assertLessEqual(abs(m - 90.0), ANGLE_BAND)
        c = orc.assemble_oracle(fx("Y4.c")["input"])
        self.assertEqual(c["closure"], "open")
        self.assertLessEqual(abs(c["seams"]["s"]["r_pos"] - fx("Y4.c")["r_pos_L"]["value"]), c["seams"]["s"]["tol_pos"])
        y5 = orc.assemble_oracle(FX["Y5"]["input"])
        s = y5["seams"]["s23"]
        self.assertEqual((y5["closure"], s["kind"]), ("open", "closing"))
        self.assertLessEqual(s["r_pos"], s["tol_pos"])
        self.assertLessEqual(abs(s["r_rot"] - 30.0), ANGLE_BAND)
        y6 = orc.assemble_oracle(FX["Y6"]["input"])
        self.assertEqual(y6["closure"], "closed")
        self.assertEqual({sid: s["kind"] for sid, s in y6["seams"].items()}, FX["Y6"]["kinds"])
        self.assertEqual({sid: s["locally_dissolvable"] for sid, s in y6["seams"].items()}, FX["Y6"]["locally_dissolvable"])
        self.assertEqual((y6["chi"], y6["edges"], sum(c["interior"] for c in y6["classes"])), (0, FX["Y6"]["edges"], 0))
        y7 = orc.assemble_oracle(fx("Y7.c")["input"])
        self.assertEqual(y7["closure"], "open")
        self.assertLessEqual(abs(y7["seams"]["s23"]["r_rot"] - 180.0), ANGLE_BAND)

    def test_cf_oracle_classifies_every_well_formed_assemble_control_as_frozen(self):
        controls = {k: c for k, c in FX["controls"].items() if not k.startswith("malformed")}
        controls.update({n: fx(n) for n in ("Y7.a", "Y7.b", "Y8.a", "Y8.b", "Y8.c", "Y8.d", "Y8.e", "Y8.f", "Y9.a", "Y9.b")})
        for name, c in sorted(controls.items()):
            self.assertEqual(orc.classify_assembly(c["input"]), c["code"], name)

    def test_cf_generated_bound_controls_have_exactly_one_cause(self):
        for name, gen in (("too_many_sheets", gen_too_many_sheets), ("too_many_seams", gen_too_many_seams), ("chain_too_long", gen_chain_too_long)):
            inp = gen()
            self.assertEqual(orc.classify_assembly(inp), FX["generated"][name]["code"], name)
            self.assertIsNone(orc.classify_assembly(inp, bounds=False), name)
        self.assertIsNone(orc.classify_assembly(gen_too_many_sheets(256)))
        self.assertIsNone(orc.classify_assembly(gen_too_many_seams(1024)))
        self.assertIsNone(orc.classify_assembly(gen_chain_too_long(1024)))

    def test_cf_oracle_compositions_reproduce_h1_to_h7(self):
        o1 = orc.assemble_oracle(orc.compose_oracle(*composed("H1"))["input"])
        self.assertEqual((o1["closure"], o1["chi"], len(o1["seams"])), ("closed", 2, 12))
        self.assertEqual([round(c["total"], 6) for c in o1["classes"] if c["interior"]], [270.0] * 8)
        h2 = FX["H2"]
        c2 = orc.compose_oracle(*composed("H2"))
        self.assertEqual(c2["input"]["root"], {"sheet": h2["root"], "rotation": h2["root_rotation"], "translation": h2["root_translation"]})
        r1 = orc.compose_oracle(*composed("H1"))["input"]["root"]
        self.assertEqual(r1, {"sheet": FX["H1"]["root"], "rotation": FX["H1"]["root_rotation"], "translation": FX["H1"]["root_translation"]})
        o2_ = orc.assemble_oracle(c2["input"])
        for e in c2["input"]["seams"]:
            want = (h2["lateral_dihedral_deg"] if e["id"].startswith("lateral") else
                    h2["bottom_cap_dihedral_deg"] if e["id"].endswith("|cap:0") else h2["top_cap_dihedral_deg"])
            self.assertLessEqual(abs(e["dihedral"] - want["value"]), ANGLE_BAND, e["id"])
        totals = sorted(c["total"] for c in o2_["classes"] if c["interior"])
        for t, want in zip(totals, [h2["total_A_deg"]] * 4 + [h2["total_B_deg"]] * 4):
            self.assertLessEqual(abs(t - want["value"]), ANGLE_BAND)
        self.assertEqual((o2_["closure"], o2_["chi"]), ("closed", 2))
        for s in c2["input"]["sheets"]:
            if s["uid"].startswith("band"):
                self.assertEqual(canonical_chart(s["outline"]), canonical_chart(h2["lateral_chart"]))
        o2p = orc.assemble_oracle(orc.compose_oracle(*composed("H2prime"))["input"])
        self.assertEqual((o2p["closure"], o2p["chi"], len(o2p["seams"])), ("closed", 0, 4))
        h3 = FX["H3"]
        c3 = orc.compose_oracle(*composed("H3"))
        o3 = orc.assemble_oracle(c3["input"])
        for e in c3["input"]["seams"]:
            want = h3["ring_dihedral_deg"] if e["id"].startswith("ring") else h3["lateral_dihedral_deg"]
            self.assertLessEqual(abs(e["dihedral"] - want["value"]), ANGLE_BAND, e["id"])
        k = [c["total"] for c in o3["classes"] if c["interior"]]
        self.assertEqual(len(k), 4)
        for t in k:
            self.assertLessEqual(abs(t - h3["k_total_deg"]["value"]), ANGLE_BAND)
        self.assertEqual((o3["closure"], o3["chi"]), ("closed", 0))
        h4 = FX["H4"]
        c4 = orc.compose_oracle(*composed("H4"))
        single = orc.compose_oracle(h4["single_band_stations"], h4["plan"])
        self.assertEqual(c4["input"], single["input"])
        self.assertEqual((c4["dissolved"], single["dissolved"]), ([h4["dissolved_station_z"]], []))
        o4c = orc.assemble_oracle(orc.compose_oracle(*composed("H4", "creases_plan"))["input"])
        self.assertEqual(o4c["closure"], "closed")
        self.assertEqual({s["pairs"] for s in o4c["seams"].values()}, {2})
        h5 = FX["H5"]
        c5 = orc.compose_oracle(*composed("H5"))
        o5 = orc.assemble_oracle(c5["input"])
        for e in c5["input"]["seams"]:
            if e["id"].startswith("ring"):
                along_y = direction_of(e["a"]["sheet"])[0] == 0
                want = h5["ring_y_dihedral_deg"] if along_y else h5["ring_x_dihedral_deg"]
                self.assertLessEqual(abs(e["dihedral"] - want["value"]), ANGLE_BAND, e["id"])
                if along_y:
                    self.assertFalse(o5["seams"][e["id"]]["locally_dissolvable"])
        k5 = [c["total"] for c in o5["classes"] if c["interior"]]
        self.assertEqual(len(k5), 4)
        for t in k5:
            self.assertLessEqual(abs(t - h5["k_total_deg"]["value"]), ANGLE_BAND)
        self.assertEqual((o5["closure"], o5["chi"]), ("closed", 0))
        o6a = orc.assemble_oracle(orc.compose_oracle(FX["H6"]["stations"], FX["H6"]["a"]["plan"])["input"])
        self.assertEqual(o6a["closure"], "closed")
        o6b = orc.assemble_oracle(orc.compose_oracle(FX["H6"]["stations"], FX["H6"]["b"]["plan"])["input"])
        closing = [s for s in o6b["seams"].values() if s["kind"] == "closing"]
        self.assertEqual((o6b["closure"], len(closing)), ("open", 1))
        self.assertLessEqual(abs(closing[0]["r_pos"] - FX["H6"]["b"]["r_pos_L"]["value"]), closing[0]["tol_pos"])
        self.assertLessEqual(abs(closing[0]["r_rot"] - FX["H6"]["b"]["r_rot_deg"]["value"]), ANGLE_BAND)
        first = orc.compose_oracle(FX["H7"]["stations"], FX["H7"]["first"]["plan"])["input"]
        self.assertEqual(orc.classify_assembly(first), "count-mismatch")
        second = orc.compose_oracle(FX["H7"]["stations"], FX["H7"]["second"]["plan"])["input"]
        o7 = orc.assemble_oracle(second)
        self.assertEqual(o7["closure"], "closed")
        self.assertEqual(sorted(sid for sid, s in o7["seams"].items() if s["pairs"] == 2), FX["H7"]["second"]["two_interval_seams"])

    def test_cf_h7_first_failing_seam_is_the_minus_y_bottom_cap_seam(self):
        inp = orc.compose_oracle(FX["H7"]["stations"], FX["H7"]["first"]["plan"])["input"]
        passing = []
        for e in inp["seams"]:
            trial = dict(inp, seams=passing + [e])
            if orc.classify_assembly(trial) not in (None, "disconnected-assembly"):
                self.assertEqual(e["id"], FX["H7"]["first"]["seam"])
                return
            passing.append(e)
        self.fail("no failing seam")

    def test_cf_oracle_rejects_h8_and_the_compose_controls_it_can_rederive(self):
        cases = dict(("H8." + k, c) for k, c in FX["H8"].items())
        cases.update((k, c) for k, c in FX["compose_controls"].items()
                     if not (k.startswith("malformed") or k.startswith("oob") or k.startswith("precedence_malformed")
                             or k.startswith("precedence_oob") or k == "o1_malformed_station" or k.startswith("too_many")))
        for name, c in sorted(cases.items()):
            got = orc.compose_oracle(c["stations"], c["plan"])
            self.assertEqual(got.get("error"), c["code"], name)
            if "operator" in c:
                self.assertEqual((got["operator"], got["cause"]), (c["operator"], c["cause"]), name)

    def test_cf_h8g_m3_chart_is_the_stated_non_integral_one(self):
        g = FX["H8"]["g"]
        st = g["stations"]
        faces = orc.band_faces(orc.canonical_ring([orc.point(v) for v in st[0]["vertices"]]), st[0]["z"],
                               orc.canonical_ring([orc.point(v) for v in st[1]["vertices"]]), st[1]["z"])
        face = [f for f in faces if list(f["n"]) == g["face_n"]][0]
        self.assertEqual(list(face["N"]), g["face_N"])
        chart = orc.lateral_chart(face)
        got = sorted(orc.chart_coords(chart, p) for p in face["vertices"])
        self.assertEqual(got, sorted(orc.point(p) for p in g["m3_chart_q"]))

    def test_cf_charts_are_isometric_and_keep_the_outward_front(self):
        for name, plan_path in CLOSED_COMPOSED:
            oc = orc.compose_oracle(*composed(name, plan_path))
            for uid, chart in oc["charts"].items():
                ring = orc.canonical_ring(orc.hull([orc.chart_coords(chart, p) for p in oc["faces3d"][uid]]))
                face3d = [orc.chart_inverse(chart, uv) for uv in ring]
                self.assertTrue(orc.chart_is_isometric(ring, face3d, chart[2]), (name, uid))

    def test_cf_oracle_placements_reproduce_the_o1_vertices(self):
        for name in ("H1", "H2", "H3", "H4", "H5"):
            oc = orc.compose_oracle(*composed(name))
            o = orc.assemble_oracle(oc["input"])
            for uid, verts in oc["faces3d"].items():
                w = orc.world_vertices(o, uid)
                self.assertEqual(len(w), len(verts), (name, uid))
                for v in verts:
                    near = min(orc.dist3(a, tuple(c / M for c in v)) for a in w.values())
                    self.assertLessEqual(near, (o["depth"][uid] + 1) * o["tau"], (name, uid))

    def test_cf_ring_kinds_on_path_for_h4_and_off_path_for_h3_and_h5(self):
        for name, want in (("H3", False), ("H4", True), ("H5", False)):
            st = FX[name]["stations"]
            r = [orc.canonical_ring([orc.point(v) for v in s["vertices"]]) for s in st]
            self.assertEqual(orc.on_path(r[0], st[0]["z"], r[1], st[1]["z"], r[2], st[2]["z"]), want, name)

    def test_cf_p7_generator_reaches_every_seam_code(self):
        rng = random.Random(20261203)
        codes = {orc.classify_assembly(p7_case(rng, i)) for i in range(300)}
        self.assertLessEqual({"stale-boundary-id", "invalid-boundary-id", "chain-order", "chain-discontinuous",
                              "boundary-reused", "count-mismatch", "length-mismatch"}, codes)


# ================================================================== contract v1.3 errata E1-E6 and the final review's mutation survivors

def v13(path):
    return fx("v1_3." + path)


class ErrataV13(unittest.TestCase):
    """Contract section 17 (v1.3, frozen at c520b1d). Expected values from the contract only."""

    def check_seams(self, f, res):
        sr = seam_report(res)
        self.assertEqual(res["report"]["closure"], f["closure"])
        for sid, want in f["seams"].items():
            r = sr[sid]
            self.assertEqual(seam_exact(res)[sid]["kind"], want["kind"], sid)
            self.assertEqual(r["verdict"], want["verdict"], sid)
            self.assertIs(r["locally_dissolvable"], want["locally_dissolvable"], sid)
            if "measured_dihedral_deg" in want:
                self.assertEqual(len(r["measured_dihedral"]), len(want["measured_dihedral_deg"]), sid)
                for got, w in zip(r["measured_dihedral"], want["measured_dihedral_deg"]):
                    if w is None:
                        self.assertIsNone(got, sid)
                    else:
                        self.assertLessEqual(abs(got - w["value"]), ANGLE_BAND, sid)
            if want["verdict"] != "closed":
                self.assertEqual(r["measured_dihedral"], [None] * len(r["measured_dihedral"]), sid)

    def test_e1_an_open_seam_reports_null_dihedrals_and_is_not_locally_dissolvable(self):
        f = v13("E1.two_squares")
        res = ok(assemble(self, f["input"]))
        self.check_seams(f, res)
        r = seam_report(res)["s2"]
        self.assertLessEqual(abs(r["r_pos"] - f["seams"]["s2"]["r_pos_L"]["value"]), r["tol_pos"])
        check_against_oracle(self, f["input"], res)

    def test_e1_y6_with_d2_at_plus_90_reports_null_on_the_open_d3_regression_erratum_e1(self):
        f = v13("E1.y6_d2_plus_90")
        res = ok(assemble(self, f["input"]))
        self.check_seams(f, res)
        check_against_oracle(self, f["input"], res)

    def check_corner(self, key):
        f = v13("E2." + key)
        res = ok(assemble(self, f["input"]))
        r = seam_report(res)[f["closing_seam"]]
        self.assertEqual(seam_exact(res)[f["closing_seam"]]["kind"], "closing")
        self.assertLess(v13("E2.anchor_L")["value"], 1e-3 * r["M_e"])
        self.assertLessEqual(abs(r["M_e"] - v13("E2.M_e")["value"]), 1e-9 * v13("E2.M_e")["value"])
        self.assertEqual((r["verdict"], res["report"]["closure"]), (f["verdict"], f["closure"]))
        self.assertEqual(r["measured_dihedral"], [None, None])
        self.assertIs(r["locally_dissolvable"], False)
        if f["verdict"] == "not-verified":
            self.assertLessEqual(r["r_pos"], r["tol_pos"])
        else:
            self.assertGreater(r["r_pos"], r["tol_pos"])
        check_against_oracle(self, f["input"], res)

    def test_e2_an_unjudged_closing_rotation_that_fits_is_not_verified_not_closed_regression_mutants_38_55(self):
        self.check_corner("corner_minus_90")

    def test_e2_an_unjudged_closing_rotation_off_by_30_degrees_is_not_verified_not_open_regression_mutants_38_55(self):
        self.check_corner("corner_minus_60")

    def test_e2_an_unjudged_closing_seam_with_a_positional_gap_is_open(self):
        self.check_corner("corner_s12_minus_80")

    def test_e3_duplicate_seam_is_reported_naming_s12_whichever_copy_comes_first(self):
        f = v13("E3")
        for key in ("copy_first", "copy_last"):
            res = assemble(self, f[key]["input"])
            assert_code(self, res, f)
            self.assertIn(f["seam"], json.dumps(error(res)["detail"]), key)
        res = assemble(self, FX["controls"]["duplicate_seam"]["input"])
        self.assertIn("s23", json.dumps(error(res)["detail"]))

    def test_e4_duplicate_plan_angle_entries_are_malformed_before_o1_chart_and_unknown_sheet_checks(self):
        f = v13("E4")
        for key in ("h8a_not_admissible", "tilted_h2prime", "unknown_sheet", "real_crease"):
            with self.subTest(key):
                assert_code(self, compose(self, f[key]["stations"], f[key]["plan"]), f)

    def test_e5_sheet_boundary_returns_malformed_input_for_invalid_sheet_values(self):
        f = v13("E5")
        for key, sheet in sorted(f["malformed"].items()):
            with self.subTest(key):
                assert_code(self, run(self, m3.sheet_boundary, "S", sheet), f)

    def test_e5_remap_boundary_returns_malformed_input_for_either_invalid_argument(self):
        f = v13("E5")
        for key, sheet in sorted(f["malformed"].items()):
            for args in ((sheet, f["valid"]), (f["valid"], sheet), (sheet, sheet)):
                with self.subTest(key):
                    assert_code(self, run(self, m3.remap_boundary, "S", *args), f)

    def test_e5_valid_sheets_in_any_outline_rotation_and_orientation_are_still_accepted(self):
        f = v13("E5")
        want = orc.interval_ids("S", *bi_of(f["valid"]))
        self.assertEqual(ok(run(self, m3.sheet_boundary, "S", f["valid"]))["intervals"], want)
        self.assertEqual(ok(run(self, m3.sheet_boundary, "S", f["valid_rotated_and_reversed_outline"]))["intervals"], want)
        res = ok(run(self, m3.remap_boundary, "S", f["valid_rotated_and_reversed_outline"], f["valid"]))
        self.assertEqual((id_set(res["kept"]), res["split"]), (id_set(want), []))

    def test_e6_an_override_naming_no_generated_seam_is_unknown_seam(self):
        f = v13("E6.unknown_seam")
        assert_code(self, compose(self, f["stations"], f["plan"]), f)

    def test_e6_unknown_seam_comes_after_unknown_sheet_and_before_any_o2_insertion(self):
        for key in ("unknown_sheet_first", "before_o2_insertion"):
            f = v13("E6." + key)
            with self.subTest(key):
                assert_code(self, compose(self, f["stations"], f["plan"]), f)

    def test_e6_an_override_of_a_generated_seam_is_declared_and_opens_the_cycle_by_its_angle_error(self):
        f = v13("E6.valid_override")
        res = ok(compose(self, f["stations"], f["plan"]))
        check_compose_against_oracle(self, f["stations"], f["plan"], res)
        r = seam_report(res)[f["seam"]]
        self.assertEqual((r["declared_dihedral"], res["report"]["closure"]), (f["declared_deg"], f["closure"]))
        self.assertEqual(seam_exact(res)[f["seam"]]["kind"], "closing")
        self.assertLessEqual(r["r_pos"], r["tol_pos"])
        self.assertLessEqual(abs(r["r_rot"] - f["r_rot_deg"]["value"]), ANGLE_BAND)

    def test_s2_pairs_interval_i_with_the_partners_reversed_interval_regression_mutant_15(self):
        f = v13("survivors.a_s2_pairing")
        res = assemble(self, f["input"])
        assert_code(self, res, f)
        self.assertIn(f["seam"], json.dumps(error(res)["detail"]))

    def test_root_checks_precede_every_seam_check_regression_mutant_32(self):
        for key in ("b_root_before_seams_improper", "b_root_before_seams_unknown"):
            f = v13("survivors." + key)
            with self.subTest(key):
                assert_code(self, assemble(self, f["input"]), f)

    def test_compose_gap_beyond_1e9_with_an_empty_source_is_malformed_not_out_of_bounds_regression_mutant_34(self):
        f = v13("survivors.c_compose_gap_with_empty_source")
        assert_code(self, compose(self, f["stations"], f["plan"]), f)

    def test_exact_part_faces_are_sorted_by_ring_not_by_o2_face_id_regression_mutant_43(self):
        f = v13("survivors.f_faces_in_ring_order")
        res = ok(assemble(self, f["input"]))
        sheet = [s for s in res["assembly"]["sheets"] if s["uid"] == f["sheet"]][0]
        self.assertEqual([[orc.point(p) for p in ring] for ring in sheet["faces"]],
                         [[orc.point(p) for p in ring] for ring in f["faces"]])
        check_against_oracle(self, f["input"], res)

    def test_an_empty_compose_plan_takes_the_defaults_regression_mutant_56(self):
        f = v13("survivors.g_plan_defaults")
        res = ok(compose(self, f["stations"], f["plan"]))
        self.assertEqual([s["uid"] for s in res["assembly"]["sheets"]], f["sheets"])
        self.assertEqual((len(seam_exact(res)), res["report"]["closure"]), (f["seams"], f["closure"]))
        check_compose_against_oracle(self, f["stations"], f["plan"], res)


# ================================================================== the final reviewer's re-check of green2: survivors and unrun lines

def rv2(path):
    return fx("v1_3_review2." + path)


class ReviewTwo(unittest.TestCase):
    """Contract v1.3. Five surviving mutants (65, 66, 70, 72, 80) and two lines never run in the bounded re-check of
    green2 (4f43038). Expected values from the contract only."""

    def test_an_anchor_of_exactly_1e_3_m_e_is_judged_so_a_30_degree_hinge_error_is_open_regression_mutant_65(self):
        f = rv2("R1_judged_boundary")
        res = ok(assemble(self, f["input"]))
        r = seam_report(res)[f["closing_seam"]]
        self.assertEqual(seam_exact(res)[f["closing_seam"]]["kind"], "closing")
        self.assertEqual(r["M_e"], f["M_e"]["value"])
        self.assertEqual(1e-3 * r["M_e"], f["anchor_L"]["value"])
        self.assertLessEqual(abs(r["r_rot"] - f["r_rot_deg"]["value"]), ANGLE_BAND)
        self.assertEqual((r["verdict"], res["report"]["closure"]), (f["verdict"], f["closure"]))
        check_against_oracle(self, f["input"], res)

    def test_duplicate_seam_names_the_smallest_repeated_id_regression_mutant_66(self):
        f = rv2("R2_smallest_duplicate")
        res = assemble(self, f["input"])
        assert_code(self, res, f)
        detail = json.dumps(error(res)["detail"])
        self.assertIn(f["seam"], detail)
        self.assertNotIn(f["not_seam"], detail)

    def test_the_same_crease_angle_in_two_sheets_is_not_a_duplicate_regression_mutant_70(self):
        f = rv2("R3_angle_key_has_the_sheet")
        res = ok(compose(self, f["stations"], f["plan"]))
        self.assertEqual(res["report"]["closure"], f["closure"])
        sheets = {s["uid"]: s for s in res["assembly"]["sheets"]}
        for uid in f["sheets"]:
            self.assertEqual(len(sheets[uid]["creases"]), 1, uid)
        check_compose_against_oracle(self, f["stations"], f["plan"], res)

    def test_angle_entries_with_swapped_endpoints_name_the_same_crease_and_are_malformed_regression_mutant_72(self):
        f = rv2("R4_angle_key_is_sorted")
        assert_code(self, compose(self, f["stations"], f["plan"]), f)

    def test_dihedral_override_accepts_cap_and_ring_seam_ids_regression_mutant_80(self):
        for key in ("cap", "ring"):
            f = rv2("R5_override_every_seam_kind." + key)
            with self.subTest(key):
                res = ok(compose(self, f["stations"], f["plan"]))
                self.assertEqual(declared(res, f["seam"]), f["plan"]["dihedral_override"][f["seam"]])
                self.assertLessEqual(abs(declared(res, f["seam"]) - f["declared_deg"]["value"]), ANGLE_BAND)
                self.assertEqual(res["report"]["closure"], f["closure"])
                check_compose_against_oracle(self, f["stations"], f["plan"], res)

    def test_a_gap_widens_tol_rot_by_2_asin_g_over_2l_so_517639_q_closes_y5_and_517637_q_does_not(self):
        g1 = rv2("G1_gap_term_of_tol_rot")
        for key in ("closed", "open"):
            f = g1[key]
            with self.subTest(key):
                res = ok(assemble(self, f["input"]))
                r = seam_report(res)[g1["closing_seam"]]
                self.assertLessEqual(abs(r["r_rot"] - g1["r_rot_deg"]["value"]), 1e-9)
                self.assertLessEqual(abs(r["tol_rot"] - f["tol_rot_deg"]["value"]), 1e-9)
                self.assertEqual(seam_exact(res)[g1["closing_seam"]]["gap_tolerance_q"], f["g_q"])
                self.assertEqual((r["verdict"], res["report"]["closure"]), (f["verdict"], f["closure"]))
                check_against_oracle(self, f["input"], res)

    def test_compose_puts_the_plans_gap_and_source_on_every_generated_seam(self):
        f = rv2("G2_compose_passes_the_gap")
        res = ok(compose(self, f["stations"], f["plan"]))
        self.assertEqual(len(seam_exact(res)), f["seams"])
        for sid, e in seam_exact(res).items():
            self.assertEqual((e["gap_tolerance_q"], e["tolerance_source"]), (f["gap_tolerance_q"], f["tolerance_source"]), sid)
        for e in res["assembly_input"]["seams"]:
            self.assertEqual((e.get("gap_tolerance_q"), e.get("tolerance_source")), (f["gap_tolerance_q"], f["tolerance_source"]), e["id"])
        self.assertEqual(res["report"]["closure"], f["closure"])
        check_compose_against_oracle(self, f["stations"], f["plan"], res)


# ================================================================== oracle independence

class Independence(unittest.TestCase):
    def imported(self, filename):
        with open(os.path.join(HERE, filename)) as f:
            tree = ast.parse(f.read())
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                names.add((node.module or "").split(".")[0])
            elif isinstance(node, ast.Call) and getattr(node.func, "id", None) == "__import__":
                names.add("__import__")
        return names

    def test_oracles_m3_imports_none_of_m3_o1_o1v2_o2(self):
        names = self.imported("oracles_m3.py")
        self.assertFalse(names & FORBIDDEN, names)
        self.assertFalse(names & {"importlib", "__import__"}, names)
        self.assertLessEqual(names, {"math", "fractions", "oracles"})

    def test_the_hull_oracle_used_by_op_imports_none_of_them_either(self):
        names = self.imported("oracles.py")
        self.assertFalse(names & FORBIDDEN, names)
        self.assertFalse(names & {"importlib", "__import__"}, names)


if __name__ == "__main__":
    unittest.main()
