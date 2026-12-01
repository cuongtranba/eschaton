# M3: seam and composition contract (contract v1.3)

- Status: **M3 contract v1.3 (FROZEN): errata E1–E6 of §17, after the independent final review of the v1.2 implementation, re-reviewed before any test or code change.** Before it: **v1.2 (FROZEN at `9e34106`).** v1.1 was frozen at `ce3330b` after the independent review (§16, §16.1). v1.2 is an **interface amendment found while the separate test author wrote the red tests, before any implementation** (§15, §16.2). It fixes output keys, error fields and input completions that v1.1 left open, and adds the empty chain to §8 step 1; it changes no mathematics, fixture value or tolerance. Its clauses were re-reviewed and the freeze confirmed by the same reviewer (§16.2). Authorized by owner decisions D-11 (the D-8 seams as laboratory research), D-12 (parallel sections only; no tilted chains) and D-13 (M3 in the isolated laboratory, freeze-first TDD, independent oracles), recorded in [decision packet](../../review/art-1-raven-decision-packet.md) §0.5. It is research, not a production API, and it resolves none of Q1, Q2 or Q4 (D-11). It changes no package, app, experiment, Foldon contract, gate or open question.
- Sources it narrows and supersedes for M3: [`d8-modular-seams.md`](d8-modular-seams.md) (design note, not edited; its deficiencies are resolved in §3 to §6 below and listed in §13), O1 v1.1 ([`m0-o1-contract.md`](m0-o1-contract.md), frozen), O2 v1.1 ([`m2-o2-contract.md`](m2-o2-contract.md), frozen). Those contracts and their modules `o1.py` and `o2.py` are **used unchanged**; nothing here widens their domains. O1 v2.2 (tilted planes) is **not** used (D-12).
- Rule of this file: nothing below may change after the freeze commit except by a new version appended in §15, which says what changed and which evidence it invalidates. Expected values in §11 are closed forms derived by hand; they are never tuned to an implementation result.

## 1. Scope

**In scope (M3):**
1. **Stable boundary identity** of O2 sheets (§3): sheet ids, parent edge ids, exact boundary interval ids, lineage under crease insertion, stale references.
2. **Seams** between O2 sheets (§4): ordered multi-segment boundary chains, exact validation, orientation and the signed seam dihedral.
3. **Static assembly and closure** (§5): placements derived along a canonical spanning tree from a declared root placement and declared seam dihedrals; positional and rotational residuals for every seam; cycle products; tolerances.
4. **Edge semantics** (§6): crease, seam, free boundary and dissolved tessellation edge; local and global dissolvability; vertex totals; Euler characteristic.
5. **Composition of O1 v1.1 and O2 v1.1** (§7): the restricted exact adapter that turns admissible faces and end caps of a parallel O1 chain into O2 sheets, dissolves on-path rings exactly, inserts O2 creases into those sheets, and checks the resulting assembly.

**Out of scope (rejected, deferred or not claimed):**

| Case | M3 behaviour | Reason |
|---|---|---|
| Tilted section planes, chains of tilted bands (O1 v2.2) | rejected by O1 v1.1 as `unsupported-plane` (reported as `operator-rejected`, §8) | D-12; CE1 and CE2 of O1 v2.2 |
| A face with no exact integer chart (§2.3), for example the equilateral faces of v1.1 F1 | rejected `chart-not-admissible`; never rounded or triangulated | §2.1–§2.3 |
| O1 cut-open nets used as sheets | never used | float, generally non-convex (§2.2) |
| Caps and wedges of O1 (a point or segment station) | rejected `unsupported-topology` | interior vertices with defect (O1 v1.1 §3.3 item 6); not a set of face sheets of this kind |
| Seams whose two sides are subdivided differently | rejected `count-mismatch` or `length-mismatch` | reconciliation of subdivisions is advanced seam topology (D-9, M4) |
| An interval in two seams, or a T-junction of three sheets along one interval | rejected `boundary-reused` | non-manifold edge; advanced seam topology (D-9) |
| Multi-host attachments, holes, O3 attach/detach identity | not represented | D-9, M4 |
| A closure solver (finding placements or angles that close a cycle) | not provided | placements are derived, never fitted (§5.6) |
| Closed crease networks | not representable: creases stay O2 trees inside one sheet | D-8; Q4 |
| Collision-free folding, a folding path, physical closure of a seam, thickness, contact, structural support or bond behaviour | **NOT VERIFIED; not claimed** | §5.7 |
| Welding (merging two sheets into one) | never done, except the exact O1 on-path dissolution of §7.3 | §6.3 |

## 2. The O1 → O2 compatibility gap (why M3 is restricted)

O2 v1.1 accepts one strictly convex outline of **integer** points in its rest plane, and exact rational lines. O1 v1.1 produces lateral faces with integer **3D** vertices on tilted planes, and cut-open nets in **float** coordinates. The following results decide what can be composed exactly.

### 2.1 Result G1: an O1 face need not have any rational isometric chart

Let φ be an isometry from the plane of a face onto the plane R² with φ(face vertices) ⊂ Q². Then the face's area is rational (shoelace on rational points). The B-owned faces of v1.1 F1 are equilateral triangles with side √2 L (O1 v1.1 §7), whose area is (√3/2) L², irrational. **So no such φ exists, and F1 cannot be represented as O2 sheets without changing its geometry.** ∎

Consequences: no rounding of a chart is allowed (it would change lengths and angles, and seams compare exact lengths, §4.3); no silent triangulation (it would add tessellation edges that O1 does not have); and the domain of O2 is not widened.

### 2.2 Result G2: O1 nets are not O2 outlines in general

- An O1 v1.1 net is float (O1 v1.1 §6.1), so it is not an O2 input.
- The net of F1 has ring-vertex angle totals 150° and 210° (O1 v1.1 §7); at a non-cut ring vertex the net's interior angle is that total, so a 210° vertex makes the net non-convex.
- A right prism whose section has integer edge lengths (for example v1.1 F2, scaled) has a rectangular net with integer crease positions. M3 uses such a net only as a synthetic O2 sheet (fixture Y3), not as an O1 adapter output.

### 2.3 Result G3: the exact chart criterion, and the M3 chart

Let a face lie in a plane with primitive integer normal N.

**(a) Existence.** An orientation-preserving isometry from the plane onto R² that maps the face's integer vertices to rational points exists **if and only if |N|² is a perfect square.**
*Proof.* (⇐) If |N| = k ∈ Z, then u = N/k is a rational unit vector. The Householder reflection H = I − 2 w wᵀ/(wᵀw) with w = u − ẑ (or H = I when u = ẑ) is rational and maps ẑ to u; composed with the reflection (x, y, z) ↦ (x, −y, z), which fixes ẑ, it gives a rational rotation Q with Q ẑ = u. Then p ↦ first two coordinates of Qᵀ(p − o), for an integer point o of the face, is a rational orientation-preserving isometric chart. (⇒) If the chart maps three affinely independent integer vertices to rational points, its linear part maps the integer difference vectors, which span the plane, to rational vectors, so the pre-images e₁, e₂ of the chart axes are rational orthonormal vectors, and e₃ = e₁ × e₂ is a rational unit vector parallel to N. Then |N| = |N · e₃| is rational, and since |N|² is an integer, |N| is an integer. ∎

**(b) The M3 chart (canonical, exact).** M3 uses one fixed chart per face, not every chart that (a) allows. For a lateral face with primitive outward 2D direction n = (n_x, n_y) and primitive outward 3D normal N (both from O1 v1.1 §4.1), and the first vertex o of the face in O1's canonical order:
- e₃ = N/|N| (front = outward);
- e₁ = (−n_y, n_x, 0)/|n| (horizontal, in the face plane, since N = λ(h·n, c));
- e₂ = e₃ × e₁ (so e₁ × e₂ = e₃, and e₂ has a positive z component, because h > 0);
- chart coordinates of a vertex p: (u, v) = ((p − o)·e₁, (p − o)·e₂).

The face is **admissible** if |N|² and |n|² are both perfect squares **and** every chart coordinate of every vertex of the face is an integer (in quanta). Otherwise the composition is rejected with `chart-not-admissible`. Admissibility is a sufficient condition for exact representation, **not a necessary one** (v1.1): an integer chart other than the M3 chart can exist, both when |n| is irrational and when |N| and |n| are integers but the M3 chart is non-integral. The face with n = (3, 4), N = (3, 4, 12) of fixture H8(g) has the non-integral M3 chart (0, 0), (5, 0), (41/5, 13/5), (16/5, 13/5), while the Householder chart of (a) maps it to the integer ring (0, 0), (−4, −3), (−5, −7), (−1, −4). Such faces are rejected, not re-charted (deferred, §14). An admissible chart whose coordinates exceed O2's bound of 10⁹ q is rejected by O2 `make_sheet` (`operator-rejected`, o2, `out-of-bounds`; §8).

For an **end cap** (an O1 section polygon at station z): the top cap uses e₁ = x̂, e₂ = ŷ, e₃ = ẑ, o = (0, 0, z); the bottom cap uses e₁ = x̂, e₂ = −ŷ, e₃ = −ẑ, o = (0, 0, z). Both are always admissible (integer coordinates (x, y) and (x, −y)), and both fronts face outward.

**(c) Chart placement.** The rest plane of an O2 sheet is z = 0 with front +z. The chart's inverse, p = o + u e₁ + v e₂ + w e₃, is the rigid motion G = (R, o) with R = [e₁ e₂ e₃]: rational, RᵀR = I and det R = +1 exactly. It maps the sheet's rest outline onto the face, front onto outward.

**(d) Which faces are admissible in practice.** A vertical face whose direction is an axis direction has N = n, |N| = 1. A non-vertical face with axis direction n has N ∝ (h·n, c) with c = h_A(n) − h_B(n), so |N| is an integer exactly when (h, c), divided by their gcd, is a Pythagorean pair, for example h = 4, c = 3 (slant 5). Fixtures H1–H7 use only such faces.

## 3. Stable boundary identity (D-11 (a))

### 3.1 The ordinal id of D-8 is not stable (counterexample)

