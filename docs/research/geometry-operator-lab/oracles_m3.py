"""Independent oracles for laboratory milestone M3 (seams and O1 + O2 composition), per
m3-seam-composition-contract.md v1.1 section 12.2.

RESEARCH ARTEFACT ONLY (owner decisions D-11, D-12, D-13). This module never imports m3.py, o1.py,
o1v2.py or o2.py (a test checks its import statements). It imports oracles.py only, for the O1 hull
oracle H, and oracles.py imports none of them either. Python 3 standard library only.

Oracles (contract 12.2):
- BI: boundary intervals from an outline and the crease endpoints alone (point-on-segment tests).
- CH: chart isometry and orientation against the 3D face.
- QP: placements by quaternions along a breadth-first search rebuilt from the seam list, with the anchor
  frames of contract 5.2 recomputed from the posed outlines (a two-step axis alignment, not a frame matrix).
- RES: r_pos from the QP placements; r_rot from the closure quaternion as 2 atan2(|v|, |w|).
- TOP: vertex classes by union-find, chi, and the corner-graph path/cycle check (M1).
- ANG: class totals from face rings; dihedrals by the repository convention from Newell normals.
- OP: the O1 3D vertices from oracle H of oracles.py (brute-force hull facets).
- CF: the closed forms are written in m3-fixtures.json; the tests compare this module against them.
The crease replay is an independent clip-and-hull split with the O2 naming rule (O2 contract 3.5), and the
sheet pose is an independent quaternion pose (O2 contract 4.2), so no O2 code is used.
"""
import math
from fractions import Fraction

import oracles as hull_oracle

Q_PER_L = 10 ** 6
ANGLE_LIMIT = 180
ROT_STEP_DEG = 1e-7
FLAT_TOTAL_BAND_DEG = 1e-9


# ------------------------------------------------------------------ exact values

def rat(v):
    return Fraction(v[0], v[1])


def rat_out(x):
    x = Fraction(x)
    return [x.numerator, x.denominator]


def point(p):
    """[[xn, xd], [yn, yd]] or [x, y] integers -> (Fraction, Fraction)."""
    if isinstance(p[0], list):
        return (rat(p[0]), rat(p[1]))
    return (Fraction(p[0]), Fraction(p[1]))


def point_out(p):
    return [rat_out(p[0]), rat_out(p[1])]


def int_point_out(p):
    return [int(p[0]), int(p[1])]


def cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def area2(ring):
    n = len(ring)
    return sum(ring[i][0] * ring[(i + 1) % n][1] - ring[(i + 1) % n][0] * ring[i][1] for i in range(n))


def canonical_ring(poly):
    """Counter-clockwise seen from +z, starting at the lexicographically smallest vertex."""
    ring = list(poly)
    if area2(ring) < 0:
        ring.reverse()
    k = ring.index(min(ring))
    return ring[k:] + ring[:k]


def hull(points):
    """Exact monotone-chain convex hull, counter-clockwise, collinear points removed."""
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def half(seq):
        h = []
        for p in seq:
            while len(h) >= 2 and cross(h[-2], h[-1], p) <= 0:
                h.pop()
            h.append(p)
        return h

    return half(pts)[:-1] + half(list(reversed(pts)))[:-1]


def outline_cause(pts):
    """The O2 make_sheet code an integer outline would get, or None (O2 contract 2 and 6, re-derived)."""
    if len(set(pts)) != len(pts):
        return "duplicate-vertex"
    n = len(pts)
    if n < 3:
        return "out-of-bounds"
    for i in range(n):
        if cross(pts[i], pts[(i + 1) % n], pts[(i + 2) % n]) == 0:
            return "collinear-vertex"
    if len(hull(pts)) != n or canonical_ring(hull(pts)) != canonical_ring(pts):
        return "non-convex-panel"
    return None


# ------------------------------------------------------------------ mini O2: crease replay (independent)

def _side(p, q, v):
    return cross(p, q, v)


