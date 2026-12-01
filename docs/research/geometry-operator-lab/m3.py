"""M3 seams and O1 + O2 composition, laboratory milestone M3, per m3-seam-composition-contract.md v1.2.

RESEARCH ARTEFACT ONLY (owner decisions D-11, D-12, D-13). Not a production API; imported by nothing in
packages/, apps/ or experiments/. Python 3 standard library only, plus the frozen operators o1.py (O1 v1.1)
and o2.py (O2 v1.1), used unchanged.

Every exact quantity (interval ids, chains, lengths, charts, the root rotation check, classes, chi, error
decisions) is int or fractions.Fraction. Floats appear only in posed positions, placements, residuals,
dihedrals, totals, tolerances and verdicts (contract 5, 9, 10).

Public functions: sheet_boundary, remap_boundary, assemble, compose_o1, canonical_json, digest.
"""
import hashlib
import json
import math
from fractions import Fraction

import o1
import o2

INPUT_VERSION = "m3-assembly-v1"
VERSION = "m3-contract-v1"
Q_PER_L = 10 ** 6
SHEETS_MAX = 256
SEAMS_MAX = 1024
CHAIN_MAX = 1024
GAP_MAX = 10 ** 9
TRANSLATION_MAX = 10 ** 9
ROTATION_ENTRY_MAX = 10 ** 30
ANGLE_LIMIT = 180
ROT_STEP_DEG = 1e-7
FLAT_TOTAL_BAND_DEG = 1e-9
ASSIGNMENTS = ("valley", "mountain")


class _Fail(Exception):
    """Internal control flow only; every public function converts it into an error value."""

    def __init__(self, code, detail, operator=None, cause=None):
        Exception.__init__(self, code)
        self.error = {"code": code, "detail": detail}
        if operator is not None:
            self.error.update(operator=operator, cause=cause)

    def result(self):
        return {"ok": False, "error": self.error}


# ------------------------------------------------------------------ input checks (contract 8 step 1)

def _need(cond, what):
    if not cond:
        raise _Fail("malformed-input", what)


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v):
    return _is_int(v) or (isinstance(v, float) and math.isfinite(v))


def _keys(obj, required, optional=(), what="object"):
    _need(isinstance(obj, dict) and set(required) <= set(obj) <= set(required) | set(optional),
          "%s must have keys %s" % (what, sorted(set(required) | set(optional))))


def _ipair(v, what):
    _need(isinstance(v, list) and len(v) == 2 and all(_is_int(c) for c in v), "%s is not two integers" % what)
    return (v[0], v[1])


def _rat(v, what):
    _need(isinstance(v, list) and len(v) == 2 and all(_is_int(c) for c in v) and v[1] > 0
          and math.gcd(abs(v[0]), v[1]) == 1, "%s is not a rational [num, den > 0] in lowest terms" % what)
    return Fraction(v[0], v[1])


def _rpoint(v, what):
    _need(isinstance(v, list) and len(v) == 2, "%s is not a rational point" % what)
    return (_rat(v[0], what), _rat(v[1], what))


def _str(v, what):
    _need(isinstance(v, str), "%s is not a string" % what)
    return v


# ------------------------------------------------------------------ exact plane helpers and serialization

def _cross2(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _area2(ring):
    return sum(_cross2(ring[i], ring[(i + 1) % len(ring)]) for i in range(len(ring)))


def _canonical(ring):
    """Counter-clockwise from +z, starting at the lexicographically smallest vertex (O2 section 5)."""
    pts = list(ring)
    if _area2(pts) < 0:
        pts.reverse()
    k = pts.index(min(pts))
    return pts[k:] + pts[:k]


def _edges(ring):
    return [(ring[i], ring[(i + 1) % len(ring)]) for i in range(len(ring))]


def _rat_out(x):
    return [x.numerator, x.denominator]


def _pt_out(p):
    return [_rat_out(Fraction(p[0])), _rat_out(Fraction(p[1]))]


def _fpt(v):
    return (Fraction(v[0][0], v[0][1]), Fraction(v[1][0], v[1][1]))


# ------------------------------------------------------------------ boundary intervals (contract 3)

def _param(a, b, x):
    """Exact parameter of x on the closed segment ab, or None."""
    d = (b[0] - a[0], b[1] - a[1])
    w = (x[0] - a[0], x[1] - a[1])
    if _cross2(d, w) != 0:
        return None
    t = Fraction(w[0] * d[0] + w[1] * d[1], d[0] * d[0] + d[1] * d[1])
    return t if 0 <= t <= 1 else None


def _breakpoints(ring, extra):
    """{(start, end): sorted parameters} per counter-clockwise outline edge: its ends and every crease
    endpoint on it (I1)."""
    out = {}
    for a, b in _edges(ring):
        ts = {Fraction(0), Fraction(1)}
        for x in extra:
            t = _param(a, b, x)
            if t is not None:
                ts.add(t)
        out[(a, b)] = sorted(ts)
    return out


def _intervals(uid, ring, bps):
    out = []
    for a, b in _edges(ring):
        ts = bps[(a, b)]
        out.extend((uid, a, b, ts[i], ts[i + 1]) for i in range(len(ts) - 1))
    return out


def _iid_out(iid):
    uid, a, b, t0, t1 = iid
    return {"sheet": uid, "edge": [list(a), list(b)], "t": [_rat_out(t0), _rat_out(t1)]}


def _iid_point(iid, end):
    _, a, b, t0, t1 = iid
    t = t1 if end else t0
    return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))