D-8 §2 names a boundary segment `(sheet id, k, j)`: outline edge k and the j-th sub-segment along it. Take the square sheet (0,0), (6,0), (6,6), (0,6) L and its bottom edge k = 0 from (0, 0) to (6, 0).
- Insert the crease x = 4 (from (4, 0) to (4, 6)). The bottom edge has sub-segments j = 0: [(0,0), (4,0)] and j = 1: [(4,0), (6,0)].
- Then insert the crease x = 2 into the face that contains it. Now j = 0: [(0,0), (2,0)], j = 1: [(2,0), (4,0)], j = 2: [(4,0), (6,0)].
- A seam that referred to `(S, 0, 1)` = [(4,0), (6,0)] now silently refers to [(2,0), (4,0)], a different segment, and the unchanged segment [(4,0), (6,0)] has a new id `(S, 0, 2)`. D-8's claim "stable under later insertions, apart from appending sub-segments" is false whenever a new endpoint falls before an existing one on the same edge. ∎

### 3.2 Identity of sheets, edges, intervals, creases and faces

| Object | Identity (stable) | Derived, not identity |
|---|---|---|
| **Sheet** | `uid`: a declared string, unique in the assembly, immutable for the sheet's whole life | its content digest (`o2.digest`), which changes at every insertion; the sheet value itself |
| **Parent edge** | `(uid, start, end)`: the two **integer** outline vertices of the edge, in the sheet's counter-clockwise order seen from the front | its ordinal position in the outline ring |
| **Boundary interval** | `(uid, start, end, t₀, t₁)`: the parent edge and the exact rational parameters 0 ≤ t₀ < t₁ ≤ 1 of its endpoints, `point(t) = start + t·(end − start)`, in lowest terms | its ordinal j along the edge, its position in a list |
| **Crease** | `(uid, P₀, P₁)`: the exact rational endpoints in the sheet's rest coordinates, sorted as O2 sorts points | the O2 crease id (the id of the face it split), which depends on insertion order (O2 E5) |
| **Face** | none: a face is identified by its canonical ring in rest coordinates | the O2 face id and lineage, which are provenance |
| **Seam** | its declared `id` string, unique in the assembly | its canonical side order (§4.2) |

The JSON form of a boundary interval id is `{"sheet": uid, "edge": [[x₀, y₀], [x₁, y₁]], "t": [[n₀, d₀], [n₁, d₁]]}`, with integer coordinates in quanta and rationals `[num, den]` in lowest terms, den > 0. Interval ids sort by sheet (code point), then edge start (x, then y), then edge end, then t₀.

### 3.3 Results on boundary intervals

**I1 (breakpoints).** The current breakpoints of a sheet's boundary are exactly the outline vertices and the crease endpoints. Every boundary interval is the segment between two consecutive breakpoints along one outline edge.
*Proof.* By O2 E3, every face vertex lies on ∂S and is an outline vertex or a chord endpoint. Conversely every crease endpoint is a vertex of the faces it separates. A face edge along ∂S has no breakpoint in its relative interior, since a crease endpoint there would be a vertex of that face. ∎

**I2 (persistence and no reuse).** O2 never removes a crease (insertions only), so the breakpoint set only grows. An interval id that has been split (some breakpoint now lies strictly inside it) can never be current again. **An id is therefore never reused for different geometry.** ∎

**I3 (order and reindexing).** The current intervals, and hence their ids, depend only on the outline (as a point set) and the set of crease endpoints. They do not depend on insertion order (O2 E5 gives the same creases in any order of commuting chords), on the cyclic rotation or orientation of the outline input (O2 canonicalises the ring), on O2 face or crease ids, or on the pose. ∎

**I4 (lineage is derived).** If a sheet S' is obtained from S by O2 insertions, every interval of S is the exact union of the intervals of S' between its two endpoints, in order. So the lineage of an interval is computable from S' alone. An id is **stale** in S' if both its endpoints are breakpoints of S' but at least one breakpoint of S' lies strictly between them; it is **invalid** if an endpoint is not a breakpoint of S' or if t₀ ≥ t₁. Staleness is defined from geometry alone (that is what makes it order-independent, I3), so it also covers unions of current intervals that were **never** current in any insertion order: in Y1, t = [1/3, 1] after both creases (v1.1). **M3 never promises that the id of a split interval survives the split**: it reports the children instead.

### 3.4 Functions

- `sheet_boundary(uid, sheet)` returns the current intervals of one O2 sheet in boundary order: counter-clockwise from the front, starting at the lexicographically smallest outline vertex (O2's canonical ring), edge by edge, by increasing t.
- `remap_boundary(uid, old_sheet, new_sheet)` returns `{"kept": [ids], "split": [{"id": old id, "children": [new ids in order]}]}`, or `not-a-refinement` if the two sheets have different outlines, or if a breakpoint of the old sheet is not a breakpoint of the new one.
- An assembly that references a stale id fails with `stale-boundary-id` and the id's children in `detail`; an invalid id fails with `invalid-boundary-id`.

## 4. Seams (D-11 (b))

### 4.1 Declaration

A seam is `{"id", "a": {"sheet", "chain": [interval ids]}, "b": {"sheet", "chain": [interval ids]}, "dihedral": θ, "gap_tolerance_q": g, "tolerance_source": s}`.
- Each chain lists current intervals of its sheet, **in that sheet's boundary order** (counter-clockwise seen from the sheet's front), consecutive along the boundary: the end point of each interval is the start point of the next. A chain may turn at outline corners and may wrap past the ring start. A chain may be the whole boundary loop.
- `a.sheet = b.sheet` is a **self-seam**; its two chains must be disjoint.
- θ: the declared seam dihedral in degrees, int or finite float, |θ| < 180 (§4.4).
- g: an integer ≥ 0 in quanta, default 0. When g > 0, `tolerance_source` must be a non-empty string naming its source (GEO §1.9); M3 chooses no tolerance value.

### 4.2 Pairing and canonical sides

- With chains a = (α₀, …, α_{n−1}) and b = (β₀, …, β_{n−1}), interval α_i is paired with β_{n−1−i} **traversed in reverse** (S-3, opposite traversal). Writing a's vertices as p₀, …, p_n and b's as q₀, …, q_n, vertex p_j is paired with q_{n−j}.
- Swapping a and b gives the same pairing. The **canonical** side P is the side whose first interval id is smaller (§3.2 sort); the other is Q. Every result below is stated for canonical sides and is independent of which side the input called a.
- The **anchor** of the seam is P's first interval α₀ with its partner β_{n−1}.

### 4.3 Exact conditions, in this order (§8 gives the codes)