def _on_open_segment(x, a, b):
    if cross(a, b, x) != 0 or x == a or x == b:
        return False
    return min(a[0], b[0]) <= x[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= x[1] <= max(a[1], b[1])


def _clip(ring, p, q, sign):
    cand = [v for v in ring if sign * _side(p, q, v) >= 0]
    n = len(ring)
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        sa, sb = _side(p, q, a), _side(p, q, b)
        if sa * sb < 0:
            t = Fraction(sa) / (sa - sb)
            cand.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
    return canonical_ring(hull(cand))


def replay(outline, creases):
    """Apply a crease recipe [{"face", "p", "q", "assignment"}] to an integer outline.

    Returns {"faces": {id: ring}, "creases": [((P0, P1), assignment)], "ring": outline ring} with the current
    faces only, or {"error": code}. Faces are named by the O2 rule: X.a holds the smallest vertex of X
    off the line."""
    pts = [(int(x), int(y)) for x, y in outline]
    cause = outline_cause(pts)
    if cause is not None:
        return {"error": cause}
    ring = canonical_ring([(Fraction(x), Fraction(y)) for x, y in pts])
    faces = {"F": ring}
    retired = set()
    made = []
    for c in creases:
        fid = c["face"]
        p, q = point(c["p"]), point(c["q"])
        if fid in retired:
            return {"error": "not-a-leaf"}
        if fid not in faces:
            return {"error": "unknown-face"}
        if p == q:
            return {"error": "degenerate-line"}
        f = faces[fid]
        s = [_side(p, q, v) for v in f]
        if all(x > 0 for x in s) or all(x < 0 for x in s):
            return {"error": "line-misses-panel"}
        if not (any(x > 0 for x in s) and any(x < 0 for x in s)):
            return {"error": "line-touches-boundary"}
        pos, neg = _clip(f, p, q, 1), _clip(f, p, q, -1)
        ends = sorted(v for v in pos if _side(p, q, v) == 0)
        for (e0, e1), _ in made:
            if any(_on_open_segment(x, e0, e1) for x in ends):
                return {"error": "splits-crease"}
        first = min(v for v, sv in zip(f, s) if sv != 0)
        a_piece, b_piece = (pos, neg) if first in pos else (neg, pos)
        del faces[fid]
        retired.add(fid)
        faces[fid + ".a"] = a_piece
        faces[fid + ".b"] = b_piece
        made.append(((ends[0], ends[1]), c["assignment"]))
    return {"faces": faces, "creases": made, "ring": ring}


def face_of_segment(faces, a, b):
    """The current face whose ring has a then b as consecutive vertices (counter-clockwise)."""
    for fid, ring in faces.items():
        n = len(ring)
        for i in range(n):
            if ring[i] == a and ring[(i + 1) % n] == b:
                return fid
    return None


# ------------------------------------------------------------------ quaternions and rigid motions

def qmul(a, b):
    w1, x1, y1, z1 = a
    w2, x2, y2, z2 = b
    return (w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2)


def qconj(q):
    return (q[0], -q[1], -q[2], -q[3])


def qrot(q, v):
    r = qmul(qmul(q, (0.0, v[0], v[1], v[2])), qconj(q))
    return (r[1], r[2], r[3])


def qaxis(u, deg):
    h = math.radians(deg) / 2.0
    s = math.sin(h)
    return (math.cos(h), s * u[0], s * u[1], s * u[2])


def q_angle_deg(q):
    v = math.sqrt(q[1] * q[1] + q[2] * q[2] + q[3] * q[3])
    return math.degrees(2.0 * math.atan2(v, abs(q[0])))


def q_from_matrix(m):
    """Shepperd's method for a proper rotation matrix of floats."""
    tr = m[0][0] + m[1][1] + m[2][2]
    cands = [tr, m[0][0], m[1][1], m[2][2]]
    k = max(range(4), key=lambda i: cands[i])
    if k == 0:
        w = math.sqrt(1.0 + tr) / 2.0
        q = (w, (m[2][1] - m[1][2]) / (4 * w), (m[0][2] - m[2][0]) / (4 * w), (m[1][0] - m[0][1]) / (4 * w))
    elif k == 1:
        x = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) / 2.0
        q = ((m[2][1] - m[1][2]) / (4 * x), x, (m[0][1] + m[1][0]) / (4 * x), (m[0][2] + m[2][0]) / (4 * x))
    elif k == 2:
        y = math.sqrt(1.0 - m[0][0] + m[1][1] - m[2][2]) / 2.0
        q = ((m[0][2] - m[2][0]) / (4 * y), (m[0][1] + m[1][0]) / (4 * y), y, (m[1][2] + m[2][1]) / (4 * y))
    else:
        z = math.sqrt(1.0 - m[0][0] - m[1][1] + m[2][2]) / 2.0
        q = ((m[1][0] - m[0][1]) / (4 * z), (m[0][2] + m[2][0]) / (4 * z), (m[1][2] + m[2][1]) / (4 * z), z)
    n = math.sqrt(sum(c * c for c in q))
    return tuple(c / n for c in q)