def _classify(uid, bps, iid):
    """("current" | "stale" | "invalid", children) of an id against a sheet (I4, contract 8 step 5)."""
    sheet, a, b, t0, t1 = iid
    if sheet != uid or (a, b) not in bps or t0 >= t1:
        return "invalid", None
    ts = bps[(a, b)]
    if t0 not in ts or t1 not in ts:
        return "invalid", None
    cuts = [t0] + [t for t in ts if t0 < t < t1] + [t1]
    if len(cuts) > 2:
        return "stale", [(uid, a, b, cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]
    return "current", None


def _sheet_value_boundary(sheet):
    """Canonical outline ring and breakpoints of an O2 sheet value (contract 17 E5): the outline must pass
    O2 make_sheet and every crease endpoint must be a lowest-terms rational point on the outline boundary."""
    _need(isinstance(sheet, dict) and isinstance(sheet.get("creases"), list), "sheet is not an O2 sheet value")
    made = o2.make_sheet(sheet.get("outline"))
    _need(made["ok"], "sheet outline is rejected by O2 make_sheet (%s)" % made.get("error", {}).get("code"))
    ring = [tuple(v) for v in made["sheet"]["outline"]]
    extra = []
    for c in sheet["creases"]:
        _need(isinstance(c, dict) and isinstance(c.get("endpoints"), list) and len(c["endpoints"]) == 2,
              "crease is not an O2 crease record")
        for e in c["endpoints"]:
            p = _rpoint(e, "crease endpoint")
            _need(any(_param(a, b, p) is not None for a, b in _edges(ring)), "a crease endpoint is off the outline")
            extra.append(p)
    return ring, _breakpoints(ring, extra)


def sheet_boundary(uid, sheet):
    """The current boundary intervals of one O2 sheet, in boundary order (contract 3.4)."""
    try:
        _str(uid, "uid")
        ring, bps = _sheet_value_boundary(sheet)
        return {"ok": True, "intervals": [_iid_out(i) for i in _intervals(uid, ring, bps)]}
    except _Fail as f:
        return f.result()


def remap_boundary(uid, old_sheet, new_sheet):
    """Kept and split interval ids from an O2 sheet to a refinement of it (contract 3.4)."""
    try:
        _str(uid, "uid")
        old_ring, old_bps = _sheet_value_boundary(old_sheet)
        new_ring, new_bps = _sheet_value_boundary(new_sheet)
        if old_ring != new_ring:
            raise _Fail("not-a-refinement", "the outlines differ")
        if any(not set(ts) <= set(new_bps[e]) for e, ts in old_bps.items()):
            raise _Fail("not-a-refinement", "a breakpoint of the old sheet is not one of the new sheet")
        kept, split = [], []
        for iid in _intervals(uid, old_ring, old_bps):
            state, children = _classify(uid, new_bps, iid)
            if state == "current":
                kept.append(_iid_out(iid))
            else:
                split.append({"id": _iid_out(iid), "children": [_iid_out(c) for c in children]})
        return {"ok": True, "kept": kept, "split": split}
    except _Fail as f:
        return f.result()


# ------------------------------------------------------------------ float vectors and rigid motions (L)

def _sub3(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot3(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross3(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    n = math.sqrt(_dot3(a, a))
    return (a[0] / n, a[1] / n, a[2] / n)


def _mat_vec(m, v):
    return tuple(_dot3(m[i], v) for i in range(3))


def _mat_mul(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def _transpose(m):
    return tuple(tuple(m[j][i] for j in range(3)) for i in range(3))


def _columns(x, y, z):
    return tuple((x[i], y[i], z[i]) for i in range(3))


def _apply(g, v):
    r = _mat_vec(g[0], v)
    return (r[0] + g[1][0], r[1] + g[1][1], r[2] + g[1][2])


def _compose(g1, g2):
    return (_mat_mul(g1[0], g2[0]), _apply(g1, g2[1]))


def _inverse(g):
    rt = _transpose(g[0])
    t = _mat_vec(rt, g[1])
    return (rt, (-t[0], -t[1], -t[2]))


def _axis_rotation(u, deg):
    """Right-handed rotation by deg about the unit axis u (Rodrigues)."""
    th = math.radians(deg)
    c, s, k = math.cos(th), math.sin(th), 1.0 - math.cos(th)
    x, y, z = u
    return ((c + x * x * k, x * y * k - z * s, x * z * k + y * s),
            (y * x * k + z * s, c + y * y * k, y * z * k - x * s),
            (z * x * k - y * s, z * y * k + x * s, c + z * z * k))


def _rotation_angle(m):
    """atan2(|vee(R - R^T)| / 2, (tr R - 1) / 2) in degrees (contract 5.4)."""
    v = (m[2][1] - m[1][2], m[0][2] - m[2][0], m[1][0] - m[0][1])
    return math.degrees(math.atan2(math.sqrt(_dot3(v, v)) / 2.0, (m[0][0] + m[1][1] + m[2][2] - 1.0) / 2.0))


def _newell(poly):
    n = [0.0, 0.0, 0.0]
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    return _unit(n)


def _dihedral(n_p, n_q, t):
    """The signed seam dihedral of contract 4.4: atan2(-dot(nP x nQ, t), dot(nP, nQ)) in degrees."""
    return math.degrees(math.atan2(-_dot3(_cross3(n_p, n_q), t), _dot3(n_p, n_q)))


def _corner_angle(ring, x):
    i = ring.index(x)
    a, b = ring[i - 1], ring[(i + 1) % len(ring)]
    u, w = (a[0] - x[0], a[1] - x[1]), (b[0] - x[0], b[1] - x[1])
    return math.degrees(math.atan2(abs(float(_cross2(u, w))), float(u[0] * w[0] + u[1] * w[1])))


# ------------------------------------------------------------------ assemble: parsing (contract 5.0, 8 steps 1-2)

def _parse_iid(v, what):
    _keys(v, ("sheet", "edge", "t"), what=what)
    _need(isinstance(v["edge"], list) and len(v["edge"]) == 2, "%s edge is not two points" % what)
    _need(isinstance(v["t"], list) and len(v["t"]) == 2, "%s t is not two rationals" % what)
    return (_str(v["sheet"], what + " sheet"), _ipair(v["edge"][0], what + " edge"), _ipair(v["edge"][1], what + " edge"),
            _rat(v["t"][0], what + " t"), _rat(v["t"][1], what + " t"))


def _parse_input(inp):
    _keys(inp, ("version", "sheets", "root", "seams"), what="assembly input")
    _need(inp["version"] == INPUT_VERSION, "version is not %s" % INPUT_VERSION)
    _need(isinstance(inp["sheets"], list) and isinstance(inp["seams"], list), "sheets and seams must be lists")
    sheets = []
    for i, s in enumerate(inp["sheets"]):
        what = "sheet %d" % i
        _keys(s, ("uid", "outline"), ("creases", "angles"), what)
        uid = _str(s["uid"], what + " uid")
        _need(isinstance(s["outline"], list), what + " outline is not a list")
        outline = [list(_ipair(v, what + " outline vertex")) for v in s["outline"]]
        creases = s.get("creases", [])
        angles = s.get("angles", [])
        _need(isinstance(creases, list) and isinstance(angles, list), what + " creases and angles must be lists")
        recipe = []
        for c in creases:
            _keys(c, ("face", "p", "q", "assignment"), what=what + " crease")
            _need(c["assignment"] in ASSIGNMENTS and isinstance(c["assignment"], str), what + " assignment")
            recipe.append((_str(c["face"], what + " crease face"), list(_ipair(c["p"], what + " crease p")),
                           list(_ipair(c["q"], what + " crease q")), c["assignment"]))
        keyed = {}
        for a in angles:
            _keys(a, ("endpoints", "angle"), what=what + " angle")
            _need(isinstance(a["endpoints"], list) and len(a["endpoints"]) == 2, what + " angle endpoints")
            ends = tuple(sorted(_rpoint(e, what + " angle endpoint") for e in a["endpoints"]))
            _need(_is_num(a["angle"]), what + " angle is not a finite number")
            _need(ends not in keyed, what + " has two angle entries for one crease")
            keyed[ends] = a["angle"]
        sheets.append({"uid": uid, "outline": outline, "recipe": recipe, "angles": keyed})
    root = inp["root"]
    _keys(root, ("sheet", "rotation", "translation"), what="root")
    _need(isinstance(root["rotation"], list) and len(root["rotation"]) == 3
          and all(isinstance(r, list) and len(r) == 3 for r in root["rotation"]), "root rotation is not 3 x 3")
    rotation = [[_rat(c, "root rotation entry") for c in row] for row in root["rotation"]]
    t = root["translation"]
    _need(isinstance(t, list) and len(t) == 3 and all(_is_int(c) for c in t), "root translation is not three integers")
    parsed_root = {"sheet": _str(root["sheet"], "root sheet"), "rotation": rotation, "translation": tuple(t)}
    seams = []
    for i, e in enumerate(inp["seams"]):
        what = "seam %d" % i
        _keys(e, ("id", "a", "b", "dihedral"), ("gap_tolerance_q", "tolerance_source"), what)
        sid = _str(e["id"], what + " id")
        sides = []
        for tag in ("a", "b"):
            side = e[tag]
            _keys(side, ("sheet", "chain"), what="%s side %s" % (what, tag))
            _need(isinstance(side["chain"], list) and side["chain"], "%s side %s chain is empty" % (what, tag))
            sides.append((_str(side["sheet"], what + " sheet"), [_parse_iid(v, what + " interval id") for v in side["chain"]]))
        _need(_is_num(e["dihedral"]), what + " dihedral is not a finite number")
        g = e.get("gap_tolerance_q", 0)
        _need(_is_int(g) and g >= 0, what + " gap_tolerance_q is not an integer >= 0")
        src = e.get("tolerance_source", "")
        _need(isinstance(src, str), what + " tolerance_source is not a string")
        _need(g == 0 or src, what + " needs a non-empty tolerance_source for its gap")
        seams.append({"id": sid, "sides": sides, "theta": e["dihedral"], "g": g, "source": src})
    return sheets, parsed_root, seams


def _check_bounds(sheets, root, seams):
    if len(sheets) > SHEETS_MAX:
        raise _Fail("out-of-bounds", "more than %d sheets" % SHEETS_MAX)
    if len(seams) > SEAMS_MAX:
        raise _Fail("out-of-bounds", "more than %d seams" % SEAMS_MAX)
    for e in seams:
        if any(len(chain) > CHAIN_MAX for _, chain in e["sides"]):
            raise _Fail("out-of-bounds", {"seam": e["id"], "why": "a chain longer than %d" % CHAIN_MAX})
        if e["g"] > GAP_MAX:
            raise _Fail("out-of-bounds", {"seam": e["id"], "why": "gap_tolerance_q beyond %d" % GAP_MAX})
    if any(abs(c) > TRANSLATION_MAX for c in root["translation"]):
        raise _Fail("out-of-bounds", "root translation beyond %d q" % TRANSLATION_MAX)
    if any(abs(c.numerator) > ROTATION_ENTRY_MAX or c.denominator > ROTATION_ENTRY_MAX
           for row in root["rotation"] for c in row):
        raise _Fail("out-of-bounds", "root rotation entry beyond 10^30")


# ------------------------------------------------------------------ assemble: sheets (contract 8 step 3)

def _o2(res, what):
    if not res["ok"]:
        raise _Fail("operator-rejected", "%s: %s" % (what, res["error"]["detail"]), "o2", res["error"]["code"])
    return res


def _build_sheet(s):
    """O2 sheet, current faces, creases, breakpoints and pose of one input sheet."""
    uid = s["uid"]
    value = _o2(o2.make_sheet(s["outline"]), "sheet %s make_sheet" % uid)["sheet"]
    for k, (face, p, q, assignment) in enumerate(s["recipe"]):
        value = _o2(o2.insert_crease(value, face, p, q, assignment), "sheet %s insertion %d" % (uid, k))["sheet"]
    faces = {f["id"]: [_fpt(v) for v in f["vertices"]] for f in value["faces"] if f["children"] is None}
    creases = {tuple(_fpt(e) for e in c["endpoints"]): (c["id"], c["assignment"]) for c in value["creases"]}
    for ends in sorted(s["angles"]):
        if ends not in creases:
            raise _Fail("unknown-crease", {"sheet": uid, "endpoints": [_pt_out(p) for p in ends]})
    angles = {cid: s["angles"].get(ends, 0) for ends, (cid, _) in creases.items()}
    root_face = min(faces, key=lambda f: faces[f])
    posed = {f["id"]: [tuple(v) for v in f["vertices"]]
             for f in _o2(o2.pose(value, angles, root_face), "sheet %s pose" % uid)["pose"]["faces"]}
    ring = [tuple(v) for v in value["outline"]]
    extra = [p for ends in creases for p in ends]
    edge_face = {e: fid for fid, r in faces.items() for e in _edges(r)}
    return {"uid": uid, "value": value, "ring": ring, "faces": faces, "creases": creases, "posed": posed,
            "bps": _breakpoints(ring, extra), "edge_face": edge_face}


def _posed_at(st, fid, x):
    return st["posed"][fid][st["faces"][fid].index(x)]


# ------------------------------------------------------------------ assemble: seams (contract 4.3, 8 step 5)

def _check_seams(seams, built):
    ids = [e["id"] for e in seams]
    repeated = sorted(sid for sid in set(ids) if ids.count(sid) > 1)
    if repeated:
        raise _Fail("duplicate-seam", {"seam": repeated[0]})
    used = set()
    for e in sorted(seams, key=lambda x: x["id"]):
        sid = e["id"]
        for tag, (uid, _) in zip("ab", e["sides"]):
            if uid not in built:
                raise _Fail("unknown-sheet", {"seam": sid, "side": tag, "sheet": uid})
        for tag, (uid, chain) in zip("ab", e["sides"]):
            for pos, iid in enumerate(chain):
                state, children = _classify(uid, built[uid]["bps"], iid)
                if state != "current":
                    detail = {"seam": sid, "side": tag, "position": pos, "id": _iid_out(iid)}
                    if state == "stale":
                        detail["children"] = [_iid_out(c) for c in children]
                    raise _Fail(state + "-boundary-id", detail)
        for tag, (_, chain) in zip("ab", e["sides"]):
            pairs = list(zip(chain, chain[1:]))
            if all(_iid_point(x, 1) == _iid_point(y, 0) for x, y in pairs):
                continue
            code = "chain-order" if all(_iid_point(x, 0) == _iid_point(y, 1) for x, y in pairs) else "chain-discontinuous"
            raise _Fail(code, {"seam": sid, "side": tag})
        local = set()
        for tag, (_, chain) in zip("ab", e["sides"]):
            for pos, iid in enumerate(chain):
                if iid in local or iid in used:
                    raise _Fail("boundary-reused", {"seam": sid, "side": tag, "position": pos, "id": _iid_out(iid)})
                local.add(iid)
        (_, ca), (_, cb) = e["sides"]
        if len(ca) != len(cb):
            raise _Fail("count-mismatch", {"seam": sid, "counts": [len(ca), len(cb)]})
        n = len(ca)
        for i in range(n):
            if _sq_len(ca[i]) != _sq_len(cb[n - 1 - i]):
                raise _Fail("length-mismatch", {"seam": sid, "pair": i})
        if abs(e["theta"]) >= ANGLE_LIMIT:
            raise _Fail("angle-out-of-range", {"seam": sid, "why": "|theta| >= %d" % ANGLE_LIMIT})
        used |= local


def _sq_len(iid):
    p, q = _iid_point(iid, 0), _iid_point(iid, 1)
    return (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2


def _side_geometry(st, chain):
    n = len(chain)
    pts = [_iid_point(chain[0], 0)] + [_iid_point(i, 1) for i in chain]
    fids = [st["edge_face"][(_iid_point(i, 0), _iid_point(i, 1))] for i in chain]
    posed = [_posed_at(st, fids[min(j, n - 1)], pts[j]) for j in range(n + 1)]
    normals = [_newell(st["posed"][f]) for f in fids]
    return {"sheet": st["uid"], "chain": chain, "pts": pts, "faces": fids, "posed": posed, "normals": normals}


def _relative_transform(P, Q, theta):
    """X_e = Rot(p0, -x_P, theta) o F_P o F_Q^-1, mapping Q's sheet frame into P's (contract 5.2)."""
    n = len(P["chain"])
    p0, p1 = P["posed"][0], P["posed"][1]
    x_p, z_p = _unit(_sub3(p1, p0)), P["normals"][0]
    x_q, z_q = _unit(_sub3(Q["posed"][n - 1], Q["posed"][n])), Q["normals"][n - 1]
    frame = _mat_mul(_columns(x_p, _cross3(z_p, x_p), z_p), _transpose(_columns(x_q, _cross3(z_q, x_q), z_q)))
    rot = _mat_mul(_axis_rotation((-x_p[0], -x_p[1], -x_p[2]), theta), frame)
    moved = _mat_vec(rot, Q["posed"][n])
    return (rot, (p0[0] - moved[0], p0[1] - moved[1], p0[2] - moved[2]))


# ------------------------------------------------------------------ assemble (contract 5, 6, 8, 9)

def assemble(assembly_input):
    """Static assembly and closure of O2 sheets joined by seams (contract 5.0 to 6, 8, 9)."""
    try:
        return _assemble(assembly_input)
    except _Fail as f:
        return f.result()


def _assemble(inp):
    sheets, root, seams = _parse_input(inp)
    _check_bounds(sheets, root, seams)
    uids = [s["uid"] for s in sheets]
    if len(set(uids)) != len(uids):
        raise _Fail("duplicate-sheet", {"sheet": sorted(u for u in uids if uids.count(u) > 1)[0]})
    built = {}
    for s in sorted(sheets, key=lambda x: x["uid"]):
        built[s["uid"]] = _build_sheet(s)
    if root["sheet"] not in built:
        raise _Fail("unknown-sheet", {"root": root["sheet"]})
    r0 = root["rotation"]
    orthogonal = all(sum(r0[k][i] * r0[k][j] for k in range(3)) == (1 if i == j else 0) for i in range(3) for j in range(3))
    det = (r0[0][0] * (r0[1][1] * r0[2][2] - r0[1][2] * r0[2][1]) - r0[0][1] * (r0[1][0] * r0[2][2] - r0[1][2] * r0[2][0])
           + r0[0][2] * (r0[1][0] * r0[2][1] - r0[1][1] * r0[2][0]))
    if not orthogonal or det != 1:
        raise _Fail("improper-rotation", "R0 is not orthogonal" if not orthogonal else "det R0 = %s" % det)
    _check_seams(seams, built)

    recs = {}
    for e in seams:
        (ua, ca), (ub, cb) = e["sides"]
        (up, cp), (uq, cq) = ((ua, ca), (ub, cb)) if ca[0] <= cb[0] else ((ub, cb), (ua, ca))
        P, Q = _side_geometry(built[up], cp), _side_geometry(built[uq], cq)
        recs[e["id"]] = {"seam": e, "P": P, "Q": Q, "n": len(cp), "X": _relative_transform(P, Q, e["theta"])}

    # canonical spanning tree by breadth-first search (contract 5.3)
    g_root = (tuple(tuple(float(c) for c in row) for row in r0), tuple(c / Q_PER_L for c in root["translation"]))
    place, depth, tree, kind = {root["sheet"]: g_root}, {root["sheet"]: 0}, [(root["sheet"], 0, None)], {}
    queue, ids = [root["sheet"]], sorted(recs)
    while queue:
        s = queue.pop(0)
        for sid in ids:
            rec = recs[sid]
            ps, qs = rec["P"]["sheet"], rec["Q"]["sheet"]
            if sid in kind or s not in (ps, qs):
                continue
            other = qs if s == ps else ps
            if other in place:
                kind[sid] = "closing"
                continue
            kind[sid] = "tree"
            place[other] = _compose(place[ps], rec["X"]) if s == ps else _compose(place[qs], _inverse(rec["X"]))
            depth[other] = depth[s] + 1
            tree.append((other, depth[other], sid))
            queue.append(other)
    if len(place) != len(built):
        raise _Fail("disconnected-assembly", {"unreached": sorted(set(built) - set(place))})

    world = [_apply(place[u], v) for u, st in built.items() for f in st["posed"].values() for v in f]
    span = [max(v[i] for v in world) - min(v[i] for v in world) for i in range(3)]
    big_s = max(1.0, math.sqrt(_dot3(span, span)))
    tau = 1e-9 * big_s

    classes, class_of, seamed = _classes(built, recs)
    report_seams = {}
    for sid in ids:
        rec = recs[sid]
        P, Q, n, e = rec["P"], rec["Q"], rec["n"], rec["seam"]
        gp, gq = place[P["sheet"]], place[Q["sheet"]]
        r_pos = max(math.sqrt(_dot3(*[_sub3(_apply(gp, P["posed"][j]), _apply(gq, Q["posed"][n - j]))] * 2))
                    for j in range(n + 1))
        dsum = depth[P["sheet"]] + depth[Q["sheet"]] + 2
        m_e = max([1.0] + [abs(c) for u in {P["sheet"], Q["sheet"]} for f in built[u]["posed"].values()
                           for v in f for c in v])
        tol_pos = e["g"] * 1e-6 + dsum * tau
        r_rot = tol_rot = None
        verdict = "closed" if r_pos <= tol_pos else "open"
        if kind[sid] == "closing":
            r_rot = _rotation_angle(_compose(_compose(gp, rec["X"]), _inverse(gq))[0])
            ell = math.sqrt(_dot3(*[_sub3(P["posed"][1], P["posed"][0])] * 2))
            tol_rot = dsum * ROT_STEP_DEG
            if e["g"] > 0:
                tol_rot += math.degrees(2.0 * math.asin(min(1.0, e["g"] * 1e-6 / (2.0 * ell))))
            judged = ell >= 1e-3 * m_e
            if r_pos > tol_pos or (judged and r_rot > tol_rot):
                verdict = "open"
            elif not judged:
                verdict = "not-verified"
        # contract 17 E1: the hinge angle is defined only where the seam is closed
        measured = [None] * n
        if verdict == "closed":
            for i in range(n):
                t = _unit(_sub3(_apply(gp, P["posed"][i + 1]), _apply(gp, P["posed"][i])))
                measured[i] = _dihedral(_mat_vec(gp[0], P["normals"][i]), _mat_vec(gq[0], Q["normals"][n - 1 - i]), t)
        flat = verdict == "closed" and all(abs(m) <= dsum * ROT_STEP_DEG for m in measured)
        touched = {class_of[(P["sheet"], x)] for x in P["pts"]}
        dissolvable = flat and all(abs(classes[k]["total"] - 360.0) <= FLAT_TOTAL_BAND_DEG
                                   for k in touched if classes[k]["interior"])
        report_seams[sid] = {"declared_dihedral": e["theta"], "measured_dihedral": measured, "r_pos": r_pos,
                             "r_rot": r_rot, "tol_pos": tol_pos, "tol_rot": tol_rot, "M_e": m_e,
                             "verdict": verdict, "locally_dissolvable": dissolvable}
    verdicts = [r["verdict"] for r in report_seams.values()]
    closure = "closed" if all(v == "closed" for v in verdicts) else ("open" if "open" in verdicts else "not-verified")

    n_creases = sum(len(st["creases"]) for st in built.values())
    n_pairs = sum(rec["n"] for rec in recs.values())
    intervals = {u: _intervals(u, st["ring"], st["bps"]) for u, st in built.items()}
    n_free = sum(1 for ivs in intervals.values() for iid in ivs if iid not in seamed)
    n_faces = sum(len(st["faces"]) for st in built.values())
    exact = {
        "version": VERSION,
        "sheets": [{"uid": u,
                    "outline": [list(p) for p in built[u]["ring"]],
                    "faces": [[_pt_out(p) for p in r] for r in sorted(built[u]["faces"].values())],
                    "creases": [{"endpoints": [_pt_out(p) for p in ends], "assignment": a}
                                for ends, (_, a) in sorted(built[u]["creases"].items())],
                    "geometry_digest": o2.geometry_digest(built[u]["value"]),
                    "intervals": [_iid_out(i) for i in intervals[u]]} for u in sorted(built)],
        "seams": [{"id": sid,
                   "P": {"sheet": recs[sid]["P"]["sheet"], "chain": [_iid_out(i) for i in recs[sid]["P"]["chain"]]},
                   "Q": {"sheet": recs[sid]["Q"]["sheet"], "chain": [_iid_out(i) for i in recs[sid]["Q"]["chain"]]},
                   "kind": kind[sid],
                   "anchor": {"P": _iid_out(recs[sid]["P"]["chain"][0]), "Q": _iid_out(recs[sid]["Q"]["chain"][-1])},
                   "gap_tolerance_q": recs[sid]["seam"]["g"],
                   "tolerance_source": recs[sid]["seam"]["source"]} for sid in ids],
        "root": {"sheet": root["sheet"], "rotation": [[_rat_out(c) for c in row] for row in r0],
                 "translation": list(root["translation"])},
        "tree": [{"sheet": u, "depth": d, "seam": sid} for u, d, sid in tree],
        "classes": [{"members": [[u, _pt_out(x)] for u, x in c["members"]], "interior": c["interior"]} for c in classes],
        "edges": {"creases": n_creases, "seam_pairs": n_pairs, "free": n_free},
        "chi": len(classes) - (n_creases + n_pairs + n_free) + n_faces,
    }
    report = {"seams": report_seams,
              "placements": {u: {"rotation": [list(row) for row in g[0]], "translation": list(g[1])}
                             for u, g in sorted(place.items())},
              "classes": [c["total"] for c in classes], "closure": closure, "S": big_s, "tau": tau}
    provenance = {"sheets": {u: {"o2": built[u]["value"], "o2_digest": o2.digest(built[u]["value"])} for u in sorted(built)}}
    return {"ok": True, "assembly": exact, "report": report, "provenance": provenance}


def _classes(built, recs):
    """Vertex classes generated by the pairings p_j ~ q_(n-j), with interior flags and rest-angle totals
    (contract 6.2). Returns the sorted classes, the class index of every node and the seamed intervals."""
    parent = {}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for u, st in built.items():
        for r in st["faces"].values():
            for x in r:
                parent[(u, x)] = (u, x)
    seamed = set()
    for rec in recs.values():
        P, Q, n = rec["P"], rec["Q"], rec["n"]
        for j in range(n + 1):
            a, b = find((P["sheet"], P["pts"][j])), find((Q["sheet"], Q["pts"][n - j]))
            if a != b:
                parent[max(a, b)] = min(a, b)
        seamed.update(P["chain"])
        seamed.update(Q["chain"])
    incident = {}
    for u, st in built.items():
        for iid in _intervals(u, st["ring"], st["bps"]):
            for end in (0, 1):
                incident.setdefault((u, _iid_point(iid, end)), []).append(iid)
    groups = {}
    for node in parent:
        groups.setdefault(find(node), []).append(node)
    classes = []
    for members in groups.values():
        members.sort()
        interior = all(iid in seamed for node in members for iid in incident.get(node, []))
        total = sum(_corner_angle(r, x) for u, x in members for r in built[u]["faces"].values() if x in r)
        classes.append({"members": members, "interior": interior, "total": total})
    classes.sort(key=lambda c: c["members"])
    class_of = {node: k for k, c in enumerate(classes) for node in c["members"]}
    return classes, class_of, seamed


# ------------------------------------------------------------------ compose_o1 (contract 2.3, 7)

PLAN_DEFAULTS = {"caps": "none", "creases": [], "angles": [], "dihedral_override": {}, "gap_tolerance_q": 0,
                 "tolerance_source": ""}


def _parse_plan(plan):
    _need(isinstance(plan, dict) and set(plan) <= set(PLAN_DEFAULTS), "plan must be an object with keys %s"
          % sorted(PLAN_DEFAULTS))
    p = dict(PLAN_DEFAULTS, **plan)
    _need(p["caps"] in ("none", "both") and isinstance(p["caps"], str), "plan caps must be none or both")
    _need(isinstance(p["creases"], list) and isinstance(p["angles"], list), "plan creases and angles must be lists")
    for c in p["creases"]:
        _keys(c, ("sheet", "face", "p", "q", "assignment"), what="plan crease")
        _str(c["sheet"], "plan crease sheet")
        _str(c["face"], "plan crease face")
        _ipair(c["p"], "plan crease p")
        _ipair(c["q"], "plan crease q")
        _need(c["assignment"] in ASSIGNMENTS and isinstance(c["assignment"], str), "plan crease assignment")
    keyed = set()
    for a in p["angles"]:
        _keys(a, ("sheet", "endpoints", "angle"), what="plan angle")
        _str(a["sheet"], "plan angle sheet")
        _need(isinstance(a["endpoints"], list) and len(a["endpoints"]) == 2, "plan angle endpoints")
        key = (a["sheet"], tuple(sorted(_rpoint(e, "plan angle endpoint") for e in a["endpoints"])))
        _need(_is_num(a["angle"]), "plan angle is not a finite number")
        _need(key not in keyed, "plan has two angle entries for one crease of sheet %s" % a["sheet"])
        keyed.add(key)
    _need(isinstance(p["dihedral_override"], dict) and all(isinstance(k, str) and _is_num(v)
                                                            for k, v in p["dihedral_override"].items()),
          "plan dihedral_override must map seam ids to finite numbers")
    _need(_is_int(p["gap_tolerance_q"]) and p["gap_tolerance_q"] >= 0, "plan gap_tolerance_q is not an integer >= 0")
    _need(isinstance(p["tolerance_source"], str), "plan tolerance_source is not a string")
    _need(p["gap_tolerance_q"] == 0 or p["tolerance_source"], "plan needs a tolerance_source for its gap")
    if p["gap_tolerance_q"] > GAP_MAX:
        raise _Fail("out-of-bounds", "plan gap_tolerance_q beyond %d" % GAP_MAX)
    return p


def _o1(res):
    if not res["ok"]:
        raise _Fail("operator-rejected", res["error"]["detail"], "o1", res["error"]["code"])
    return res


def _lateral_chart(face):
    """The M3 chart (e1, e2, e3, o) of contract 2.3 (b), exact, or None when |n| or |N| is irrational."""
    n, big_n = face["direction"], face["normal"]
    ln, lbig = math.isqrt(n[0] ** 2 + n[1] ** 2), math.isqrt(sum(c * c for c in big_n))
    if ln * ln != n[0] ** 2 + n[1] ** 2 or lbig * lbig != sum(c * c for c in big_n):
        return None
    e3 = tuple(Fraction(c, lbig) for c in big_n)
    e1 = (Fraction(-n[1], ln), Fraction(n[0], ln), Fraction(0))
    return e1, _cross3(e3, e1), e3, tuple(face["vertices"][0])


def _cap_chart(z, top):
    one, zero = Fraction(1), Fraction(0)
    if top:
        return (one, zero, zero), (zero, one, zero), (zero, zero, one), (0, 0, z)
    return (one, zero, zero), (zero, -one, zero), (zero, zero, -one), (0, 0, z)


def _chart_uv(chart, p):
    d = _sub3(p, chart[3])
    return (_dot3(d, chart[0]), _dot3(d, chart[1]))


def _ring_edges(ring):
    """(start, end, primitive outward normal) of a counter-clockwise integer ring."""
    out = []
    for a, b in _edges(ring):
        dx, dy = b[0] - a[0], b[1] - a[1]
        g = math.gcd(dx, dy)
        out.append((a, b, (dy // g, -dx // g)))
    return out


def compose_o1(stations, plan):
    """The restricted exact O1 v1.1 + O2 v1.1 composition (contract 7)."""
    try:
        return _compose_o1(stations, plan)
    except _Fail as f:
        return f.result()


def _compose_o1(stations, plan):
    plan = _parse_plan(plan)
    if isinstance(stations, list) and len(stations) == 2:
        _o1(o1.section_transition(stations[0], stations[1]))
        rings = []
    else:
        rings = _o1(o1.chain(stations))["chain"]["rings"]
    ordered = sorted(stations, key=lambda s: s["z"])
    for s in ordered:
        if len(s["vertices"]) < 3:
            raise _Fail("unsupported-topology", "the end station at z = %d is a point or a segment" % s["z"])
    dissolved = [ordered[r["station"]]["z"] for r in rings if r["kind"] == "tessellation-ring"]
    kept = [s for s in ordered if s["z"] not in dissolved]

    # one sheet per lateral face of every remaining band, and per end cap (contract 7.2 steps 3-4)
    sheets, bands = {}, []
    for lo, hi in zip(kept, kept[1:]):
        res = _o1(o1.section_transition(lo, hi))
        band = res["band"]
        uids = []
        for face in band["faces"]:
            uid = "band:%d:%d:%d:%d" % (lo["z"], hi["z"], face["direction"][0], face["direction"][1])
            sheets[uid] = {"chart": _lateral_chart(face), "verts": [tuple(v) for v in face["vertices"]],
                           "source": {"band": [lo["z"], hi["z"]], "o1_digest": o1.digest(res),
                                      "direction": face["direction"]}}
            uids.append(uid)
        bands.append((band, uids))
    if plan["caps"] == "both":
        for band, top in ((bands[0][0]["ring_a"], False), (bands[-1][0]["ring_b"], True)):
            z = band["z"]
            sheets["cap:%d" % z] = {"chart": _cap_chart(z, top), "verts": [tuple(v) + (z,) for v in band["vertices"]],
                                    "source": {"cap": z}}
    for uid in sorted(sheets):
        rec = sheets[uid]
        uv = None if rec["chart"] is None else [_chart_uv(rec["chart"], p) for p in rec["verts"]]
        if uv is None or any(c.denominator != 1 for p in uv for c in p):
            raise _Fail("chart-not-admissible", {"sheet": uid})
        rec["outline"] = [[int(u), int(v)] for u, v in uv]
    for uid in sorted(sheets):
        made = _o2(o2.make_sheet(sheets[uid]["outline"]), "sheet %s make_sheet" % uid)["sheet"]
        sheets[uid]["value"] = made
        sheets[uid]["source"]["o2_digest_before"] = o2.digest(made)
    for entry in plan["creases"] + plan["angles"]:
        if entry["sheet"] not in sheets:
            raise _Fail("unknown-sheet", {"plan_sheet": entry["sheet"]})

    # shared 3D segments from O1's adjacency (contract 7.2 step 6)
    pairs = []
    for band, uids in bands:
        for k, (ia, ib) in enumerate(band["lateral_edges"]):
            seg = (tuple(band["ring_a"]["vertices"][ia]) + (band["ring_a"]["z"],),
                   tuple(band["ring_b"]["vertices"][ib]) + (band["ring_b"]["z"],))
            pairs.append(("lateral", uids[k], uids[(k + 1) % len(uids)], seg))
    for (below, _), (above, _) in zip(bands, bands[1:]):
        z_lo, z, z_hi = below["ring_a"]["z"], below["ring_b"]["z"], above["ring_b"]["z"]
        for a, b, n in _ring_edges([tuple(v) for v in below["ring_b"]["vertices"]]):
            pairs.append(("ring", "band:%d:%d:%d:%d" % (z_lo, z, n[0], n[1]), "band:%d:%d:%d:%d" % (z, z_hi, n[0], n[1]),
                          (a + (z,), b + (z,))))
    if plan["caps"] == "both":
        for band, ring_key in ((bands[0][0], "ring_a"), (bands[-1][0], "ring_b")):
            ring, z = band[ring_key]["vertices"], band[ring_key]["z"]
            lo, hi = band["ring_a"]["z"], band["ring_b"]["z"]
            for a, b, n in _ring_edges([tuple(v) for v in ring]):
                pairs.append(("cap", "band:%d:%d:%d:%d" % (lo, hi, n[0], n[1]), "cap:%d" % z, (a + (z,), b + (z,))))
    generated = {"%s:%s|%s" % ((kind,) + tuple(sorted((u, v)))) for kind, u, v, _ in pairs}
    for sid in sorted(plan["dihedral_override"]):
        if sid not in generated:
            raise _Fail("unknown-seam", {"dihedral_override": sid})
    if len(sheets) > SHEETS_MAX or len(pairs) > SEAMS_MAX:
        raise _Fail("out-of-bounds", "the composition has %d sheets and %d seams" % (len(sheets), len(pairs)))

    out_sheets = []
    failed = False
    for uid in sorted(sheets):
        recipe = [{"face": c["face"], "p": list(c["p"]), "q": list(c["q"]), "assignment": c["assignment"]}
                  for c in plan["creases"] if c["sheet"] == uid]
        angles = [{"endpoints": [[list(c) for c in e] for e in a["endpoints"]], "angle": a["angle"]}
                  for a in plan["angles"] if a["sheet"] == uid]
        value = sheets[uid]["value"]
        for c in recipe:
            res = o2.insert_crease(value, c["face"], c["p"], c["q"], c["assignment"])
            if not res["ok"]:
                failed = True
                break
            value = res["sheet"]
        sheets[uid]["source"]["o2_digest_after"] = o2.digest(value)
        ring = _canonical([tuple(v) for v in value["outline"]])
        extra = [_fpt(e) for c in value["creases"] for e in c["endpoints"]]
        sheets[uid]["ring"], sheets[uid]["bps"] = ring, _breakpoints(ring, extra)
        out_sheets.append({"uid": uid, "outline": sheets[uid]["outline"], "creases": recipe, "angles": angles})

    root_uid = min(sheets)
    e1, e2, e3, o = sheets[root_uid]["chart"]
    root = {"sheet": root_uid, "rotation": [[_rat_out(col[i]) for col in (e1, e2, e3)] for i in range(3)],
            "translation": list(o)}
    seams = []
    if not failed:
        for kind, u, v, (x3, y3) in pairs:
            p_uid, q_uid = sorted((u, v))
            chains = []
            for uid in (p_uid, q_uid):
                rec = sheets[uid]
                a, b = (tuple(int(c) for c in _chart_uv(rec["chart"], p)) for p in (x3, y3))
                edge = (a, b) if (a, b) in rec["bps"] else (b, a)
                chains.append([i for i in _intervals(uid, rec["ring"], rec["bps"]) if (i[1], i[2]) == edge])
            chart_p = sheets[p_uid]["chart"]
            (_, a, b, _, _) = chains[0][0]
            t = _unit(tuple(float((b[0] - a[0]) * chart_p[0][i] + (b[1] - a[1]) * chart_p[1][i]) for i in range(3)))
            sid = "%s:%s|%s" % (kind, p_uid, q_uid)
            theta = plan["dihedral_override"].get(
                sid, _dihedral(tuple(float(c) for c in chart_p[2]), tuple(float(c) for c in sheets[q_uid]["chart"][2]), t))
            seam = {"id": sid, "a": {"sheet": p_uid, "chain": [_iid_out(i) for i in chains[0]]},
                    "b": {"sheet": q_uid, "chain": [_iid_out(i) for i in chains[1]]}, "dihedral": theta}
            if plan["gap_tolerance_q"] > 0:
                seam.update(gap_tolerance_q=plan["gap_tolerance_q"], tolerance_source=plan["tolerance_source"])
            seams.append(seam)
    assembly_input = {"version": INPUT_VERSION, "sheets": out_sheets, "root": root,
                      "seams": sorted(seams, key=lambda s: s["id"])}
    # with a failed insertion the seams are left out: assemble's sheet step reports the error in its order
    res = _assemble(assembly_input)
    provenance = {"dissolved_stations": dissolved,
                  "sheets": {u: dict(sheets[u]["source"], **res["provenance"]["sheets"][u]) for u in sorted(sheets)}}
    return {"ok": True, "assembly_input": assembly_input, "provenance": provenance,
            "assembly": res["assembly"], "report": res["report"]}


# ------------------------------------------------------------------ canonical form and digest (contract 9)

def canonical_json(obj):
    """Canonical JSON of contract 9 (as O1 v1.1 section 4.2)."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def digest(assembly):
    """SHA-256 of the canonical JSON of the exact part of an assembly (contract 9)."""
    return hashlib.sha256(canonical_json(assembly).encode("ascii")).hexdigest()