1. Every id is a current interval of its sheet (`invalid-boundary-id`, `stale-boundary-id`).
2. Each chain is non-empty (an empty chain is `malformed-input`, v1.2). Read it pair by pair: if every interval's end point is the next interval's start point (forward in the sheet's boundary order), it is consecutive; otherwise, if every interval's **start** point is the next interval's **end** point (the chain is consecutive in reverse boundary order), it is `chain-order` (the mirrored-winding case: S-3 violated); otherwise `chain-discontinuous` (v1.1). A one-interval chain is consecutive. An interval id has no direction (its parent edge is counter-clockwise and t₀ < t₁), so a **single-segment** chain cannot be written against boundary order: single-segment mirroring is not expressible, and Y7(b) uses a two-interval chain.
3. No interval appears twice in one chain (for example a chain that runs past a whole loop), in both chains of a self-seam, or in two seams (`boundary-reused`). This makes every assembled edge border at most two faces (no non-manifold edge, no three-sheet T-junction).
4. S-1: equal counts (`count-mismatch`). **Differing subdivisions are rejected**, never reconciled.
5. S-2: for every pair, equal squared rest lengths, compared exactly as rationals (`length-mismatch`). No length tolerance exists: posing cannot change a length.
6. |θ| < 180 (`angle-out-of-range`).

Equal lengths are **necessary, not sufficient**: two chains with the same segment lengths can be bent differently (fixture Y4). Shape is judged in the posed assembly (§5).

### 4.4 Orientation and the signed seam dihedral

All vectors below are in one frame (a sheet's rest frame after its O2 pose, or the assembled frame).
- For a P interval traversed p → p′, let t = (p′ − p)/|p′ − p| and n_P the unit front normal (Newell) of the P face that has this interval as an edge. P's face lies on the side **w_P = n_P × t** (to the left of t seen from the front), because the boundary is counter-clockwise from the front.
- Q's paired interval is traversed q → q′ in Q's own order, with q′ paired with p and q paired with p′. Q's face lies on n_Q × (q′ − q)/|q′ − q|.
- **Seam dihedral**, by the repository fold-angle convention with P as the parent: `θ = atan2(dot(n_P × n_Q, a), dot(n_P, n_Q))`, where a = normalize(n_P × u_P) and u_P = w_P is the in-plane unit vector perpendicular to the hinge pointing into P. Since a = n_P × w_P = −t, **θ = atan2(−dot(n_P × n_Q, t), dot(n_P, n_Q))**.
- θ = 0 is a flat continuation (Q's face on the far side of the hinge, same front). θ > 0 is **valley** (fronts turn toward each other), θ < 0 **mountain**.
- **Independence of the side (as O2 P3).** Calling Q the parent reverses t and swaps n_P and n_Q, which leaves θ unchanged. So θ is a property of the seam, not of the side order.
- **No "same side" rule.** Two faces at a seam are not required to have aligned normals; their relation is exactly θ. A fold of θ about the hinge with consistent traversal is always orientable. A chain listed against its sheet's order (`chain-order`) and an improper root placement (`improper-rotation`) are rejected exactly. Mirror-image chain **geometry** (two convex corners, Y4 (c)) passes §4.3 and shows only as an `open` closure, and so does a sign-flipped θ (Y7 (c)) (v1.1).

Worked signs (fixtures H1–H5): a convex box edge with outward fronts, θ = −90° (mountain); a frustum lateral edge, θ = −acos(9/25) = −68.8998°; a waist ring (concave), θ = +acos(7/25) = +73.7398° (valley); the coplanar ±y edges of a mixed ring, θ = 0 (flat); the same seam with sides swapped, the same θ.

## 5. Placement and closure (D-11 (c))

### 5.0 Input of `assemble` (v1.1)

```
{"version": "m3-assembly-v1",
 "sheets": [{"uid": str,
             "outline": [[x, y], ...],                                 integers, q
             "creases": [{"face": str, "p": [x, y], "q": [x, y],       O2 insert_crease arguments,
                          "assignment": "valley" | "mountain"}, ...],  applied in list order
             "angles": [{"endpoints": [P0, P1], "angle": number}, ...]},  stable crease ids (§3.2), default 0
            ...],
 "root": {"sheet": uid, "rotation": [[r, r, r], [r, r, r], [r, r, r]], "translation": [x, y, z]},
 "seams": [{"id": str, "a": {"sheet": uid, "chain": [interval id, ...]}, "b": {...},
            "dihedral": number, "gap_tolerance_q": int (optional, default 0),
            "tolerance_source": str (required when gap_tolerance_q > 0)}, ...]}
```

- A point P is `[[xn, xd], [yn, yd]]` (rationals in lowest terms, den > 0), as in O2; r is a rational `[num, den]` in lowest terms, den > 0; translation integers are in q.
- Crease angles are keyed by the stable crease id (its sorted endpoints), never by the O2 crease id, so a recipe in another commuting order keeps its angles. An angle whose endpoints are not a crease of the final sheet is `unknown-crease`.
- The root face of every sheet's O2 pose is the default of §5.1; there is no override.

### 5.1 Inputs

- Each sheet has an O2 pose: crease angles (default 0) and a root face (default: the current face with the lexicographically smallest canonical ring, O2 §5 sort keys). Its posed rest-frame coordinates P_S(x) are O2's pose output (float, L).
- The **root placement**: one sheet `root`, an exact rational rotation R₀ (3 × 3 entries `[num, den]`) and an integer translation t₀ in quanta. R₀ᵀR₀ = I and det R₀ = +1 are checked **exactly**; a determinant of −1 (a reflection) is `improper-rotation`, as is a non-orthogonal matrix.
- Every seam's declared θ.

### 5.2 The relative transform of a seam

For seam e with canonical sides P, Q and anchor α₀ = (p₀ → p₁) with partner β_{n−1} = (q_{n−1} → q_n) (so q_n ↔ p₀ and q_{n−1} ↔ p₁), in each sheet's posed frame:
- P frame: origin p₀; x̂_P = unit(p₁ − p₀); ẑ_P = n_P (the posed front normal of the P face at α₀); ŷ_P = ẑ_P × x̂_P.
- Q frame: origin q_n; x̂_Q = unit(q_{n−1} − q_n); ẑ_Q = n_Q; ŷ_Q = ẑ_Q × x̂_Q. Q's face lies on the −ŷ_Q side.
- F_P and F_Q are the rigid motions from frame coordinates to sheet coordinates. Mapping Q's frame onto P's frame, F_P ∘ F_Q⁻¹, is the flat, consistently oriented join (θ = 0): P's face on +ŷ_P, Q's on −ŷ_P, the same front.
- **X_e = Rot(p₀, −x̂_P, θ) ∘ F_P ∘ F_Q⁻¹**, mapping Q's sheet frame into P's. Rot(c, u, θ) is the right-handed rotation by θ about the line through c with direction u. The axis is −x̂_P because P lies to the **right** of −x̂_P seen from n_P, which is the O2 §4.2 rule, so θ here is exactly the convention's θ (O2 §4.2 derivation).
- **A single segment does not determine X_e without θ**: (p₀, p₁) and (q_n, q_{n−1}) fix X_e up to a rotation about the hinge. That is why θ is mandatory for every seam.

### 5.3 The canonical spanning tree and placements

- Breadth-first search from the root sheet: a queue holds sheets in placement order; for the sheet S at the head, its seams are visited in seam-id order; a seam whose other sheet is not yet placed is a **tree seam** and places it: G_Q = G_P ∘ X_e if S = P, and G_P = G_Q ∘ X_e⁻¹ if S = Q. Every other seam, including every self-seam, is a **closing seam**.
- G_root = (R₀, t₀) converted to float L. The depth d(S) is the BFS depth.
- A sheet that is not reached is `disconnected-assembly`.

### 5.4 Residuals

For every seam e, with G_P, G_Q the placements (G_P = G_Q for a self-seam):
- **Positional residual** r_pos(e) = max over all paired vertices of |G_P(P_P(p_j)) − G_Q(P_Q(q_{n−j}))|, over **all** n + 1 vertex pairs of the chain, not only the anchor.
- **Closure transform** of a closing seam: C_e = G_P ∘ X_e ∘ G_Q⁻¹ (for a tree seam, r_rot, tol_rot and the rotation verdict are not defined and are reported as `null`, v1.2); it is the identity exactly when the seam's declared relation holds. **Rotation residual** r_rot(e) = the rotation angle of C_e's linear part, computed as atan2(|vee(R − Rᵀ)|/2, (tr R − 1)/2) in degrees.
- **Measured dihedral** at each segment of every seam, by §4.4 in the assembled frame (reported).

**Result T1 (what a tree determines).** A tree seam satisfies its anchor exactly (up to round-off) by construction. Its other paired vertices are **not** determined by the tree and are checked (fixture Y4: r_pos = 2√2 L on a tree seam with equal lengths).

**Result T2 (cycle product).** For a closing seam e between P and Q, let the tree paths from the root be root → P through tree seams with relative transforms Y₁ … Y_a (each X or X⁻¹ by direction), and root → Q through Z₁ … Z_b. Then G_P = G_root Y₁ ⋯ Y_a and G_Q = G_root Z₁ ⋯ Z_b, so

  C_e = G_root · (Y₁ ⋯ Y_a · X_e · Z_b⁻¹ ⋯ Z₁⁻¹) · G_root⁻¹,

a conjugate of the product of the relative transforms around the fundamental cycle, traversed root → P → Q → root (with inverses on edges traversed from child to parent). Its rotation angle does not depend on G_root. For a self-seam (P = Q, a = b), C_e = G_P X_e G_P⁻¹. ∎

**Result T3 (tree independence, in exact arithmetic).** If every seam closes **exactly** for one spanning tree, every X_e equals G_P⁻¹G_Q, so any other spanning tree derives the same placements and every seam closes again. With the float bands of §5.5 this holds only away from the thresholds: the reviewer built Y2 (a) with one θ off by 3.98e-7°, which is `closed` from root T1 and `open` from roots T2 and T3 (v1.1). **The verdict is therefore defined by the canonical tree of §5.3.** Which seam shows a residual depends on the tree; the fixtures fix the tree by their ids. ∎

**Result T4 (positional residual alone is not enough).** If a closing seam's chain is collinear (for example a single segment), C_e can be a rotation about that line with r_pos = 0. Fixture Y5 has r_pos = 0 and r_rot = 30°. Hence the rotation residual.

### 5.5 Tolerances and error budget

These are round-off bands, not physical tolerances; a physical gap is only the declared g.
- S = max(1, the diagonal of the axis-aligned bounding box of all assembled vertices, in L); τ = 1e-9 · S, the same scale as O1's net band and O2's pose band.
- M_e = max(1, the largest |coordinate| of the posed **sheet-local** vertices of the sheets P and Q of seam e, in L) (v1.1: the anchor frames are built in sheet coordinates, so a root translation must not change the conditioning; with world coordinates, Y2 (a) translated by 1000 L became `not-verified`).
- **Positional tolerance** of seam e: tol_pos(e) = g·1e-6 + (d(P) + d(Q) + 2)·τ. The depth factor bounds the growth of round-off along the tree path (accumulated propagation); it is far above the measured float error and is stated, not tuned.
- **Rotation tolerance** of a closing seam: tol_rot(e) = (d(P) + d(Q) + 2)·1e-7°, plus, when g > 0, 2·asin(min(1, g·1e-6/(2ℓ))) in degrees, where ℓ is the anchor length in L (the rotation a gap g allows at the anchor's far end).
- The rotation residual is **judged** only when ℓ ≥ 1e-3·M_e (as O2 §4.4 judges angles only on well-conditioned faces); otherwise it is reported and the seam's rotation is `not-verified`.
- S is invariant under translation and under the signed-permutation rotations used by P4; another proper root rotation changes S by at most a factor √3.
- **Seam verdict:** `closed` if r_pos ≤ tol_pos and (the seam is a tree seam, or r_rot ≤ tol_rot); `open` if r_pos > tol_pos or (judged and r_rot > tol_rot); otherwise `not-verified`. **Assembly verdict** `closure`: `closed` if every seam is closed, `open` if any is open, else `not-verified`.
- Exact quantities (identities, lengths, counts, orientation, the tree, vertex classes, χ, digests) have no tolerance.

### 5.6 No solver

M3 derives placements from declared data and measures residuals. It never searches for angles, placements or dihedrals that would close a cycle, and it never adjusts an input to reduce a residual.

### 5.7 What a closed assembly does not show

A `closed` verdict is a **static** check of one declared target pose. It does not show that a collision-free folding path reaches that pose, that the sheets do not intersect away from their seams, that a physical seam can be closed, or anything about material thickness, contact, rigidity of the assembly, structural support or bond behaviour (ADR 0019 stays Proposed). **NOT VERIFIED.**

### 5.8 The tetrahedral corner

D-8's CX4 (three equilateral triangles closing into a regular tetrahedron's corner) is **not representable** in M3: an equilateral triangle has no integer vertices in R² (G1's area argument). Its exact analogue is the cube corner (fixture Y2): three right isosceles triangles, 270° around the apex, closing at dihedral −90°.

## 6. Edge semantics and dissolvability (D-11 (d))

### 6.1 Kinds of edges in an assembly

| Kind | Definition | Can it carry defect? |
|---|---|---|
| **Crease** | an O2 crease: an edge between two faces of **one** sheet, with an assignment and a fold angle | no: folding never changes a vertex's angle total |
| **Seam** | a pair of boundary intervals of two sheets, or of one sheet (self-seam), declared in a seam | yes: its vertices may total anything; its dihedral may be anything, including 0 |
| **Free boundary** | a boundary interval in no seam | — |
| **Dissolved tessellation edge** | an O1 ring edge at an **on-path** station, removed by O1's exact refinement theorem before any sheet is made (§7.3) | no: it does not exist in the assembly |

A crease at θ = 0 **stays a crease**: it has an assignment and may fold, so it is never dissolved (O2 §1). A seam with θ = 0 stays a seam.

### 6.2 Vertex classes, totals and topology

- **Vertex classes.** Every boundary breakpoint of every sheet is a point (uid, rest point). Classes are generated by the seam pairings p_j ~ q_{n−j}. (O2 sheets have no interior vertex, by O2 E4.)
- **Total** of a class: the sum, over every face of every sheet that has a vertex at a member point, of that face's interior angle there (rest geometry, float, atan2 of exact cross and dot products).
- **Interior class:** every boundary interval incident to a member point is in a seam. Otherwise it is a boundary class.
- **Result M1 (manifold vertices).** At a class, link two face corners when they share a crease or a paired interval. Each corner has two sides; a crease side links to exactly one corner of the same sheet, a seamed side to exactly one corner across the seam (by `boundary-reused`), a free side to none. So each corner has degree ≤ 2. Each pairing p_j ~ q_{n−j} comes with a link between the corners at the paired interval's ends, and the corners of one sheet at one point are linked by creases (a fan). So each class's corner graph is connected, hence a path (boundary class) or a cycle (interior class): **every vertex of an assembly that passes §4.3 is a manifold vertex.** ∎ M1 is **combinatorial**: it says nothing about an embedding, and sheets may still intersect in space (§5.7). The starting interval of a chain that is a whole boundary loop is part of the declaration and is not canonicalised (v1.1).
- **Euler characteristic** χ = V − E + F, with V the number of classes, E = (number of creases) + (number of paired interval pairs) + (number of free intervals), F the number of current faces over all sheets. Each face edge along a sheet boundary is exactly one interval (I1), so E counts each assembled edge once.
- **Orientability** holds by construction (S-3: each paired edge is traversed once in each direction).
- A closed assembly of genus 0 has χ = 2, and the angle defects of its interior classes sum to 720° (Descartes), which fixtures H1 and H2 check.

### 6.3 Dissolvability: necessary, not sufficient

- **Local condition (necessary).** A seam could be replaced by a flat join inside one sheet only if (i) its measured dihedral satisfies |θ| ≤ (d(P) + d(Q) + 2)·1e-7° at every segment (v1.1), and (ii) every class at its vertices that is interior has total 360° within 1e-9° (O1's flatness band). M3 reports this as `locally_dissolvable` per seam.
- **Not sufficient.** Fixture Y6 (a flat square frame of four trapezoids) has θ = 0 on all four seams and no interior class, so every seam is locally dissolvable. But welding **any single** seam already gives a non-convex union (two adjacent trapezoids form a non-convex hexagon), which O2 rejects, and welding all four gives an annulus (χ = 0), which is not an O2 sheet (O2 sheets are discs, and holes are D-9) (v1.1). Fixture H5's coplanar ±y ring seams have θ = 0 but interior classes with total 286.2602°, so they are not even locally dissolvable (D-8 CX3). Global dissolvability needs, in addition, that the welded union is a valid O2 sheet (one strictly convex integer outline whose creases form a tree), which M3 does not decide.
- **M3 never welds.** The only removal of an edge is the O1 on-path dissolution of §7.3, which an exact theorem allows.

## 7. Composition of O1 v1.1 and O2 v1.1 (D-12, D-13)

### 7.1 Function

`compose_o1(stations, plan)` → `{"ok": true, "assembly_input", "provenance", "assembly", "report"}` or an error. It is atomic: on any error nothing else is returned, and its inputs are never modified.
- `stations`: an O1 v1.1 chain input (a list of 2 to 64 sections, §2 of O1 v1.1). Two stations give one band.
- `plan`: `{"caps": "none" | "both", "creases": [{"sheet", "face", "p", "q", "assignment"}], "angles": [{"sheet", "endpoints", "angle"}], "dihedral_override": {seam id: θ}, "gap_tolerance_q": g, "tolerance_source": s}`. Creases are O2 insertions in chart coordinates, applied in list order (`face` is an O2 face id of that sheet at that moment). Angles address creases by their stable id (§3.2). The overrides exist only to state negative and inconsistent fixtures. (v1.2) Every plan key is optional, with the defaults `caps` "none", `creases` [], `angles` [], `dihedral_override` {}, `gap_tolerance_q` 0 and `tolerance_source` "" (an empty source is allowed only when g = 0).

### 7.2 Steps

1. Run O1 v1.1 `chain` (or `section_transition` for two stations), unchanged. Any O1 error is `operator-rejected` with the O1 code. A normal other than [0, 0, 1] is O1's `unsupported-plane`: **tilted sections and tilted chains are rejected (D-12)**.
2. Every station must be a polygon (≥ 3 vertices); otherwise `unsupported-topology`.
3. Dissolve on-path rings (§7.3) and take the faces of the remaining bands from O1 v1.1 `section_transition` between consecutive remaining stations.
4. Build one O2 sheet per lateral face, and one per end cap if `caps = "both"`, through the M3 chart (§2.3). The outline is the chart image of the face's vertices. A face that is not admissible is `chart-not-admissible` (the first by uid order); then an admissible outline that O2 `make_sheet` rejects (coordinates beyond 10⁹ q) is `operator-rejected` (o2, its code), by uid order (v1.1). Sheet uids: `band:{z_lo}:{z_hi}:{n_x}:{n_y}` (station heights in quanta, primitive direction) and `cap:{z}`.
5. Put the plan's creases and angles into the sheets of the generated `assemble` input (§5.0). `compose_o1` applies the same insertions with O2 to know the current intervals; `assemble` then applies them from the recipe and poses with the default root face. Any O2 error is `operator-rejected` with the O2 code.
6. Generate the seams from O1's adjacency, after the creases, from the **current** intervals:
   - **lateral**: faces k and k + 1 of one band (cyclically) share the lateral edge `lateral_edges[k]`;
   - **ring**: at a non-dissolved interior station K, for each edge of K with outward normal n, the face of direction n below and the face of direction n above;
   - **cap**: for each edge of an end section, the cap and the face of the adjacent band whose support set on that section is that edge.
   Each seam's chains are the current intervals of the two sheets along the shared 3D segment, in each sheet's boundary order. Seam ids: `{kind}:{uid_P}|{uid_Q}`, with P the smaller uid. The generation does not compare the two sides; `assemble` does. If they are subdivided differently (a crease ends inside a seamed edge on one side only), the composition fails there with `count-mismatch` or `length-mismatch` (§4.3): matching subdivisions must be inserted on both sides (fixture H7).
7. Declared dihedral of each seam: §4.4 evaluated on the O1 geometry (unit normals e₃ of the two charts and the 3D edge), unless overridden.
8. Root: the smallest uid, with the placement of its chart (§2.3 (c)): exact rational R₀ and integer t₀ = o.
9. Run `assemble` (§5, §6) on the result.

### 7.3 Exact dissolution of on-path rings

**Lemma R (runs of on-path rings).** Let stations A₀, …, A_k (polygons at z₀ < … < z_k) be such that every interior A_i is on the path of its neighbours (O1 v1.1 §3.5 `on_path`). Then every A_i = (1 − σ_i)A₀ ⊕ σ_i A_k with σ_i = (z_i − z₀)/(z_k − z₀), and O1(A₀, A₁) ∪ … ∪ O1(A_{k−1}, A_k) = O1(A₀, A_k).
*Proof.* `on_path` at A_i means h_{A_i} = (1 − s_i)h_{A_{i−1}} + s_i h_{A_{i+1}} for every direction, with s_i = (z_i − z_{i−1})/(z_{i+1} − z_{i−1}), because support functions add under ⊕ and scale with positive factors. So for each direction n the points (z_i, h_{A_i}(n)) are each on the segment of their neighbours, hence all collinear, and h_{A_i}(n) is the linear interpolation between the ends. A convex body is determined by its support function, so A_i = (1 − σ_i)A₀ ⊕ σ_i A_k. The union statement follows by applying O1 v1.1 §3.3 item 3 (refinement) k − 1 times. ∎

So a ring that O1 classifies `tessellation-ring` is removed, and each maximal run of bands joined by such rings is replaced by the single band between its end stations. Its edges were tessellation edges (dihedral 0, vertices at 360°); they do not exist in the assembly. `seam-ring` and `mixed-ring` stations stay, and their ring edges become ring seams. A **mixed-ring** edge that O1 calls `dissolvable` (coplanar) is still a **seam** in M3 (no welding, §6.3).

### 7.4 What the composition promises

- **Geometry is preserved exactly.** With every crease angle 0 and no override, the assembled rest geometry is exactly the O1 band geometry: each sheet's chart placement maps its outline onto its O1 face (rational identity), and the derived placements reproduce those positions within the bands of §5.5, with closure `closed`.
- **O2 preserves its own invariants inside each sheet** (lengths, areas exactly, the crease tree, assignments), and the stable ids of §3.
- **Provenance**: for each sheet, the O1 band (station heights and digest) and face direction it came from; for each dissolved ring, its station; the O2 sheet digests before and after the creases.
- It is a **limited exact special case**: faces with exact integer charts only (§2.3), parallel planes only, closed bands only.

## 8. Error codes and precedence (total)

`assemble`, in this order. The first failing check wins. Within a step, sheets go by uid and seams by id; within a seam, side a comes before side b, then chain position. **Seams are processed seam-major**: every step-5 check of one seam runs before the next seam (v1.1).
1. `malformed-input`: types, keys and nesting; `bool` where a number is required; a float where an integer is required; NaN or ±∞; a non-string id; an empty chain (v1.2); a rational not in lowest terms or with den ≤ 0 (in an interval id, a crease endpoint or R₀); two angle entries of one sheet with the same stable crease id; an empty `tolerance_source` with g > 0.
2. `out-of-bounds`: more than 256 sheets; more than 1024 seams; a chain longer than 1024 intervals; g > 10⁹; |t₀| > 10⁹ q per coordinate; a numerator or denominator of R₀ above 10³⁰ in absolute value (v1.1: the chart rotations of `compose_o1` can have denominators above 10⁹, §10).
3. `duplicate-sheet`. Then, per sheet: `operator-rejected` from O2 `make_sheet`, then from each insertion in order; `unknown-crease` (an angle whose endpoints are not a crease of the final sheet); `operator-rejected` from O2 `pose` (for example `angle-out-of-range` or `assignment-mismatch` of a crease angle).
4. `unknown-sheet` (the root), then `improper-rotation` (R₀ not orthogonal, or det R₀ = −1).
5. Per seam, seam-major: `duplicate-seam` → `unknown-sheet` → `invalid-boundary-id` / `stale-boundary-id` (by chain position; an id whose `sheet` is not its side's sheet, whose `edge` is not a counter-clockwise outline edge of that sheet (a reversed edge included), or whose endpoints are not breakpoints, or with t₀ ≥ t₁, is `invalid-boundary-id`) → `chain-order` / `chain-discontinuous` (§4.3 item 2) → `boundary-reused` (within the seam, or with an earlier seam) → `count-mismatch` → `length-mismatch` → `angle-out-of-range` (the seam's θ).
6. `disconnected-assembly`.

`compose_o1`: `malformed-input` (the plan) → `out-of-bounds` (the plan's g) → `operator-rejected` from O1 (any O1 code, including `unsupported-plane`, `malformed-input` of a station and `degenerate-interior-station`) → `unsupported-topology` (a point or segment at an **end** station; an interior one is O1's `degenerate-interior-station`) → `chart-not-admissible` → `operator-rejected` from O2 `make_sheet` on an admissible chart → `unknown-sheet` (a plan entry that names no sheet) → then `assemble`'s order on the generated input. The generated input is never malformed. It can exceed the 256-sheet or 1024-seam bound (the re-review's example: a prism over a convex 300-gon with Pythagorean edge normals gives 302 admissible sheets); that is then `out-of-bounds` in `assemble`'s order (v1.1, re-review).

Every error is `{"ok": false, "error": {"code", "detail"}}`. `operator-rejected` adds `"operator": "o1" | "o2"` and `"cause"`, the operator's code. No exception is raised for an expected failure. `detail` is informative, **except** (v1.2) two contract fields: for every seam-level error of step 5, `detail` contains the failing seam's id; for `stale-boundary-id`, `detail` contains the id's children (the current interval ids between its endpoints, in order). Either may be a JSON object field or appear as canonical JSON inside a string.

## 9. Output, canonical form and determinism

- `assemble` returns `{"ok": true, "assembly": exact, "report": float, "provenance": non-canonical}`.
- **Exact part** `assembly` (v1.1: no O2 ids or lineage, which depend on insertion order):
  - `version` (`"m3-contract-v1"`);
  - `sheets`, sorted by uid, each `{"uid", "outline" (O2's canonical integer ring), "faces" (the canonical rings of the current faces, sorted as O2 sorts rings), "creases" (sorted stable crease ids with their assignments), "geometry_digest" (O2's), "intervals" (ids in boundary order)}`;
  - `seams`, sorted by id, each with its canonical sides P and Q and their chains, `kind` (`tree` or `closing`), the anchor, g and `tolerance_source`;
  - `root`: `{"sheet", "rotation", "translation"}`;
  - `tree`: the BFS order of the sheets, each with its depth and the seam that placed it;
  - `classes`: the vertex classes, each a sorted list of member points with `interior`;
  - `edges`: the counts of creases, seam pairs and free intervals; `chi`.
- **Float part** `report`: the declared and measured dihedrals, placements, r_pos and r_rot per seam with their tolerances, `locally_dissolvable`, the verdicts, the per-class totals, `closure`, S, τ and every M_e. Declared θ are floats and live here; two assemblies that differ only in θ have the same exact part and digest.
- **Provenance** (not canonical, not digested): each sheet's O2 value and `o2.digest`, and for `compose_o1`, the O1 band and face each sheet came from, the dissolved stations, and the O2 digests before and after the creases.
- **Canonical JSON** as O1 v1.1 §4.2: `json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)`. **digest** = SHA-256 (lower-case hex) of the canonical JSON of the exact part. Floats never enter it.
- **Allowed input permutations**, which must give a byte-identical exact part and the same verdicts: the order of sheets and of seams in the input; swapping the a and b sides of any seam; the cyclic rotation and orientation of a synthetic sheet's outline; the insertion order of commuting creases (O2 E5) with their recipes. Float values may differ in the last bits; verdicts may not.
- **Determinism tests**: the permutations above; `PYTHONHASHSEED` 0 and 12345 give the same digest.
- **Cross-engine (P3D-6)**: exact outputs only, and only if a second implementation is actually compared; floats are never claimed across engines or platforms.

### 9.1 Output keys (v1.2)

v1.1 named the fields of §9 but not their JSON keys. They are fixed here, as the red tests read them (`test_m3.py` module docstring):
- `sheet_boundary(uid, sheet)` → `{"ok": true, "intervals": [interval id, …]}` in boundary order. `remap_boundary(uid, old, new)` → `{"ok": true, "kept": [ids], "split": [{"id", "children": [ids]}]}`, or the error `not-a-refinement` as `{"ok": false, "error": {"code", "detail"}}`.
- `assembly` (exact): `"version"`; `"sheets"` [{`"uid"`, `"outline"`, `"faces"` (rings of rational points), `"creases"` [{`"endpoints"`: [P0, P1], `"assignment"`}], `"geometry_digest"`, `"intervals"`}]; `"seams"` [{`"id"`, `"P"`: {`"sheet"`, `"chain"`}, `"Q"`: {`"sheet"`, `"chain"`}, `"kind"` ("tree" | "closing"), `"anchor"`, `"gap_tolerance_q"`, `"tolerance_source"`}]; `"root"` {`"sheet"`, `"rotation"`, `"translation"`} (as given); `"tree"` [{`"sheet"`, `"depth"`, `"seam"` (null for the root)}] in BFS order; `"classes"` [{`"members"`: [[uid, point], …], `"interior"`}]; `"edges"` {`"creases"`, `"seam_pairs"`, `"free"`}; `"chi"`.
- `report` (floats): `"seams"`, a dict by seam id, each {`"declared_dihedral"`, `"measured_dihedral"` (one per segment, in P's chain order), `"r_pos"`, `"r_rot"`, `"tol_pos"`, `"tol_rot"`, `"M_e"`, `"verdict"` ("closed" | "open" | "not-verified"), `"locally_dissolvable"`}; `"placements"` {uid: {`"rotation"`: 3 × 3 floats, `"translation"`: [x, y, z] in L}}, mapping a sheet's posed rest frame (its O2 pose with the default root face) to the assembled frame; `"classes"`, the totals in degrees, one per entry of `assembly["classes"]`, in the same order; `"closure"`; `"S"`; `"tau"`.
- `provenance` (not canonical): free-form, but `compose_o1` records the dissolved stations there.
- `compose_o1` → `{"ok": true, "assembly_input", "provenance", "assembly", "report"}`.
- `digest(assembly)` is the SHA-256 of `canonical_json` of the exact part.

## 10. Units, bounds and arithmetic

- Integers in quanta (1 q = 1e-6 L), as in O1 and O2. Chart coordinates are integers by admissibility.
- **Exact arithmetic is unbounded** (Python integers and `fractions.Fraction`); the bounds below only say how large values can get (v1.1; v1.0's 2⁶⁴ claim was false). A section edge vector has components below 2·10⁹ q, so |n| < 2√2·10⁹; h ≤ 2·10⁹ q and |c| ≤ |h_A(n)| + |h_B(n)| < 2·(√2·10⁹·|n|), so |N| < 2·10¹⁹ and the chart denominators |N|·|n| < 6·10²⁸ < 2⁹⁶. Hence the R₀ bound of 10³⁰ in §8.
- Interval parameters t are rationals whose denominators divide the O2 chord denominators (O2 §2: |den| ≤ 8·10¹⁸).
- Squared lengths are compared as exact rationals.
- Float: positions in L (float64), angles in degrees, `math.atan2` only (never `acos`).

## 11. Fixtures and frozen expected results

Coordinates in L; the fixture file stores them × 10⁶ as integers. "Closed" means `closure = "closed"` with every seam closed; residuals of closed fixtures are within their tolerances. Angles ≈ to 1e-4°.

### 11.1 Synthetic assemblies (`assemble`)

| ID | Input | Expected (closed forms) |
|---|---|---|
| Y1 identity | sheet `S` = square (0,0), (6,0), (6,6), (0,6); insert x = 4, then x = 2 into the face containing it | the §3.1 counterexample. Before the second insertion the bottom edge's intervals are t = [0, 2/3], [2/3, 1]; after, [0, 1/3], [1/3, 2/3], [2/3, 1]. `remap_boundary`: [2/3, 1] **kept** with the same id; [0, 2/3] **split** into [0, 1/3], [1/3, 2/3]. A seam that references [0, 2/3] on the new sheet is `stale-boundary-id` with those two children. The same two creases inserted in the other order give the same interval ids (I3) |
| Y2 cube corner | sheets `T1`, `T2`, `T3`, each the triangle (0,0), (1,0), (0,1). Seams `s12`: T1's edge (0,0)→(1,0) with T2's edge (0,1)→(0,0); `s23`: T2's (0,0)→(1,0) with T3's (0,1)→(0,0); `s31`: T3's (0,0)→(1,0) with T1's (0,1)→(0,0). Root T1, R₀ = I, t₀ = 0 | (a) all θ = −90°: **closed**. Tree seams `s12` (places T2) and `s31` (places T3); closing seam `s23`. Closed-form placed coordinates (v1.1): T1 = (0,0,0), (1,0,0), (0,1,0); T2 = (0,0,0), (0,0,−1), (1,0,0); T3 = (0,0,0), (0,1,0), (0,0,−1) (the images of (0,0), (1,0), (0,1)). One interior class (the apex) with total 270°, three boundary classes of 90°; χ = 4 − 6 + 3 = 1. (b) all θ = +90°: **closed** (the mirror corner, fronts inward). (c) all θ = 0: **open**; the closing seam `s23` has r_pos = √2 L = 1.414214 L and r_rot = 90° |
| Y3 tube (self-seam) | sheet `R` = rectangle (0,0), (8,0), (8,1), (0,1); creases x = 2, 4, 6 (mountain); self-seam `self` of the edge (8,0)→(8,1) with the edge (0,1)→(0,0), θ = −90°; root R, R₀ = I, t₀ = 0 | (a) crease angles −90°, −90°, −90°: **closed**; the posed faces are congruent to the four lateral faces of v1.1 F2 (rectangles 2 × 1 L); χ = 8 − 12 + 4 = 0. (b) −90°, −90°, −80° on x = 2, 4, 6 in that order (−80° on the end crease x = 6, v1.2): **open**, r_pos = 4 sin 5° L = 0.348623 L, r_rot = 10°. (With −80° on the middle crease the residual would be 4√2 sin 5° = 0.493027 L; that variant is not a fixture.) |
| Y4 bent vs straight | sheet `P` = square (0,0), (2,0), (2,2), (0,2), chain (2,0)→(2,2)→(0,2) (two intervals, a 90° turn in the plane). Sheet `Q` = rectangle (0,0), (4,0), (4,1), (0,1) with crease x = 2 (valley), chain (0,0)→(2,0)→(4,0). One seam `s`, root P, R₀ = I, t₀ = 0 | (a) crease angle 0, seam θ = 0: lengths 2 = 2 and 2 = 2 (S-2 holds exactly); `s` is a **tree** seam; **open** with r_pos = 2√2 L = 2.828427 L. Gap boundary: g = 2828428 q → **closed**; g = 2828427 q → **open**. (b) (v1.1) crease angle +90° and seam θ = +90°: **closed**, r_pos ≈ 0 (Q's straight chain is bent by its crease to match). (c) (v1.1) bent against bent: Q replaced by the square (0,0), (2,0), (2,2), (0,2) with chain (0,2)→(0,0)→(2,0), θ = 0: **open**, r_pos = 4 L (two convex corners glue only at ±180°, which is excluded) |
| Y5 hinge | Y2 (a), but the closing seam's declared θ is −60° | **open** with r_pos ≤ tol_pos (≈ 0) and r_rot = 30°: the positional residual alone would have passed (T4) |
| Y6 frame | four sheets in z = 0: `Fb` = (−3,−3), (3,−3), (1,−1), (−1,−1); `Fr` = (3,−3), (3,3), (1,1), (1,−1); `Ft` = (3,3), (−3,3), (−1,1), (1,1); `Fl` = (−3,3), (−3,−3), (−1,−1), (−1,1). Seams, each a one-interval chain, θ = 0: `d1` Fb (3,−3)→(1,−1) with Fr (1,−1)→(3,−3); `d2` Fr (3,3)→(1,1) with Ft (1,1)→(3,3); `d3` Ft (−3,3)→(−1,1) with Fl (−1,1)→(−3,3); `d4` Fl (−3,−3)→(−1,−1) with Fb (−1,−1)→(−3,−3). Root Fb, R₀ = I, t₀ = 0 | **closed**; every seam `locally_dissolvable`; no interior class; χ = 8 − 12 + 4 = 0 (an annulus). Welding any one seam gives a non-convex union: not globally dissolvable into one O2 sheet (§6.3) |
| Y7 mirrors | (a) Y2 (a) with R₀ = diag(1, 1, −1); (b) (v1.1) Y4 (a) with P's chain listed as [(2,2)→(0,2), (2,0)→(2,2)] (reverse boundary order); (c) Y2 (a) with θ = +90° on `s12` and `s31` and −90° on `s23` | (a) `improper-rotation`; (b) `chain-order`; (c) **open** (the reviewer: r_rot = 180°) |
| Y8 reuse and chains (v1.1: inputs frozen) | (a) Y2 (a) plus seam `s4`: T1's (0,0)→(1,0) with T2's (1,0)→(0,1), θ = −90°; (b) Y3 (a) with the self-seam's a and b chains both [(8,0)→(8,1)]; (c) Y2 (a) plus seam `s4`: a = T1 [(0,0)→(1,0), (1,0)→(0,1), (0,1)→(0,0), (0,0)→(1,0)] (past the whole loop), b = T2 [(1,0)→(0,1)]; (d) Y3 (a) plus seam `s9` on `R`: a = [(0,0)→(2,0), (4,0)→(6,0)], b = [(6,1)→(4,1), (4,1)→(2,1)]; (e) Y3 (a) with the self-seam's b interval written as t = [1/2, 1/2] on edge (0,1)→(0,0); (f) Y3 (a) plus seam `s9`: a = R's bottom edge with t = [0, 1/8], b = R's top edge with t = [7/8, 1] | (a) `boundary-reused` on `s4`; (b) `boundary-reused`; (c) `boundary-reused`; (d) `chain-discontinuous`; (e) `invalid-boundary-id`; (f) `invalid-boundary-id` (1/8 is not a breakpoint) |
| Y9 counts (v1.1: inputs frozen) | sheets `A` = rectangle (0,0), (2,0), (2,1), (0,1); `B` = the same rectangle with crease x = 1 (valley); `C` = rectangle (0,0), (2 L + 1 q, 0), (2 L + 1 q, 1), (0,1). Root A, R₀ = I, θ = 0. (a) seam a = A's bottom [(0,0)→(2,0)], b = B's bottom two intervals; (b) seam a = A's bottom, b = C's bottom | (a) `count-mismatch` (differing subdivisions are rejected); (b) `length-mismatch` |

### 11.2 Compositions (`compose_o1`)

| ID | Input | Expected (closed forms) |
|---|---|---|
| H1 box | stations: square (±1, ±1) at z = 0 and z = 1; caps both | 6 sheets, 12 seams (4 lateral, 8 cap), every θ = −90°; **closed**; 8 interior classes, total 270° each (defect 90°, sum 720°); χ = 2 |
| H2 frustum | square (±6, ±6) at z = 0, square (±3, ±3) at z = 4; caps both. Without caps as H2′ | every lateral chart is the trapezoid (0,0), (12,0), (9,5), (3,5). Lateral θ = −acos(9/25) = −68.8998°; bottom cap θ = −acos(−3/5) = −126.8699°; top cap θ = −acos(3/5) = −53.1301°. **Closed**; totals 2·atan2(5, 3) + 90° = 208.0725° at A and 2·(180° − atan2(5, 3)) + 90° = 331.9275° at B; defects sum to 720°; χ = 2. H2′: 4 sheets, 4 seams, **closed**, χ = 0 |
| H3 waist (off-path) | (±6, ±6) at z = 0, (±3, ±3) at z = 4, (±6, ±6) at z = 8; no caps | O1: `seam-ring`. 8 sheets, 12 seams (8 lateral, 4 ring); ring θ = +acos(7/25) = +73.7398° (valley); lateral θ = −68.8998°; **closed**; the 4 K classes are interior, total 4·(180° − atan2(5, 3)) = 483.8550° (O1 reports the same 483.855°); χ = 0 |
| H4 on-path | (±12, ±12) at z = 0, (±9, ±9) at z = 4, (±6, ±6) at z = 8; no caps. Also with creases along the dissolved ring line v = 5 in every face (θ = 0) | O1: `tessellation-ring`, dissolved (Lemma R). The exact part equals that of the single band (±12) z = 0 → (±6) z = 8 (charts: trapezoid (0,0), (24,0), (18,10), (6,10)), except the provenance, which records the dissolved station. With the creases: each sheet has one crease from (3, 5) to (21, 5) (a **crease**, kept at θ = 0, not dissolved), the lateral seams become two-interval chains on both sides, **closed** |
| H5 mixed ring | (±2, ±1) at z = 0, (±5, ±1) at z = 4, (±2, ±1) at z = 8; no caps | O1: `mixed-ring` (±y edges `dissolvable`, ±x `seam-dihedral`). ±x charts: rectangles 2 × 5; ±y charts: trapezoids. Ring θ: ±y 0 (flat), ±x −acos(7/25) = −73.7398° (mountain, a bulge). **Closed**; the K classes are interior with total 2·acos(3/5) + 180° = 286.2602° ≠ 360°, so the flat ±y ring seams are **not** locally dissolvable; χ = 0 |
| H6 crease in a face | H2′ with a crease in the +x face sheet from (6, 0) to (6, 5) (chart), valley | (a) θ = 0: **closed**; the crease is kept; areas 22.5 + 22.5 = 45 L² exactly; lengths preserved. (b) θ = +20°: **open**; on the closing seam r_pos = 12 sin 10° L = 2.083778 L and r_rot = 20°, whichever lateral seam closes the cycle (the trapezoid is symmetric about the crease) |
| H7 segmentation | H1 with a crease in the bottom cap along x = 0, chart points (0, −1) and (0, 1) (the bottom cap chart is (x, −y)); then additionally the 3D line x = 0 in the +y wall (chart (u, v) = (1 − x, z): points (1, 0), (1, 1)), in the −y wall (chart (x + 1, z): points (1, 0), (1, 1)) and in the top cap (chart (x, y): points (0, −1), (0, 1)), all valley at θ = 0 | first: `count-mismatch` on the first **failing** seam by id, `cap:band:0:1000000:0:-1|cap:0` (the −x bottom-cap seam sorts earlier and is valid); second: **closed**. Only the four cap seams with the ±y walls become two-interval chains (matched segmentation); the lateral wall seams stay one interval (v1.1) |
| H8 rejections | (a) v1.1 F1 (square → diamond); (b) (±6, ±6) at z = 0 → (±3, ±3) at z = 3 (N ∝ (1, 0, 1), \|N\|² = 2); (c) H2′ with the station at z = 4 carrying `normal` [0, 1, 1]; (d) (v1.1) stations: the point (0, 0) at z = 0 and the square (±1, ±1) at z = 1 (an **end** station); (e) H2′ with a plan crease naming sheet `band:0:9:1:0`; (f) H2′ with a crease in `band:0:4000000:1:0` from chart (20, 0) to (20, 5); (g) (v1.1) in quanta: A = (0,0), (−5,−5), (4,−3) q at z = 0, B = A − (4, 0) q at z = 1 q | (a), (b), (g) `chart-not-admissible`; (c) `operator-rejected` (o1, `unsupported-plane`); (d) `unsupported-topology`; (e) `unknown-sheet`; (f) `operator-rejected` (o2, `line-misses-panel`) |

### 11.3 Input completions (v1.2)

v1.1 left some inputs open. These choices are frozen with the red fixtures, `m3-fixtures.json` `_meta.input_completions`, and change no stated value: in Y1 the creases are valley, and the seams that test stale ids pair S with a second sheet U = rectangle (0,0), (4,0), (4,1), (0,1) L, at θ = 0; in Y3 (b) −80° is on x = 6; Y4 (a) writes the crease angle 0 explicitly; Y9's seam id is `s`; H8 (a), (b) and (g) use caps "none"; compose fixtures carry all six plan keys.

## 12. Tests, oracles and properties (frozen before tests are written)

### 12.1 Mandatory tests

Every fixture of §11 and every negative control below is a test, through the public functions only (`sheet_boundary`, `remap_boundary`, `assemble`, `compose_o1`, `canonical_json`, `digest`). No mocks, spies or sleeps; seeded generators (`random.Random(seed)`); expected values from the fixture file and the oracles, never from `m3.py`.

| ID | Property | Cases |
|---|---|---|
| P1 | identity stability: after random O2 insertions, every interval id of the previous sheet is either kept or split exactly into its `remap_boundary` children (oracle BI), and ids not touched by the new crease are byte-identical | seed 20261201: 100 sheets (outlines as O2 Q1), 8 insertions each |
| P2 | permutation invariance (§9): sheets, seams, side swap, outline rotation and orientation, commuting insertion orders | Y2, Y3, Y6, H2, H3, H7, and 50 random permutations from seed 20261202 |
| P3 | `PYTHONHASHSEED` 0 and 12345: same digest | all fixtures |
| P4 | rigid invariance: replacing R₀, t₀ by another exact proper rotation (a signed permutation, det +1) and integer translation leaves every verdict, r_pos within tol_pos and r_rot within tol_rot | all closed fixtures, the 23 non-identity signed-permutation rotations |
| P5 | O1 reproduction: for H1–H5 with zero crease angles, every assembled vertex equals its O1 3D vertex within (d + 1)·τ (oracle OP) | H1–H5 |
| P6 | atomicity: every negative control returns exactly its code and nothing else; the canonical JSON of the input is unchanged after every call | all controls |
| P7 | random seams: seeded random corruptions of valid fixtures (an id's t perturbed, a chain reversed, an interval duplicated or dropped, a length changed by 1 q) return the code the oracle classifies | seed 20261203: 300 cases |

### 12.2 Oracles (in `oracles_m3.py`, which must not import `m3.py`, `o1.py`, `o1v2.py` or `o2.py`; a test checks that)

| Oracle | Algorithm (different from the implementation) | Exactness |
|---|---|---|
| BI: boundary intervals | from the fixture's crease endpoints and outline only: for each outline edge, the exact parameters of every endpoint that lies on it (a point-on-segment test), sorted | exact |
| CH: chart | for a face: every pairwise squared distance of the chart outline equals the 3D one, and the chart's signed area has the sign of the 3D Newell normal against N | exact |
| QP: placement | quaternion composition along a BFS rebuilt from the seam list, with the anchor frames of §5.2 recomputed from the posed outlines and the O2 fold convention | float |
| RES: residuals | r_pos from QP placements; r_rot from the quaternion of C_e: 2·atan2(|v|, |w|) | float |
| TOP: topology | vertex classes by union-find on paired points; χ; corner-graph path/cycle check (M1) | exact |
| ANG: totals and dihedrals | totals from face rings; dihedrals by the convention from Newell normals | float |
| OP: O1 reproduction | the O1 3D vertices from the independent hull oracle H of `oracles.py` (which does not import `o1.py`) | exact (compared within bands after placement) |
| CF: closed forms (v1.1) | values written in the fixture file from §11, independent of the §5.2 formulas: the Y2 (a) placed coordinates, the Y3 (a) faces congruent to the F2 lateral rectangles (2 × 1 L, by pairwise distances), and every closed-form r_pos, r_rot, θ and total of §11. QP re-derives §5.2, so it cannot catch a sign error in the contract itself; CF and OP can | exact values, compared within bands |

### 12.3 Negative controls

Every code of §8 has at least one control with exactly one cause, including (v1.1) a multi-interval `chain-order` (Y7 (b)), an interval id with a reversed parent edge (`invalid-boundary-id`), a seam θ of +180° and of −180° (`angle-out-of-range`), a non-orthogonal R₀ (`improper-rotation`), a crease angle naming no crease (`unknown-crease`), an R₀ entry not in lowest terms (`malformed-input`) and H8 (g). The precedence pairs: (i) an out-of-bounds g **and** an unknown sheet → `out-of-bounds`; (ii) a stale id **and** a count mismatch on the same seam → `stale-boundary-id`; (iii) `chain-order` **and** `length-mismatch` → `chain-order`; (iv) seam-major processing: seams `s1` (a `length-mismatch`) and `s2` (reusing an interval of `s1`) → `length-mismatch` on `s1`; with the ids swapped so that the reusing seam sorts first, its interval is still free when it is checked, and the seam that comes later reports `boundary-reused`; (v) a tilted station **and** a non-admissible face → `operator-rejected`.

### 12.4 Fault controls and measurements (after green)

- **Targeted fault controls** (by the independent final reviewer): at least 30 mutants of `m3.py` covering the anchor sign, the axis direction, tree vs closing classification, the depth factor, the side canonicalisation, reverse pairing, the stale/invalid split, `boundary-reused` scope, length comparison, dissolution, chart orientation and the error order. Every surviving mutant is reported with a reason; none is hidden.
- **Coverage**: line coverage of `m3.py` by the suite with the standard-library `trace` module, reported as measured.
- **Measured, not budgeted**: the worst r_pos/τ over all closed fixtures; time of `compose_o1` and `assemble` against the number of seam segments (a zigzag waist chain of 2…64 stations and a tube of 4…64 creases), with the interpreter and machine named. No performance claim.

## 13. Resolution of the D-8 deficiencies (what changed from the design note)

| D-8 text | Deficiency | M3 resolution |
|---|---|---|
| §2 canonical id `(sheet, k, j)`, "stable … apart from appending" | ordinal j shifts when an endpoint is inserted earlier on the edge (§3.1) | exact interval ids by parent edge and rational parameters; lineage and stale ids (§3) |
| §2 "sheet id … unique", digest not separated | identity vs content unclear | `uid` vs O2 digest (§3.2) |
| §3 S-2 "or within a declared … tolerance" | a length tolerance cannot be fixed by posing | exact lengths only; a declared gap applies only to positions (§4.3, §5.5) |
| §3 S-4 "front normals … on the same side" | ambiguous; adjacent normals need not align | the signed seam dihedral by the repository convention (§4.4) |
| §4 "two points and the front normal fix the motion" | true only with the dihedral; one segment leaves a hinge rotation | θ mandatory; X_e (§5.2); T4 |
| §4 "for a tree of seams it is 0 by construction" | only the anchor of each tree seam; other paired vertices are free | T1; r_pos over all vertex pairs |
| §4 "six scalar equations" per cycle, residual S-5 as max distance only | a collinear closing chain hides a rotation | C_e, r_rot, T2–T4 |
| §2 dissolvable "only if" dihedral 0 and 360° | stated as if sufficient | necessary only; Y6 counterexample (§6.3) |
| CX4 tetrahedral corner | not representable on integer sheets | cube corner Y2 (§5.8) |

## 14. Not verified, deferred and open

- Not verified: collision, a folding path, physical seam closure, thickness, contact, support, bond behaviour (§5.7); cross-engine float agreement; any visual reading.
- Deferred: faces that have an exact chart other than the M3 chart (|N| integer with |n| irrational, or |N| and |n| integers with a non-integral M3 chart, H8 (g)); band nets as sheets; seams with differing subdivisions; three-sheet edges; holes; multi-host attachments (all M4 under D-9); tilted chains (D-12).
- Open owner questions are unchanged: Q1, Q2 and Q4 (D-11 resolves none of them for production), ADR 0019.

## 15. Versions

| Version | Commit | Change |
|---|---|---|
| v1.0 | `a55fab0` | draft for the independent review, before any M3 test or script. Its text had a literal backslash before every backtick (a rendering defect of how the file was written, not a content change) |
| v1.1 | `0b2a441` | the review's amendments (§16), before any M3 test or script; the backslashes removed |
| v1.1 (freeze) | `ce3330b` | the re-review's one required sentence (§8, compose bounds) and its four nits (Y3 seam id `self`, the H7 failing seam named, duplicate angle entries `malformed-input`, R₀ numerators bounded); **FROZEN** after the reviewer confirmed this text (§16.1). No fixture value changed |
| v1.2 | this commit | interface amendment found while the separate test author wrote the red tests against v1.1, before any implementation (§16.2): output keys (§9.1); the two contract fields of `detail` (§8); an empty chain is `malformed-input` (§4.3); r_rot is `null` on tree seams (§5.4); Y3 (b) names the crease that carries −80°; plan defaults (§7.1); input completions (§11.3). No mathematics, fixture value or tolerance changed; the only precedence addition is the empty chain at §8 step 1, with the control `malformed_a_seam_with_an_empty_chain`. **FROZEN** after the re-review confirmed the four fixes (§16.2), at `9e34106` |
| v1.3 | this commit | errata E1–E6 (§17) from the independent final review of the M3 implementation (PASS WITH FINDINGS): stricter reporting on open seams, the unjudged rotation never gives `closed`, order-independent `duplicate-seam`, compose plan duplicates, input validation of `sheet_boundary` and `remap_boundary`, `unknown-seam` for override keys. Each makes the contract stricter or total; no fixture value, tolerance or band is weakened. **FROZEN** after the re-review of §17 (below) |

## 16. Independent review of v1.0 (2026-12-01)

**Reviewer.** A separate agent that wrote none of the contract. It worked on v1.0 (`a55fab0`) with its own exact sheets, intervals, pose, X_e, BFS tree, residuals, topology, band faces and charts, in Python outside the repository, and used `o1.py` and `o2.py` only to confirm that fixture inputs are accepted, classified or rejected as stated.
- **Verdict: GO WITH AMENDMENTS** (2 blockers, 5 majors, 11 minors, 1 nit). Under the freeze-first rule this means no test or implementation until the amendments are written in and the amended clauses are re-reviewed.

**Held, reproduced with its own code:** G1, G3 (a) both directions (a rational Householder chart for N = (3, 4, 12)), G3 (b) orientation and integrality; the §3.1 counterexample, Y1 and I1–I4; the seam dihedral formula and its signs; X_e realizing the convention's θ (compose placements reproduced O1's vertices to ≤ 8.3e-15 L in H1–H5); T1, T2, T4; M1 (not broken by pinches, self-seams, whole-loop chains or a sheet glued to itself at a point); the χ count; Lemma R, with dissolution independent of the order in which rings are dissolved; and every other value of §11: Y2 (√2 L, 90°), Y3 (4 sin 5° L, 10°), Y4 (a) (2√2 L and both gap boundaries), Y5 (0, 30°), Y6, H1–H6 (all charts, θ, totals 208.0725°, 331.9275°, 483.8550°, 286.2602°, χ), H7, H8 (a)–(c), (f).

| # | Severity | Finding | Applied in v1.1 |
|---|---|---|---|
| 1 | blocker | Y4's "bent the same way" variant is **open** (r_pos = 4 L at θ = 0; two convex corners glue only at ±180°), not closed | Y4 (c) is now that open control; the closing variant is Y4 (b): Q's crease at +90° and seam θ = +90° |
| 2 | blocker | the exact part held the O2 value and digest, whose ids depend on insertion order (Y3: 5 distinct `o2.digest` in 6 orders), so P2 could not pass | §9: `geometry_digest`, rings and stable crease ids in the exact part; the O2 value in `provenance` |
| 3 | major | a one-interval chain cannot be listed against boundary order (ids have no direction), so Y7 (b) was unreachable | §4.3 item 2 states it; Y7 (b) uses Y4's two-interval chain |
| 4 | major | `chain-discontinuous` vs `chain-order` precedence undefined; [α, α] was discontinuous before reused | §4.3 item 2 rule; Y8 (c) is a forward chain past the whole loop |
| 5 | major | the conditioning threshold used world coordinates, so a root translation flipped Y2 (a) to `not-verified` | §5.5: M_e from sheet-local coordinates |
| 6 | major | the `assemble` input schema was not given | §5.0 |
| 7 | major | compose roots can have R₀ denominators above 10⁹ (1,125,150,185 on an admissible rhombus band) | §8: den ≤ 10³⁰; §10 bound |
| 8 | minor | an admissible chart can exceed O2's 10⁹ q bound | §7.2 step 4 and §8: `operator-rejected` (o2, `out-of-bounds`) |
| 9 | minor | the §10 bound (< 2⁶⁴) was false | §10: unbounded exact arithmetic; < 2⁹⁶ derived |
| 10 | minor | T3 holds only in exact arithmetic; with bands the verdict depends on the root | T3 qualified; the verdict is the canonical tree's |
| 11 | minor | "chain-order and improper-rotation are the only way to declare a mirrored seam" too strong | §4.4 reworded |
| 12 | minor | `chart-not-exact` also rejects faces that do have an integer chart (n = (3, 4), N = (3, 4, 12)) | renamed `chart-not-admissible`; §2.3 (b), §14; control H8 (g) |
| 13 | minor | "stale" includes unions never current | I4 says so |
| 14 | minor | H7: only the cap seams become two-interval chains | reworded |
| 15 | minor | several fixture inputs not frozen; H8 (d) needs an end station | Y6, Y8, Y9, H8 frozen |
| 16 | minor | undecided precedence cases | §8: seam-major order; reversed edge, wrong sheet, non-lowest terms, unknown crease, compose vs assemble |
| 17 | minor | the `locally_dissolvable` band undefined; Y6's argument weak | §6.3 band; any single weld is already non-convex |
| 18 | minor | QP re-derives §5.2, so it cannot catch a contract sign error | oracle CF; more controls (§12.3) |
| 19 | nit | M1 is combinatorial; a whole-loop chain's start is not canonicalised | §6.2 |

Not verified by the review, left to M3 and its final review: the real implementation and oracles, digest bytes, P2–P7 at scale, mutation results, other platforms and engines.

### 16.1 Targeted re-review of v1.1 (2026-12-01)

The same reviewer re-checked only the amended clauses of `0b2a441`, with its own code. **Verdict: GO WITH AMENDMENTS**, with one required sentence; after it, v1.1 can be frozen.
- All 19 findings are resolved as §16 maps them. Recomputed: Y4 (a) r_pos = 2.8284271247 L (tree seam, open); Y4 (b) **closed**, r_pos = 2.2e-16 L, measured dihedral +90° on both segments; Y4 (c) **open**, r_pos = 4.0 L; Y7 (b) `chain-order`.
- §5.0, the §4.3 item 2 rule, the §8 precedence (seam-major pair (iv) both ways, reversed edge, compose order probes), §9 (Y3's 6 insertion orders × 2 outline orientations give **one** exact sheet entry), §10 (|N|·|n| < 6·10²⁸ < 2⁹⁶), sheet-local M_e (Y2 (a) translated by 1000 L stays judged and closed, r_rot = 6.1e-15°), T3, §6.3 and the √3 statement all hold.
- The frozen inputs give the stated codes: Y2 (a) tree s12, s31 and closing s23 with the stated coordinates; Y6 tree d1, d2, d4 and closing d3, closed, χ = 0; Y8 (a)–(f); Y9 (a), (b); H8 (c)–(g).
- **Required:** the §8 sentence "never … out of bounds by construction" was false (a 300-gon prism gives 302 admissible sheets). Replaced as the reviewer worded it.
- **Nits applied:** the Y3 seam id, the H7 failing seam, duplicate angle entries, R₀ numerator bound, the minor count.
- **Freeze confirmation:** see the row "v1.1 (freeze)" in §15.

### 16.2 Interface amendment v1.2 (2026-12-01)

**Why.** The separate test and oracle author wrote the red tests against frozen v1.1 and reported six contract issues without changing the contract: v1.1 did not fix output keys; three fixtures expect content in `detail`, which v1.1 called informative only; an empty chain had no code; r_rot was defined only for closing seams; Y3 (b) did not say which crease carries −80° (4 sin 5° holds for an end crease; the middle crease gives 4√2 sin 5°); some inputs were open. It found **no contradicted value**: its independent oracle reproduced every closed form of §11. v1.2 closes these gaps before any implementation; the v1.1 text stays in history at `ce3330b`.

**Re-review of v1.2 (same reviewer).** First answer **NO**, with four mechanical items and the mathematics confirmed unchanged: (1) the empty chain was missing from §8 step 1 and had no control; (2) the test helper `mentions()` did not find compact canonical JSON in a `detail` string, so a conforming implementation could fail; (3) the title still said v1.0 and the "v1.1 (freeze)" row said "this commit"; (4) the red test docstring and `_meta.contract` cited v1.1. It confirmed: every §9.1 key matches what `test_m3.py` reads; §11.3 matches `_meta.input_completions`; Y3 (b) gives 0.348623 L with −80° on x = 6 or x = 2 and 0.493027 L on x = 4, r_rot 10° in all three; the null r_rot, the `detail` fields and the plan defaults are consistent. All four items are fixed in the freeze commit of v1.2 (the helper also searches compact separators; the control is added; labels corrected).

## 17. Errata v1.3 after the independent final review (2026-12-01)

The independent final review of the M3 implementation (`072e65b`, evidence `993e8fa`; verdict **PASS WITH FINDINGS**, README M3 section) found three implementation defects, two contract ambiguities and seven test gaps. The errata below supersede the clauses they name. Each is stricter than, or makes total, what v1.2 said. No fixture value of §11, tolerance or band changes. The oracle and the test helper that compares measured dihedrals are updated for E1 and E2: on the seven open seams of the fixtures (Y2 (c), Y3 (b), Y4 (a), Y4 (a) with the open gap, Y4 (c), Y5, Y7 (c)), a measured dihedral is now `null` and is compared by equality. No fixture has an unjudged closing seam, so E2 changes no existing verdict.

| # | Supersedes | Erratum |
|---|---|---|
| E1 | §5.4 measured dihedral; §6.3 `locally_dissolvable` | On a seam whose verdict is not `closed`, every entry of `measured_dihedral` is `null` and `locally_dissolvable` is `false`. On an open seam the two faces do not share the hinge, so the §4.4 angle is not defined. The reviewer showed it flipping `locally_dissolvable` from round-off: Y6 with `d2` at +90° gave −69.81° on `d3`, and two unit squares with an open second seam (r_pos = 1.414214 L) were reported locally dissolvable |
| E2 | §5.5 verdict rule | A closing seam whose rotation residual is **not judged** (ℓ < 1e-3·M_e) is never `closed`: it is `open` if r_pos > tol_pos, and `not-verified` otherwise. This is the reading of "the seam's rotation is `not-verified`"; the v1.2 formula, which let an unjudged r_rot ≤ tol_rot count, is superseded. A poorly conditioned rotation residual is not evidence of closure |
| E3 | §8 step 5 `duplicate-seam` | Step 5 begins with one check over the whole seam list: if any seam id occurs more than once, the error is `duplicate-seam` naming the smallest such id, before any per-seam check, whatever the input order. (v1.2's seam-major order made the outcome depend on which copy came first.) |
| E4 | §8 `compose_o1` order | Two plan `angles` entries with the same sheet and stable crease id are `malformed-input` at the plan step, the first step of `compose_o1`, as in `assemble` |
| E5 | §3.4, §8 | `sheet_boundary` and `remap_boundary` validate their sheet arguments. A value is accepted only if its `outline`, in any rotation and orientation that `make_sheet` accepts, passes O2 `make_sheet` (it is then canonicalised as O2 does), and every crease endpoint is a rational point on that outline's boundary, given in lowest terms. Otherwise the result is `malformed-input`, never an exception. `not-a-refinement` is checked after both arguments are valid |
| E6 | §7.1, §8 `compose_o1` order | A `dihedral_override` key that names no generated seam is `unknown-seam`, checked right after the plan's `unknown-sheet`. Seam ids depend only on the O1 result and `caps`, not on creases, so the check needs no O2 insertion |

**Tests added with v1.3** (by the test author, before the implementation revision): one control each for E1–E6, and the seven distinguishing inputs the reviewer gave for its surviving mutants. These are the S-2 pairing on two 3 × 1 rectangles split at x = 1, step 4 before step 5, the compose plan's g = 10⁹ + 1 with an empty source (`malformed-input`), the unjudged rotation of a large corner, the face ring order of a diagonal crease, and the plan defaults (H2′ with `{}`: 4 sheets, 4 seams).

**Recorded, not a contract change:** the commit message of `993e8fa` quotes the timing of a first evidence run (626 ms at 64 stations, exponent 1.10). The committed `m3-evidence.json` is from the second run, after the g = 0 fix of the round-off metric: 307.59 ms and exponent 0.987. The committed file is authoritative; the README gives the measured ranges.

**Re-review of the errata (the contract reviewer).** **NO**, with all six errata sound. The required change: the claim "every existing test keeps its expected outcome" was false, because `check_against_oracle` compares measured dihedrals numerically on the seven open seams, and the oracle still applied the v1.2 verdict formula. Fixed above: the sentence; and the oracle and helper are updated in the test commit that follows (E1: `null` and `false` on non-closed seams, compared by equality; E2: closing seams require a judged rotation). Recommended wording for E5 (any outline rotation or orientation, canonicalised as O2 does): applied. The reviewer confirmed that E3 still names `s23` on the existing duplicate-seam control, that E5 rejects no existing call, and that E6 needs no O2 insertion.

**Editorial correction (no normative change), found by the test author while writing the v1.3 tests:** the E1 note lists seven open seams; H6 (b)'s closing seam is an eighth, and its test changes in the same way (`null` measured dihedrals).