def sub3(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def add3(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def dot3(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross3(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm3(a):
    return math.sqrt(dot3(a, a))


def unit3(a):
    n = norm3(a)
    return (a[0] / n, a[1] / n, a[2] / n)


def dist3(a, b):
    return norm3(sub3(a, b))


def q_shortest_arc(a, b):
    """Unit quaternion taking unit vector a to unit vector b."""
    c = cross3(a, b)
    d = dot3(a, b)
    if d < -1.0 + 1e-12:
        helper = (1.0, 0.0, 0.0) if abs(a[0]) < 0.9 else (0.0, 1.0, 0.0)
        axis = unit3(cross3(a, helper))
        return (0.0, axis[0], axis[1], axis[2])
    q = (1.0 + d, c[0], c[1], c[2])
    n = math.sqrt(sum(x * x for x in q))
    return tuple(x / n for x in q)


def q_align(x_from, z_from, x_to, z_to):
    """The rotation taking x_from to x_to and z_from to z_to: a shortest arc for x, then a turn about x_to."""
    q1 = q_shortest_arc(x_from, x_to)
    z1 = qrot(q1, z_from)
    ang = math.degrees(math.atan2(dot3(cross3(z1, z_to), x_to), dot3(z1, z_to)))
    return qmul(qaxis(x_to, ang), q1)


def g_apply(g, v):
    return add3(qrot(g[0], v), g[1])


def g_compose(g1, g2):
    return (qmul(g1[0], g2[0]), add3(qrot(g1[0], g2[1]), g1[1]))


def g_inverse(g):
    qi = qconj(g[0])
    t = qrot(qi, g[1])
    return (qi, (-t[0], -t[1], -t[2]))


def newell_unit(poly):
    n = [0.0, 0.0, 0.0]
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    return unit3(tuple(n))


def to_l(x):
    return float(Fraction(x) / Q_PER_L)


def rest3(p):
    return (to_l(p[0]), to_l(p[1]), 0.0)


def convention_angle(n_p, n_q, t):
    """theta = atan2(-dot(nP x nQ, t), dot(nP, nQ)) in degrees (contract 4.4)."""
    return math.degrees(math.atan2(-dot3(cross3(n_p, n_q), t), dot3(n_p, n_q)))


# ------------------------------------------------------------------ sheet pose (independent, O2 contract 4.2)

def pose_sheet(faces, creases, angles):
    """faces {id: ring}, creases [((P0, P1), assignment)], angles {(P0, P1): deg}. Root: the face with the
    smallest canonical ring. Returns (root, {id: [(x, y, z) in L]})."""
    root = min(faces, key=lambda f: faces[f])
    nbr = {f: [] for f in faces}
    for (p0, p1), _ in creases:
        sides = [f for f, ring in faces.items() if p0 in ring and p1 in ring]
        a, b = sides
        nbr[a].append((b, (p0, p1)))
        nbr[b].append((a, (p0, p1)))
    tf = {root: ((1.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0))}
    queue = [root]
    while queue:
        par = queue.pop(0)
        for child, (p0, p1) in nbr[par]:
            if child in tf:
                continue
            ring = faces[par]
            c = (sum(v[0] for v in ring) / len(ring), sum(v[1] for v in ring) / len(ring))
            dx, dy = to_l(p1[0] - p0[0]), to_l(p1[1] - p0[1])
            ln = math.hypot(dx, dy)
            u = (dx / ln, dy / ln, 0.0)
            if cross(p0, p1, c) > 0:
                u = (-u[0], -u[1], 0.0)
            rq = qaxis(u, angles.get((p0, p1), 0))
            base = rest3(p0)
            local = (rq, sub3(base, qrot(rq, base)))
            tf[child] = g_compose(tf[par], local)
            queue.append(child)
    return root, {f: [g_apply(tf[f], rest3(v)) for v in ring] for f, ring in faces.items()}


# ------------------------------------------------------------------ BI: boundary intervals

def edges_of(ring):
    return [(ring[i], ring[(i + 1) % len(ring)]) for i in range(len(ring))]


def param_on(a, b, x):
    """Exact parameter t of x on the closed segment ab, or None."""
    if cross(a, b, x) != 0:
        return None
    d = (b[0] - a[0], b[1] - a[1])
    t = Fraction((x[0] - a[0]) * d[0] + (x[1] - a[1]) * d[1]) / (d[0] * d[0] + d[1] * d[1])
    return t if 0 <= t <= 1 else None


def breakpoints(ring, extra):
    """{(a, b): sorted parameters} for every counter-clockwise edge: 0, 1 and every extra point on it."""
    out = {}
    for a, b in edges_of(ring):
        ts = {Fraction(0), Fraction(1)}
        for x in extra:
            t = param_on(a, b, x)
            if t is not None:
                ts.add(t)
        out[(a, b)] = sorted(ts)
    return out


def make_id(uid, a, b, t0, t1):
    return {"sheet": uid, "edge": [int_point_out(a), int_point_out(b)], "t": [rat_out(t0), rat_out(t1)]}


def interval_ids(uid, ring, extra):
    """The current interval ids of a sheet in boundary order (contract 3.4)."""
    out = []
    bps = breakpoints(ring, extra)
    for a, b in edges_of(ring):
        ts = bps[(a, b)]
        out.extend(make_id(uid, a, b, ts[i], ts[i + 1]) for i in range(len(ts) - 1))
    return out


def id_parts(iid):
    a, b = iid["edge"]
    return iid["sheet"], (Fraction(a[0]), Fraction(a[1])), (Fraction(b[0]), Fraction(b[1])), rat(iid["t"][0]), rat(iid["t"][1])


def id_key(iid):
    """Sort key of contract 3.2: sheet (code point), edge start, edge end, t0 (then t1)."""
    s, a, b, t0, t1 = id_parts(iid)
    return (s, a, b, t0, t1)


def id_point(iid, which):
    _, a, b, t0, t1 = id_parts(iid)
    t = t0 if which == 0 else t1
    return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))


def classify_id(uid, ring, extra, iid, bps=None):
    """('current' | 'stale' | 'invalid', children) of an interval id against a sheet (contract 3.3 I4, 8)."""
    s, a, b, t0, t1 = id_parts(iid)
    if s != uid:
        return "invalid", None
    if bps is None:
        bps = breakpoints(ring, extra)
    if (a, b) not in bps or t0 >= t1:
        return "invalid", None
    ts = bps[(a, b)]
    if t0 not in ts or t1 not in ts:
        return "invalid", None
    inner = [t for t in ts if t0 < t < t1]
    if inner:
        cuts = [t0] + inner + [t1]
        return "stale", [make_id(uid, a, b, cuts[i], cuts[i + 1]) for i in range(len(cuts) - 1)]
    return "current", None


def remap(uid, old_ring, old_extra, new_ring, new_extra):
    """{"kept", "split"} of contract 3.4, or "not-a-refinement"."""
    if old_ring != new_ring:
        return "not-a-refinement"
    old_b, new_b = breakpoints(old_ring, old_extra), breakpoints(new_ring, new_extra)
    if any(not set(old_b[e]) <= set(new_b[e]) for e in old_b):
        return "not-a-refinement"
    kept, split = [], []
    for iid in interval_ids(uid, old_ring, old_extra):
        state, children = classify_id(uid, new_ring, new_extra, iid)
        if state == "current":
            kept.append(iid)
        else:
            split.append({"id": iid, "children": children})
    return {"kept": kept, "split": split}


def chain_points(chain):
    pts = [id_point(chain[0], 0)]
    pts.extend(id_point(i, 1) for i in chain)
    return pts


def chain_order_code(chain):
    """None if consecutive in boundary order, else chain-order or chain-discontinuous (contract 4.3 item 2)."""
    if all(id_point(chain[i], 1) == id_point(chain[i + 1], 0) for i in range(len(chain) - 1)):
        return None
    if all(id_point(chain[i], 0) == id_point(chain[i + 1], 1) for i in range(len(chain) - 1)):
        return "chain-order"
    return "chain-discontinuous"


def canonical_sides(seam):
    a, b = seam["a"], seam["b"]
    return (a, b) if id_key(a["chain"][0]) <= id_key(b["chain"][0]) else (b, a)


def sq_len(iid):
    p, q = id_point(iid, 0), id_point(iid, 1)
    return (q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2


# ------------------------------------------------------------------ exact validation (contract 4.3 and 8)

def sheet_state(s):
    """Replay of one assemble-input sheet: {"ring", "faces", "creases", "extra" (crease endpoints),
    "breakpoints"}, or {"error": O2 code}."""
    rep = replay(s["outline"], s.get("creases", []))
    if "error" in rep:
        return rep
    rep["extra"] = [e for (ends, _) in rep["creases"] for e in ends]
    rep["breakpoints"] = breakpoints(rep["ring"], rep["extra"])
    return rep


def rotation_problem(rows):
    """None for an exact proper rotation, else improper-rotation (exact Fractions)."""
    r = [[rat(c) for c in row] for row in rows]
    for i in range(3):
        for j in range(3):
            if sum(r[k][i] * r[k][j] for k in range(3)) != (1 if i == j else 0):
                return "improper-rotation"
    det = (r[0][0] * (r[1][1] * r[2][2] - r[1][2] * r[2][1]) - r[0][1] * (r[1][0] * r[2][2] - r[1][2] * r[2][0])
           + r[0][2] * (r[1][0] * r[2][1] - r[1][1] * r[2][0]))
    return None if det == 1 else "improper-rotation"


def classify_assembly(inp, bounds=True):
    """The code the contract assigns to a well-formed assemble input (steps 2 to 6 of contract 8), or None.
    Malformed inputs are not classified here. With bounds=False the step-2 bounds are skipped."""
    sheets, seams, root = inp["sheets"], inp["seams"], inp["root"]
    if bounds:
        if len(sheets) > 256 or len(seams) > 1024:
            return "out-of-bounds"
        for e in seams:
            if len(e["a"]["chain"]) > 1024 or len(e["b"]["chain"]) > 1024 or e.get("gap_tolerance_q", 0) > 10 ** 9:
                return "out-of-bounds"
        if any(abs(c) > 10 ** 9 for c in root["translation"]):
            return "out-of-bounds"
        if any(abs(c) > 10 ** 30 for row in root["rotation"] for r in row for c in r):
            return "out-of-bounds"
    uids = [s["uid"] for s in sheets]
    if len(set(uids)) != len(uids):
        return "duplicate-sheet"
    info = {}
    for s in sorted(sheets, key=lambda x: x["uid"]):
        rep = sheet_state(s)
        if "error" in rep:
            return "operator-rejected"
        keys = {ends: a for ends, a in rep["creases"]}
        for ang in s.get("angles", []):
            ends = tuple(sorted(point(e) for e in ang["endpoints"]))
            if ends not in keys:
                return "unknown-crease"
        for ang in s.get("angles", []):
            if abs(ang["angle"]) >= ANGLE_LIMIT:
                return "operator-rejected"
        for ang in s.get("angles", []):
            ends = tuple(sorted(point(e) for e in ang["endpoints"]))
            if (keys[ends] == "valley" and ang["angle"] < 0) or (keys[ends] == "mountain" and ang["angle"] > 0):
                return "operator-rejected"
        info[s["uid"]] = rep
    if root["sheet"] not in info:
        return "unknown-sheet"
    if rotation_problem(root["rotation"]):
        return "improper-rotation"
    used = set()
    ids = [e["id"] for e in seams]
    if len(set(ids)) != len(ids):
        return "duplicate-seam"
    for e in sorted(seams, key=lambda x: x["id"]):
        sides = (e["a"], e["b"])
        if any(side["sheet"] not in info for side in sides):
            return "unknown-sheet"
        for side in sides:
            rep = info[side["sheet"]]
            for iid in side["chain"]:
                state, _ = classify_id(side["sheet"], rep["ring"], rep["extra"], iid, rep["breakpoints"])
                if state == "invalid":
                    return "invalid-boundary-id"
                if state == "stale":
                    return "stale-boundary-id"
        for side in sides:
            c = chain_order_code(side["chain"])
            if c:
                return c
        local = set()
        for side in sides:
            for iid in side["chain"]:
                k = id_key(iid)
                if k in local or k in used:
                    return "boundary-reused"
                local.add(k)
        if len(e["a"]["chain"]) != len(e["b"]["chain"]):
            return "count-mismatch"
        n = len(e["a"]["chain"])
        for i in range(n):
            if sq_len(e["a"]["chain"][i]) != sq_len(e["b"]["chain"][n - 1 - i]):
                return "length-mismatch"
        if abs(e["dihedral"]) >= ANGLE_LIMIT:
            return "angle-out-of-range"
        used |= local
    reached = {root["sheet"]}
    grew = True
    while grew:
        grew = False
        for e in seams:
            pair = {e["a"]["sheet"], e["b"]["sheet"]}
            if pair & reached and not pair <= reached:
                reached |= pair
                grew = True
    return None if reached == set(info) else "disconnected-assembly"


# ------------------------------------------------------------------ QP, RES, TOP, ANG: the assembly oracle

def _angle_at(ring, x):
    i = ring.index(x)
    a, b = ring[i - 1], ring[(i + 1) % len(ring)]
    u = (a[0] - x[0], a[1] - x[1])
    w = (b[0] - x[0], b[1] - x[1])
    c = u[0] * w[1] - u[1] * w[0]
    d = u[0] * w[0] + u[1] * w[1]
    return math.degrees(math.atan2(abs(float(c)), float(d)))


class _UnionFind:
    """Encapsulated union-find state for vertex classes."""

    def __init__(self, items):
        self.parent = {x: x for x in items}

    def find(self, x):
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def assemble_oracle(inp):
    """Placements, residuals, verdicts, dihedrals and topology of a valid assemble input (contract 5, 6)."""
    sheets = {}
    for s in inp["sheets"]:
        rep = sheet_state(s)
        angles = {tuple(sorted(point(e) for e in a["endpoints"])): a["angle"] for a in s.get("angles", [])}
        root_face, posed = pose_sheet(rep["faces"], rep["creases"], angles)
        rep.update({"posed": posed, "root_face": root_face, "angle_map": angles,
                    "intervals": interval_ids(s["uid"], rep["ring"], rep["extra"])})
        sheets[s["uid"]] = rep

    def posed_at(uid, fid, x):
        rep = sheets[uid]
        return rep["posed"][fid][rep["faces"][fid].index(x)]

    seams = {}
    for e in inp["seams"]:
        p_side, q_side = canonical_sides(e)
        n = len(p_side["chain"])
        rec = {"id": e["id"], "theta": e["dihedral"], "g": e.get("gap_tolerance_q", 0), "n": n}
        for tag, side in (("P", p_side), ("Q", q_side)):
            uid = side["sheet"]
            rep = sheets[uid]
            pts = chain_points(side["chain"])
            fids = [face_of_segment(rep["faces"], id_point(i, 0), id_point(i, 1)) for i in side["chain"]]
            posed = [posed_at(uid, fids[min(j, n - 1)], pts[j]) for j in range(n + 1)]
            rec[tag] = {"sheet": uid, "chain": side["chain"], "pts": pts, "faces": fids, "posed": posed}
        P, Qs = rec["P"], rec["Q"]
        p0, p1 = P["posed"][0], P["posed"][1]
        x_p = unit3(sub3(p1, p0))
        z_p = newell_unit(sheets[P["sheet"]]["posed"][P["faces"][0]])
        qn, qn1 = Qs["posed"][n], Qs["posed"][n - 1]
        x_q = unit3(sub3(qn1, qn))
        z_q = newell_unit(sheets[Qs["sheet"]]["posed"][Qs["faces"][n - 1]])
        qa = q_align(x_q, z_q, x_p, z_p)
        qx = qmul(qaxis((-x_p[0], -x_p[1], -x_p[2]), e["dihedral"]), qa)
        rec["X"] = (qx, sub3(p0, qrot(qx, qn)))
        rec["anchor_len"] = dist3(p0, p1)
        seams[e["id"]] = rec

    root = inp["root"]
    rot = [[float(rat(c)) for c in row] for row in root["rotation"]]
    g_root = (q_from_matrix(rot), tuple(to_l(c) for c in root["translation"]))
    place = {root["sheet"]: g_root}
    depth = {root["sheet"]: 0}
    placed_by = {root["sheet"]: None}
    order = [root["sheet"]]
    kind = {}
    queue = [root["sheet"]]
    while queue:
        s = queue.pop(0)
        for sid in sorted(seams):
            rec = seams[sid]
            ps, qs = rec["P"]["sheet"], rec["Q"]["sheet"]
            if s not in (ps, qs) or sid in kind:
                continue
            other = qs if s == ps else ps
            if ps == qs or other in place:
                kind[sid] = "closing"
                continue
            kind[sid] = "tree"
            if s == ps:
                place[qs] = g_compose(place[ps], rec["X"])
            else:
                place[ps] = g_compose(place[qs], g_inverse(rec["X"]))
            depth[other] = depth[s] + 1
            placed_by[other] = sid
            order.append(other)
            queue.append(other)

    world = []
    for uid, rep in sheets.items():
        for fid, verts in rep["posed"].items():
            world.extend(g_apply(place[uid], v) for v in verts)
    lo = [min(v[i] for v in world) for i in range(3)]
    hi = [max(v[i] for v in world) for i in range(3)]
    big_s = max(1.0, math.sqrt(sum((hi[i] - lo[i]) ** 2 for i in range(3))))
    tau = 1e-9 * big_s

    out_seams = {}
    for sid, rec in seams.items():
        P, Qs, n = rec["P"], rec["Q"], rec["n"]
        gp, gq = place[P["sheet"]], place[Qs["sheet"]]
        r_pos = max(dist3(g_apply(gp, P["posed"][j]), g_apply(gq, Qs["posed"][n - j])) for j in range(n + 1))
        c = g_compose(g_compose(gp, rec["X"]), g_inverse(gq))
        r_rot = q_angle_deg(c[0])
        dsum = depth[P["sheet"]] + depth[Qs["sheet"]] + 2
        local = [abs(x) for uid in {P["sheet"], Qs["sheet"]} for f in sheets[uid]["posed"].values() for v in f for x in v]
        m_e = max([1.0] + local)
        g = rec["g"]
        tol_pos = g * 1e-6 + dsum * tau
        tol_rot = dsum * ROT_STEP_DEG
        ell = rec["anchor_len"]
        if g > 0:
            tol_rot += math.degrees(2.0 * math.asin(min(1.0, g * 1e-6 / (2.0 * ell))))
        judged = ell >= 1e-3 * m_e
        is_tree = kind[sid] == "tree"
        if r_pos > tol_pos or (not is_tree and judged and r_rot > tol_rot):
            verdict = "open"
        elif is_tree or (judged and r_rot <= tol_rot):
            verdict = "closed"
        else:
            verdict = "not-verified"
        measured = []
        for i in range(n):
            a3 = g_apply(gp, P["posed"][i])
            b3 = g_apply(gp, P["posed"][i + 1])
            n_p = qrot(gp[0], newell_unit(sheets[P["sheet"]]["posed"][P["faces"][i]]))
            n_q = qrot(gq[0], newell_unit(sheets[Qs["sheet"]]["posed"][Qs["faces"][n - 1 - i]]))
            measured.append(convention_angle(n_p, n_q, unit3(sub3(b3, a3))) if verdict == "closed" else None)
        out_seams[sid] = {"kind": kind[sid], "P": P["sheet"], "Q": Qs["sheet"], "P_chain": P["chain"],
                          "Q_chain": Qs["chain"], "r_pos": r_pos, "r_rot": r_rot, "tol_pos": tol_pos,
                          "tol_rot": tol_rot, "judged": judged, "verdict": verdict, "measured": measured,
                          "M_e": m_e, "depth_sum": dsum, "anchor_len": ell, "pairs": n}

    nodes = [(uid, x) for uid, rep in sheets.items() for x in sorted(set(v for r in rep["faces"].values() for v in r))]
    uf = _UnionFind(nodes)
    seamed = set()
    links = []
    for sid, rec in seams.items():
        P, Qs, n = rec["P"], rec["Q"], rec["n"]
        for j in range(n + 1):
            uf.union((P["sheet"], P["pts"][j]), (Qs["sheet"], Qs["pts"][n - j]))
        for side in (P, Qs):
            for iid in side["chain"]:
                seamed.add(id_key(iid))
        for i in range(n):
            fa, fb = P["faces"][i], Qs["faces"][n - 1 - i]
            links.append(((P["sheet"], fa, P["pts"][i]), (Qs["sheet"], fb, Qs["pts"][n - i])))
            links.append(((P["sheet"], fa, P["pts"][i + 1]), (Qs["sheet"], fb, Qs["pts"][n - 1 - i])))
    for uid, rep in sheets.items():
        for (p0, p1), _ in rep["creases"]:
            sides = [f for f, ring in rep["faces"].items() if p0 in ring and p1 in ring]
            for x in (p0, p1):
                links.append(((uid, sides[0], x), (uid, sides[1], x)))
    groups = {}
    for node in nodes:
        groups.setdefault(uf.find(node), []).append(node)
    all_ids = {uid: rep["intervals"] for uid, rep in sheets.items()}
    classes = []
    for members in groups.values():
        members = sorted(members)
        interior = True
        total = 0.0
        corners = set()
        for uid, x in members:
            for iid in all_ids[uid]:
                if x in (id_point(iid, 0), id_point(iid, 1)) and id_key(iid) not in seamed:
                    interior = False
            for fid, ring in sheets[uid]["faces"].items():
                if x in ring:
                    total += _angle_at(ring, x)
                    corners.add((uid, fid, x))
        edges = [(a, b) for a, b in links if a in corners and b in corners]
        deg = {c: 0 for c in corners}
        for a, b in edges:
            deg[a] += 1
            deg[b] += 1
        cuf = _UnionFind(sorted(corners))
        for a, b in edges:
            cuf.union(a, b)
        connected = len({cuf.find(c) for c in corners}) == 1
        shape = None
        if connected and all(d <= 2 for d in deg.values()):
            if len(edges) == len(corners) and all(d == 2 for d in deg.values()):
                shape = "cycle"
            elif len(edges) == len(corners) - 1:
                shape = "path"
        classes.append({"members": members, "interior": interior, "total": total, "corner_graph": shape})
    classes.sort(key=lambda c: c["members"])
    n_creases = sum(len(rep["creases"]) for rep in sheets.values())
    n_pairs = sum(rec["n"] for rec in seams.values())
    n_free = sum(1 for ids in all_ids.values() for iid in ids if id_key(iid) not in seamed)
    n_faces = sum(len(rep["faces"]) for rep in sheets.values())
    chi = len(classes) - (n_creases + n_pairs + n_free) + n_faces
    for sid, rec in out_seams.items():
        band = rec["depth_sum"] * ROT_STEP_DEG
        flat = all(t is not None and abs(t) <= band for t in rec["measured"])
        touched = {uf.find((rec["P"], x)) for x in seams[sid]["P"]["pts"]}
        totals_ok = all(abs(c["total"] - 360.0) <= FLAT_TOTAL_BAND_DEG for c in classes
                        if c["interior"] and uf.find(c["members"][0]) in touched)
        rec["locally_dissolvable"] = rec["verdict"] == "closed" and flat and totals_ok
    verdicts = [r["verdict"] for r in out_seams.values()]
    closure = "closed" if all(v == "closed" for v in verdicts) else ("open" if "open" in verdicts else "not-verified")
    return {"placements": place, "depth": depth, "order": order, "placed_by": placed_by, "seams": out_seams,
            "S": big_s, "tau": tau, "closure": closure, "classes": classes, "chi": chi,
            "edges": {"creases": n_creases, "seam_pairs": n_pairs, "free": n_free}, "faces": n_faces,
            "sheets": sheets}


def world_vertices(result, uid):
    """The assembled vertices of one sheet: {rest point: (x, y, z)} under the oracle placement."""
    rep = result["sheets"][uid]
    g = result["placements"][uid]
    out = {}
    for fid, ring in rep["faces"].items():
        for x, v in zip(ring, rep["posed"][fid]):
            out[x] = g_apply(g, v)
    return out


# ------------------------------------------------------------------ CH and OP: charts and O1 faces

def isqrt_exact(n):
    r = math.isqrt(n)
    return r if r * r == n else None


def prim(v):
    g = 0
    for c in v:
        g = math.gcd(g, abs(c))
    return tuple(c // g for c in v)


def _facet_normal(facet, interior):
    pts = sorted(facet)
    a = pts[0]
    for b in pts[1:]:
        for c in pts[1:]:
            n = cross3(sub3(b, a), sub3(c, a))
            if n != (0, 0, 0):
                n = prim(n)
                if dot3(n, sub3(interior, a)) > 0:
                    n = tuple(-x for x in n)
                return n
    raise ValueError("degenerate facet")


def band_faces(ring_lo, z_lo, ring_hi, z_hi):
    """Lateral faces of conv(A u B) from oracle H, each {"N", "n", "vertices" (3D integer set), "o"}."""
    pts = [(int(x), int(y), z_lo) for x, y in ring_lo] + [(int(x), int(y), z_hi) for x, y in ring_hi]
    centre = tuple(Fraction(sum(p[i] for p in pts), len(pts)) for i in range(3))
    out = []
    for facet in hull_oracle.lateral_facets(pts):
        big_n = _facet_normal(facet, centre)
        n = prim((big_n[0], big_n[1]))
        e1 = (-n[1], n[0])
        lower = sorted((p for p in facet if p[2] == z_lo), key=lambda p: p[0] * e1[0] + p[1] * e1[1])
        out.append({"N": big_n, "n": n, "vertices": set(facet), "o": lower[0], "z": (z_lo, z_hi)})
    return out


def lateral_chart(face):
    """The M3 chart of contract 2.3 (b): (e1, e2, e3, o) as exact Fractions, or None when |N| or |n| is
    irrational."""
    big_n, n = face["N"], face["n"]
    ln = isqrt_exact(n[0] * n[0] + n[1] * n[1])
    lbig = isqrt_exact(sum(c * c for c in big_n))
    if ln is None or lbig is None:
        return None
    e3 = tuple(Fraction(c, lbig) for c in big_n)
    e1 = (Fraction(-n[1], ln), Fraction(n[0], ln), Fraction(0))
    e2 = cross3(e3, e1)
    return e1, e2, e3, tuple(Fraction(c) for c in face["o"])


def cap_chart(z, top):
    one, zero = Fraction(1), Fraction(0)
    if top:
        return (one, zero, zero), (zero, one, zero), (zero, zero, one), (zero, zero, Fraction(z))
    return (one, zero, zero), (zero, -one, zero), (zero, zero, -one), (zero, zero, Fraction(z))


def chart_coords(chart, p):
    e1, e2, _, o = chart
    d = sub3(tuple(Fraction(c) for c in p), o)
    return (dot3(d, e1), dot3(d, e2))


def chart_inverse(chart, uv):
    e1, e2, _, o = chart
    return tuple(o[i] + uv[0] * e1[i] + uv[1] * e2[i] for i in range(3))


def chart_is_isometric(chart2d, face3d, outward):
    """CH: equal pairwise squared distances, and the chart's signed area has the sign of the 3D Newell
    normal (in the same vertex order) against the outward normal."""
    k = len(chart2d)
    for i in range(k):
        for j in range(i + 1, k):
            d2 = (chart2d[i][0] - chart2d[j][0]) ** 2 + (chart2d[i][1] - chart2d[j][1]) ** 2
            d3 = sum((Fraction(face3d[i][c]) - Fraction(face3d[j][c])) ** 2 for c in range(3))
            if d2 != d3:
                return False
    nw = [0, 0, 0]
    for i in range(k):
        a, b = face3d[i], face3d[(i + 1) % k]
        nw[0] += (a[1] - b[1]) * (a[2] + b[2])
        nw[1] += (a[2] - b[2]) * (a[0] + b[0])
        nw[2] += (a[0] - b[0]) * (a[1] + b[1])
    sign3 = dot3(tuple(nw), outward)
    sign2 = area2(chart2d)
    return sign3 != 0 and (sign3 > 0) == (sign2 > 0)


def _section_ring(st):
    return canonical_ring(hull([(Fraction(x), Fraction(y)) for x, y in st["vertices"]])) if len(st["vertices"]) >= 3 \
        else [(Fraction(x), Fraction(y)) for x, y in st["vertices"]]


def on_path(lo, z_lo, k, z_k, hi, z_hi):
    s = Fraction(z_k - z_lo, z_hi - z_lo)
    return set(hull_oracle.minkowski_hull(lo, hi, s)) == set(k)


def _ring_edges(ring):
    """(a, b, outward primitive normal) of a counter-clockwise ring."""
    out = []
    for a, b in edges_of(ring):
        d = (b[0] - a[0], b[1] - a[1])
        out.append((a, b, prim((int(d[1]), int(-d[0])))))
    return out


def compose_oracle(stations, plan):
    """The assemble input that compose_o1 must generate (contract 7.2), rebuilt from oracle H, or
    {"error": code[, "operator", "cause"]} for the composition-level rejections this oracle re-derives."""
    for st in stations:
        if "normal" in st and st["normal"] != [0, 0, 1]:
            return {"error": "operator-rejected", "operator": "o1", "cause": "unsupported-plane"}
    ordered = sorted(stations, key=lambda s: s["z"])
    rings = [_section_ring(s) for s in ordered]
    zs = [s["z"] for s in ordered]
    for i in range(1, len(rings) - 1):
        if len(rings[i]) < 3:
            return {"error": "operator-rejected", "operator": "o1", "cause": "degenerate-interior-station"}
    if len(rings[0]) < 3 or len(rings[-1]) < 3:
        return {"error": "unsupported-topology"}
    keep = [0] + [i for i in range(1, len(rings) - 1)
                  if not on_path(rings[i - 1], zs[i - 1], rings[i], zs[i], rings[i + 1], zs[i + 1])] + [len(rings) - 1]
    dissolved = [zs[i] for i in range(len(rings)) if i not in keep]
    sheets = {}
    for a, b in zip(keep, keep[1:]):
        for face in band_faces(rings[a], zs[a], rings[b], zs[b]):
            uid = "band:%d:%d:%d:%d" % (zs[a], zs[b], face["n"][0], face["n"][1])
            sheets[uid] = {"face": face, "chart": lateral_chart(face), "kind": "band", "lo": zs[a], "hi": zs[b]}
    if plan.get("caps") == "both":
        for idx, top in ((0, False), (len(rings) - 1, True)):
            verts = {(x, y, zs[idx]) for x, y in rings[idx]}
            sheets["cap:%d" % zs[idx]] = {"face": {"vertices": verts, "N": (0, 0, 1 if top else -1)},
                                         "chart": cap_chart(zs[idx], top), "kind": "cap", "z": zs[idx], "top": top}
    for uid in sorted(sheets):
        rec = sheets[uid]
        if rec["chart"] is None:
            return {"error": "chart-not-admissible", "sheet": uid}
        uv = [chart_coords(rec["chart"], p) for p in rec["face"]["vertices"]]
        if any(c.denominator != 1 for p in uv for c in p):
            return {"error": "chart-not-admissible", "sheet": uid}
        rec["outline"] = canonical_ring(hull(uv))
    for uid in sorted(sheets):
        if any(abs(c) > 10 ** 9 for p in sheets[uid]["outline"] for c in p):
            return {"error": "operator-rejected", "operator": "o2", "cause": "out-of-bounds"}
    recipes = {uid: [] for uid in sheets}
    for c in plan.get("creases", []):
        if c["sheet"] not in sheets:
            return {"error": "unknown-sheet"}
        recipes[c["sheet"]].append({"face": c["face"], "p": c["p"], "q": c["q"], "assignment": c["assignment"]})
    for a in plan.get("angles", []):
        if a["sheet"] not in sheets:
            return {"error": "unknown-sheet"}

    def chain_on(uid, x3, y3):
        rec = sheets[uid]
        a, b = chart_coords(rec["chart"], x3), chart_coords(rec["chart"], y3)
        ring = rec["outline"]
        edge = (a, b) if (a, b) in edges_of(ring) else (b, a)
        return [iid for iid in interval_ids(uid, ring, rec["extra"])
                if (id_parts(iid)[1], id_parts(iid)[2]) == edge]

    pairs = []
    bands = sorted({(r["lo"], r["hi"]) for r in sheets.values() if r["kind"] == "band"})
    for lo, hi in bands:
        uids = sorted(u for u, r in sheets.items() if r["kind"] == "band" and r["lo"] == lo)
        for i, u in enumerate(uids):
            for v in uids[i + 1:]:
                common = sheets[u]["face"]["vertices"] & sheets[v]["face"]["vertices"]
                if len(common) == 2:
                    x3, y3 = sorted(common)
                    pairs.append(("lateral", u, v, x3, y3))
    for k in keep[1:-1]:
        z = zs[k]
        for a, b, n in _ring_edges(rings[k]):
            below = "band:%d:%d:%d:%d" % (zs[keep[keep.index(k) - 1]], z, n[0], n[1])
            above = "band:%d:%d:%d:%d" % (z, zs[keep[keep.index(k) + 1]], n[0], n[1])
            pairs.append(("ring", below, above, (a[0], a[1], z), (b[0], b[1], z)))
    if plan.get("caps") == "both":
        for idx in (0, len(rings) - 1):
            z = zs[idx]
            for a, b, n in _ring_edges(rings[idx]):
                x3, y3 = (int(a[0]), int(a[1]), z), (int(b[0]), int(b[1]), z)
                band = [u for u, r in sheets.items() if r["kind"] == "band" and x3 in r["face"]["vertices"]
                        and y3 in r["face"]["vertices"]][0]
                pairs.append(("cap", band, "cap:%d" % z, x3, y3))
    generated = {"%s:%s|%s" % ((kind,) + tuple(sorted((u, v)))) for kind, u, v, _, _ in pairs}
    if any(key not in generated for key in plan.get("dihedral_override", {})):
        return {"error": "unknown-seam"}
    for uid in sorted(sheets):
        rep = replay([[int(x), int(y)] for x, y in sheets[uid]["outline"]], recipes[uid])
        if "error" in rep:
            return {"error": "operator-rejected", "operator": "o2", "cause": rep["error"]}
        sheets[uid]["rep"] = rep
        sheets[uid]["extra"] = [e for ends, _ in rep["creases"] for e in ends]
    seams = []
    for kind, u, v, x3, y3 in pairs:
        p_uid, q_uid = sorted((u, v))
        x3 = tuple(int(c) for c in x3)
        y3 = tuple(int(c) for c in y3)
        ca, cb = chain_on(p_uid, x3, y3), chain_on(q_uid, x3, y3)
        first = ca[0]
        s3 = chart_inverse(sheets[p_uid]["chart"], id_point(first, 0))
        e3 = chart_inverse(sheets[p_uid]["chart"], id_point(first, 1))
        t = unit3(tuple(float(c) for c in sub3(e3, s3)))
        n_p = tuple(float(c) for c in sheets[p_uid]["chart"][2])
        n_q = tuple(float(c) for c in sheets[q_uid]["chart"][2])
        sid = "%s:%s|%s" % (kind, p_uid, q_uid)
        theta = plan.get("dihedral_override", {}).get(sid, convention_angle(n_p, n_q, t))
        seam = {"id": sid, "a": {"sheet": p_uid, "chain": ca}, "b": {"sheet": q_uid, "chain": cb}, "dihedral": theta}
        if plan.get("gap_tolerance_q", 0) > 0:
            seam["gap_tolerance_q"] = plan["gap_tolerance_q"]
            seam["tolerance_source"] = plan["tolerance_source"]
        seams.append(seam)
    root_uid = min(sheets)
    e1, e2, e3, o = sheets[root_uid]["chart"]
    rotation = [[rat_out(col[i]) for col in (e1, e2, e3)] for i in range(3)]
    out_sheets = []
    for uid in sorted(sheets):
        angles = [{"endpoints": a["endpoints"], "angle": a["angle"]} for a in plan.get("angles", []) if a["sheet"] == uid]
        out_sheets.append({"uid": uid, "outline": [int_point_out(p) for p in sheets[uid]["outline"]],
                           "creases": recipes[uid], "angles": angles})
    inp = {"version": "m3-assembly-v1", "sheets": out_sheets,
           "root": {"sheet": root_uid, "rotation": rotation, "translation": [int(c) for c in o]},
           "seams": sorted(seams, key=lambda s: s["id"])}
    return {"input": inp, "dissolved": dissolved, "charts": {u: r["chart"] for u, r in sheets.items()},
            "faces3d": {u: r["face"]["vertices"] for u, r in sheets.items()}}
