# M3: seam and composition contract (contract v1.0, draft for independent review)

- Status: **M3 contract v1.0, DRAFT for the independent mathematical review.** Not frozen. No executable M3 test, oracle or implementation exists. Authorized by owner decisions D-11 (the D-8 seams as laboratory research), D-12 (parallel sections only; no tilted chains) and D-13 (M3 in the isolated laboratory, freeze-first TDD, independent oracles), recorded in [decision packet](../../review/art-1-raven-decision-packet.md) §0.5. It is research, not a production API, and it resolves none of Q1, Q2 or Q4 (D-11). It changes no package, app, experiment, Foldon contract, gate or open question.
- Sources it narrows and supersedes for M3: [\`d8-modular-seams.md\`](d8-modular-seams.md) (design note, not edited; its deficiencies are resolved in §3 to §6 below and listed in §13), O1 v1.1 ([\`m0-o1-contract.md\`](m0-o1-contract.md), frozen), O2 v1.1 ([\`m2-o2-contract.md\`](m2-o2-contract.md), frozen). Those contracts and their modules \`o1.py\` and \`o2.py\` are **used unchanged**; nothing here widens their domains. O1 v2.2 (tilted planes) is **not** used (D-12).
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
| Tilted section planes, chains of tilted bands (O1 v2.2) | rejected by O1 v1.1 as \`unsupported-plane\` (reported as \`operator-rejected\`, §8) | D-12; CE1 and CE2 of O1 v2.2 |
| A face with no exact integer chart (§2.3), for example the equilateral faces of v1.1 F1 | rejected \`chart-not-exact\`; never rounded or triangulated | §2.1–§2.3 |
| O1 cut-open nets used as sheets | never used | float, generally non-convex (§2.2) |
| Caps and wedges of O1 (a point or segment station) | rejected \`unsupported-topology\` | interior vertices with defect (O1 v1.1 §3.3 item 6); not a set of face sheets of this kind |
| Seams whose two sides are subdivided differently | rejected \`count-mismatch\` or \`length-mismatch\` | reconciliation of subdivisions is advanced seam topology (D-9, M4) |
| An interval in two seams, or a T-junction of three sheets along one interval | rejected \`boundary-reused\` | non-manifold edge; advanced seam topology (D-9) |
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

The face is **admissible** if |N|² and |n|² are both perfect squares **and** every chart coordinate of every vertex of the face is an integer (in quanta). Otherwise the composition is rejected with \`chart-not-exact\`. Admissibility is a sufficient condition for exact representation, not a necessary one: another rational chart may exist when |n| is irrational (deferred, §14).

For an **end cap** (an O1 section polygon at station z): the top cap uses e₁ = x̂, e₂ = ŷ, e₃ = ẑ, o = (0, 0, z); the bottom cap uses e₁ = x̂, e₂ = −ŷ, e₃ = −ẑ, o = (0, 0, z). Both are always admissible (integer coordinates (x, y) and (x, −y)), and both fronts face outward.

**(c) Chart placement.** The rest plane of an O2 sheet is z = 0 with front +z. The chart's inverse, p = o + u e₁ + v e₂ + w e₃, is the rigid motion G = (R, o) with R = [e₁ e₂ e₃]: rational, RᵀR = I and det R = +1 exactly. It maps the sheet's rest outline onto the face, front onto outward.

**(d) Which faces are admissible in practice.** A vertical face whose direction is an axis direction has N = n, |N| = 1. A non-vertical face with axis direction n has N ∝ (h·n, c) with c = h_A(n) − h_B(n), so |N| is an integer exactly when (h, c), divided by their gcd, is a Pythagorean pair, for example h = 4, c = 3 (slant 5). Fixtures H1–H7 use only such faces.

## 3. Stable boundary identity (D-11 (a))

### 3.1 The ordinal id of D-8 is not stable (counterexample)

D-8 §2 names a boundary segment \`(sheet id, k, j)\`: outline edge k and the j-th sub-segment along it. Take the square sheet (0,0), (6,0), (6,6), (0,6) L and its bottom edge k = 0 from (0, 0) to (6, 0).
- Insert the crease x = 4 (from (4, 0) to (4, 6)). The bottom edge has sub-segments j = 0: [(0,0), (4,0)] and j = 1: [(4,0), (6,0)].
- Then insert the crease x = 2 into the face that contains it. Now j = 0: [(0,0), (2,0)], j = 1: [(2,0), (4,0)], j = 2: [(4,0), (6,0)].
- A seam that referred to \`(S, 0, 1)\` = [(4,0), (6,0)] now silently refers to [(2,0), (4,0)], a different segment, and the unchanged segment [(4,0), (6,0)] has a new id \`(S, 0, 2)\`. D-8's claim "stable under later insertions, apart from appending sub-segments" is false whenever a new endpoint falls before an existing one on the same edge. ∎

### 3.2 Identity of sheets, edges, intervals, creases and faces

| Object | Identity (stable) | Derived, not identity |
|---|---|---|
| **Sheet** | \`uid\`: a declared string, unique in the assembly, immutable for the sheet's whole life | its content digest (\`o2.digest\`), which changes at every insertion; the sheet value itself |
| **Parent edge** | \`(uid, start, end)\`: the two **integer** outline vertices of the edge, in the sheet's counter-clockwise order seen from the front | its ordinal position in the outline ring |
| **Boundary interval** | \`(uid, start, end, t₀, t₁)\`: the parent edge and the exact rational parameters 0 ≤ t₀ < t₁ ≤ 1 of its endpoints, \`point(t) = start + t·(end − start)\`, in lowest terms | its ordinal j along the edge, its position in a list |
| **Crease** | \`(uid, P₀, P₁)\`: the exact rational endpoints in the sheet's rest coordinates, sorted as O2 sorts points | the O2 crease id (the id of the face it split), which depends on insertion order (O2 E5) |
| **Face** | none: a face is identified by its canonical ring in rest coordinates | the O2 face id and lineage, which are provenance |
| **Seam** | its declared \`id\` string, unique in the assembly | its canonical side order (§4.2) |

The JSON form of a boundary interval id is \`{"sheet": uid, "edge": [[x₀, y₀], [x₁, y₁]], "t": [[n₀, d₀], [n₁, d₁]]}\`, with integer coordinates in quanta and rationals \`[num, den]\` in lowest terms, den > 0. Interval ids sort by sheet (code point), then edge start (x, then y), then edge end, then t₀.

### 3.3 Results on boundary intervals

**I1 (breakpoints).** The current breakpoints of a sheet's boundary are exactly the outline vertices and the crease endpoints. Every boundary interval is the segment between two consecutive breakpoints along one outline edge.
*Proof.* By O2 E3, every face vertex lies on ∂S and is an outline vertex or a chord endpoint. Conversely every crease endpoint is a vertex of the faces it separates. A face edge along ∂S has no breakpoint in its relative interior, since a crease endpoint there would be a vertex of that face. ∎

**I2 (persistence and no reuse).** O2 never removes a crease (insertions only), so the breakpoint set only grows. An interval id that has been split (some breakpoint now lies strictly inside it) can never be current again. **An id is therefore never reused for different geometry.** ∎

**I3 (order and reindexing).** The current intervals, and hence their ids, depend only on the outline (as a point set) and the set of crease endpoints. They do not depend on insertion order (O2 E5 gives the same creases in any order of commuting chords), on the cyclic rotation or orientation of the outline input (O2 canonicalises the ring), on O2 face or crease ids, or on the pose. ∎

**I4 (lineage is derived).** If a sheet S' is obtained from S by O2 insertions, every interval of S is the exact union of the intervals of S' between its two endpoints, in order. So the lineage of an interval is computable from S' alone. An id is **stale** in S' if both its endpoints are breakpoints of S' but at least one breakpoint of S' lies strictly between them; it is **invalid** if an endpoint is not a breakpoint of S' or if t₀ ≥ t₁. **M3 never promises that the id of a split interval survives the split**: it reports the children instead.

### 3.4 Functions

- \`sheet_boundary(uid, sheet)\` returns the current intervals of one O2 sheet in boundary order: counter-clockwise from the front, starting at the lexicographically smallest outline vertex (O2's canonical ring), edge by edge, by increasing t.
- \`remap_boundary(uid, old_sheet, new_sheet)\` returns \`{"kept": [ids], "split": [{"id": old id, "children": [new ids in order]}]}\`, or \`not-a-refinement\` if the two sheets have different outlines, or if a breakpoint of the old sheet is not a breakpoint of the new one.
- An assembly that references a stale id fails with \`stale-boundary-id\` and the id's children in \`detail\`; an invalid id fails with \`invalid-boundary-id\`.

## 4. Seams (D-11 (b))

### 4.1 Declaration

A seam is \`{"id", "a": {"sheet", "chain": [interval ids]}, "b": {"sheet", "chain": [interval ids]}, "dihedral": θ, "gap_tolerance_q": g, "tolerance_source": s}\`.
- Each chain lists current intervals of its sheet, **in that sheet's boundary order** (counter-clockwise seen from the sheet's front), consecutive along the boundary: the end point of each interval is the start point of the next. A chain may turn at outline corners and may wrap past the ring start. A chain may be the whole boundary loop.
- \`a.sheet = b.sheet\` is a **self-seam**; its two chains must be disjoint.
- θ: the declared seam dihedral in degrees, int or finite float, |θ| < 180 (§4.4).
- g: an integer ≥ 0 in quanta, default 0. When g > 0, \`tolerance_source\` must be a non-empty string naming its source (GEO §1.9); M3 chooses no tolerance value.

### 4.2 Pairing and canonical sides

- With chains a = (α₀, …, α_{n−1}) and b = (β₀, …, β_{n−1}), interval α_i is paired with β_{n−1−i} **traversed in reverse** (S-3, opposite traversal). Writing a's vertices as p₀, …, p_n and b's as q₀, …, q_n, vertex p_j is paired with q_{n−j}.
- Swapping a and b gives the same pairing. The **canonical** side P is the side whose first interval id is smaller (§3.2 sort); the other is Q. Every result below is stated for canonical sides and is independent of which side the input called a.
- The **anchor** of the seam is P's first interval α₀ with its partner β_{n−1}.

### 4.3 Exact conditions, in this order (§8 gives the codes)

1. Every id is a current interval of its sheet (\`invalid-boundary-id\`, \`stale-boundary-id\`).
2. Each chain is non-empty and consecutive in its sheet's boundary order (\`chain-discontinuous\`); a chain listed in reverse boundary order is \`chain-order\` (this is the mirrored-winding case: S-3 violated).
3. No interval appears twice in one chain, in both chains of a self-seam, or in two seams (\`boundary-reused\`). This makes every assembled edge border at most two faces (no non-manifold edge, no three-sheet T-junction).
4. S-1: equal counts (\`count-mismatch\`). **Differing subdivisions are rejected**, never reconciled.
5. S-2: for every pair, equal squared rest lengths, compared exactly as rationals (\`length-mismatch\`). No length tolerance exists: posing cannot change a length.
6. |θ| < 180 (\`angle-out-of-range\`).

Equal lengths are **necessary, not sufficient**: two chains with the same segment lengths can be bent differently (fixture Y4). Shape is judged in the posed assembly (§5).

### 4.4 Orientation and the signed seam dihedral

All vectors below are in one frame (a sheet's rest frame after its O2 pose, or the assembled frame).
- For a P interval traversed p → p′, let t = (p′ − p)/|p′ − p| and n_P the unit front normal (Newell) of the P face that has this interval as an edge. P's face lies on the side **w_P = n_P × t** (to the left of t seen from the front), because the boundary is counter-clockwise from the front.
- Q's paired interval is traversed q → q′ in Q's own order, with q′ paired with p and q paired with p′. Q's face lies on n_Q × (q′ − q)/|q′ − q|.
- **Seam dihedral**, by the repository fold-angle convention with P as the parent: \`θ = atan2(dot(n_P × n_Q, a), dot(n_P, n_Q))\`, where a = normalize(n_P × u_P) and u_P = w_P is the in-plane unit vector perpendicular to the hinge pointing into P. Since a = n_P × w_P = −t, **θ = atan2(−dot(n_P × n_Q, t), dot(n_P, n_Q))**.
- θ = 0 is a flat continuation (Q's face on the far side of the hinge, same front). θ > 0 is **valley** (fronts turn toward each other), θ < 0 **mountain**.
- **Independence of the side (as O2 P3).** Calling Q the parent reverses t and swaps n_P and n_Q, which leaves θ unchanged. So θ is a property of the seam, not of the side order.
- **No "same side" rule.** Two faces at a seam are not required to have aligned normals; their relation is exactly θ. A fold of θ about the hinge with consistent traversal is always orientable; a chain listed against its sheet's order (\`chain-order\`) or an improper placement (\`improper-rotation\`) is the only way to declare a mirrored seam, and both are rejected.

Worked signs (fixtures H1–H5): a convex box edge with outward fronts, θ = −90° (mountain); a frustum lateral edge, θ = −acos(9/25) = −68.8998°; a waist ring (concave), θ = +acos(7/25) = +73.7398° (valley); the coplanar ±y edges of a mixed ring, θ = 0 (flat); the same seam with sides swapped, the same θ.

## 5. Placement and closure (D-11 (c))

### 5.1 Inputs

- Each sheet has an O2 pose: crease angles (default 0) and a root face (default: the current face with the lexicographically smallest canonical ring, O2 §5 sort keys). Its posed rest-frame coordinates P_S(x) are O2's pose output (float, L).
- The **root placement**: one sheet \`root\`, an exact rational rotation R₀ (3 × 3 entries \`[num, den]\`) and an integer translation t₀ in quanta. R₀ᵀR₀ = I and det R₀ = +1 are checked **exactly**; a determinant of −1 (a reflection) is \`improper-rotation\`, as is a non-orthogonal matrix.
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
- A sheet that is not reached is \`disconnected-assembly\`.

### 5.4 Residuals

For every seam e, with G_P, G_Q the placements (G_P = G_Q for a self-seam):
- **Positional residual** r_pos(e) = max over all paired vertices of |G_P(P_P(p_j)) − G_Q(P_Q(q_{n−j}))|, over **all** n + 1 vertex pairs of the chain, not only the anchor.
- **Closure transform** of a closing seam: C_e = G_P ∘ X_e ∘ G_Q⁻¹; it is the identity exactly when the seam's declared relation holds. **Rotation residual** r_rot(e) = the rotation angle of C_e's linear part, computed as atan2(|vee(R − Rᵀ)|/2, (tr R − 1)/2) in degrees.
- **Measured dihedral** at each segment of every seam, by §4.4 in the assembled frame (reported).

**Result T1 (what a tree determines).** A tree seam satisfies its anchor exactly (up to round-off) by construction. Its other paired vertices are **not** determined by the tree and are checked (fixture Y4: r_pos = 2√2 L on a tree seam with equal lengths).

**Result T2 (cycle product).** For a closing seam e between P and Q, let the tree paths from the root be root → P through tree seams with relative transforms Y₁ … Y_a (each X or X⁻¹ by direction), and root → Q through Z₁ … Z_b. Then G_P = G_root Y₁ ⋯ Y_a and G_Q = G_root Z₁ ⋯ Z_b, so

  C_e = G_root · (Y₁ ⋯ Y_a · X_e · Z_b⁻¹ ⋯ Z₁⁻¹) · G_root⁻¹,

a conjugate of the product of the relative transforms around the fundamental cycle, traversed root → P → Q → root (with inverses on edges traversed from child to parent). Its rotation angle does not depend on G_root. For a self-seam (P = Q, a = b), C_e = G_P X_e G_P⁻¹. ∎

**Result T3 (tree independence).** If every seam closes exactly for one spanning tree, every X_e equals G_P⁻¹G_Q, so any other spanning tree derives the same placements and every seam closes again. So "all seams close" does not depend on the tree; which seam **shows** a residual when the assembly does not close does depend on it, and the fixtures fix the tree by their ids. ∎

**Result T4 (positional residual alone is not enough).** If a closing seam's chain is collinear (for example a single segment), C_e can be a rotation about that line with r_pos = 0. Fixture Y5 has r_pos = 0 and r_rot = 30°. Hence the rotation residual.

### 5.5 Tolerances and error budget

These are round-off bands, not physical tolerances; a physical gap is only the declared g.
- S = max(1, the diagonal of the axis-aligned bounding box of all assembled vertices, in L); τ = 1e-9 · S, the same scale as O1's net band and O2's pose band.
- M = max(1, the largest |coordinate| of all assembled vertices, in L).
- **Positional tolerance** of seam e: tol_pos(e) = g·1e-6 + (d(P) + d(Q) + 2)·τ. The depth factor bounds the growth of round-off along the tree path (accumulated propagation); it is far above the measured float error and is stated, not tuned.
- **Rotation tolerance** of a closing seam: tol_rot(e) = (d(P) + d(Q) + 2)·1e-7°, plus, when g > 0, 2·asin(min(1, g·1e-6/(2ℓ))) in degrees, where ℓ is the anchor length in L (the rotation a gap g allows at the anchor's far end).
- The rotation residual is **judged** only when ℓ ≥ 1e-3·M (as O2 §4.4 judges angles only on well-conditioned faces); otherwise it is reported and the seam's rotation is \`not-verified\`.
- **Seam verdict:** \`closed\` if r_pos ≤ tol_pos and (the seam is a tree seam, or r_rot ≤ tol_rot); \`open\` if r_pos > tol_pos or (judged and r_rot > tol_rot); otherwise \`not-verified\`. **Assembly verdict** \`closure\`: \`closed\` if every seam is closed, \`open\` if any is open, else \`not-verified\`.
- Exact quantities (identities, lengths, counts, orientation, the tree, vertex classes, χ, digests) have no tolerance.

### 5.6 No solver

M3 derives placements from declared data and measures residuals. It never searches for angles, placements or dihedrals that would close a cycle, and it never adjusts an input to reduce a residual.

### 5.7 What a closed assembly does not show

A \`closed\` verdict is a **static** check of one declared target pose. It does not show that a collision-free folding path reaches that pose, that the sheets do not intersect away from their seams, that a physical seam can be closed, or anything about material thickness, contact, rigidity of the assembly, structural support or bond behaviour (ADR 0019 stays Proposed). **NOT VERIFIED.**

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
- **Result M1 (manifold vertices).** At a class, link two face corners when they share a crease or a paired interval. Each corner has two sides; a crease side links to exactly one corner of the same sheet, a seamed side to exactly one corner across the seam (by \`boundary-reused\`), a free side to none. So each corner has degree ≤ 2. Each pairing p_j ~ q_{n−j} comes with a link between the corners at the paired interval's ends, and the corners of one sheet at one point are linked by creases (a fan). So each class's corner graph is connected, hence a path (boundary class) or a cycle (interior class): **every vertex of an assembly that passes §4.3 is a manifold vertex.** ∎
- **Euler characteristic** χ = V − E + F, with V the number of classes, E = (number of creases) + (number of paired interval pairs) + (number of free intervals), F the number of current faces over all sheets. Each face edge along a sheet boundary is exactly one interval (I1), so E counts each assembled edge once.
- **Orientability** holds by construction (S-3: each paired edge is traversed once in each direction).
- A closed assembly of genus 0 has χ = 2, and the angle defects of its interior classes sum to 720° (Descartes), which fixtures H1 and H2 check.

### 6.3 Dissolvability: necessary, not sufficient

- **Local condition (necessary).** A seam could be replaced by a flat join inside one sheet only if (i) its measured dihedral is 0 within the angle band at every segment, and (ii) every class at its vertices that is interior has total 360° within 1e-9° (O1's flatness band). M3 reports this as \`locally_dissolvable\` per seam.
- **Not sufficient.** Fixture Y6 (a flat square frame of four trapezoids) has θ = 0 on all four seams and no interior class, so every seam is locally dissolvable; but welding all four gives an annulus (χ = 0), which is not an O2 sheet (O2 sheets are discs, and holes are D-9), and welding three gives a non-convex outline, which O2 rejects. Fixture H5's coplanar ±y ring seams have θ = 0 but interior classes with total 286.2602°, so they are not even locally dissolvable (D-8 CX3). Global dissolvability needs, in addition, that the welded union is a valid O2 sheet (one strictly convex integer outline whose creases form a tree), which M3 does not decide.
- **M3 never welds.** The only removal of an edge is the O1 on-path dissolution of §7.3, which an exact theorem allows.

## 7. Composition of O1 v1.1 and O2 v1.1 (D-12, D-13)

### 7.1 Function

\`compose_o1(stations, plan)\` → \`{"ok": true, "assembly_input", "provenance", "assembly", "report"}\` or an error. It is atomic: on any error nothing else is returned, and its inputs are never modified.
- \`stations\`: an O1 v1.1 chain input (a list of 2 to 64 sections, §2 of O1 v1.1). Two stations give one band.
- \`plan\`: \`{"caps": "none" | "both", "creases": [{"sheet", "face", "p", "q", "assignment"}], "angles": [{"sheet", "endpoints", "angle"}], "dihedral_override": {seam id: θ}, "gap_tolerance_q": g, "tolerance_source": s}\`. Creases are O2 insertions in chart coordinates, applied in list order (\`face\` is an O2 face id of that sheet at that moment). Angles address creases by their stable id (§3.2). The overrides exist only to state negative and inconsistent fixtures.

### 7.2 Steps

1. Run O1 v1.1 \`chain\` (or \`section_transition\` for two stations), unchanged. Any O1 error is \`operator-rejected\` with the O1 code. A normal other than [0, 0, 1] is O1's \`unsupported-plane\`: **tilted sections and tilted chains are rejected (D-12)**.
2. Every station must be a polygon (≥ 3 vertices); otherwise \`unsupported-topology\`.
3. Dissolve on-path rings (§7.3) and take the faces of the remaining bands from O1 v1.1 \`section_transition\` between consecutive remaining stations.
4. Build one O2 sheet per lateral face, and one per end cap if \`caps = "both"\`, through the M3 chart (§2.3). The outline is the chart image of the face's vertices. A face that is not admissible is \`chart-not-exact\` (the first by uid order). Sheet uids: \`band:{z_lo}:{z_hi}:{n_x}:{n_y}\` (station heights in quanta, primitive direction) and \`cap:{z}\`.
5. Apply the plan's creases with O2 \`insert_crease\`, then O2 \`pose\` with the plan's angles and the default root face. Any O2 error is \`operator-rejected\` with the O2 code.
6. Generate the seams from O1's adjacency, after the creases, from the **current** intervals:
   - **lateral**: faces k and k + 1 of one band (cyclically) share the lateral edge \`lateral_edges[k]\`;
   - **ring**: at a non-dissolved interior station K, for each edge of K with outward normal n, the face of direction n below and the face of direction n above;
   - **cap**: for each edge of an end section, the cap and the face of the adjacent band whose support set on that section is that edge.
   Each seam's chains are the current intervals of the two sheets along the shared 3D segment, in each sheet's boundary order. Seam ids: \`{kind}:{uid_P}|{uid_Q}\`, with P the smaller uid. If the two sides are subdivided differently (a crease ends inside a seamed edge on one side only), the composition fails with \`count-mismatch\` or \`length-mismatch\` (§4.3): matching subdivisions must be inserted on both sides (fixture H7).
7. Declared dihedral of each seam: §4.4 evaluated on the O1 geometry (unit normals e₃ of the two charts and the 3D edge), unless overridden.
8. Root: the smallest uid, with the placement of its chart (§2.3 (c)): exact rational R₀ and integer t₀ = o.
9. Run \`assemble\` (§5, §6) on the result.

### 7.3 Exact dissolution of on-path rings

**Lemma R (runs of on-path rings).** Let stations A₀, …, A_k (polygons at z₀ < … < z_k) be such that every interior A_i is on the path of its neighbours (O1 v1.1 §3.5 \`on_path\`). Then every A_i = (1 − σ_i)A₀ ⊕ σ_i A_k with σ_i = (z_i − z₀)/(z_k − z₀), and O1(A₀, A₁) ∪ … ∪ O1(A_{k−1}, A_k) = O1(A₀, A_k).
*Proof.* \`on_path\` at A_i means h_{A_i} = (1 − s_i)h_{A_{i−1}} + s_i h_{A_{i+1}} for every direction, with s_i = (z_i − z_{i−1})/(z_{i+1} − z_{i−1}), because support functions add under ⊕ and scale with positive factors. So for each direction n the points (z_i, h_{A_i}(n)) are each on the segment of their neighbours, hence all collinear, and h_{A_i}(n) is the linear interpolation between the ends. A convex body is determined by its support function, so A_i = (1 − σ_i)A₀ ⊕ σ_i A_k. The union statement follows by applying O1 v1.1 §3.3 item 3 (refinement) k − 1 times. ∎

So a ring that O1 classifies \`tessellation-ring\` is removed, and each maximal run of bands joined by such rings is replaced by the single band between its end stations. Its edges were tessellation edges (dihedral 0, vertices at 360°); they do not exist in the assembly. \`seam-ring\` and \`mixed-ring\` stations stay, and their ring edges become ring seams. A **mixed-ring** edge that O1 calls \`dissolvable\` (coplanar) is still a **seam** in M3 (no welding, §6.3).

### 7.4 What the composition promises

- **Geometry is preserved exactly.** With every crease angle 0 and no override, the assembled rest geometry is exactly the O1 band geometry: each sheet's chart placement maps its outline onto its O1 face (rational identity), and the derived placements reproduce those positions within the bands of §5.5, with closure \`closed\`.
- **O2 preserves its own invariants inside each sheet** (lengths, areas exactly, the crease tree, assignments), and the stable ids of §3.
- **Provenance**: for each sheet, the O1 band (station heights and digest) and face direction it came from; for each dissolved ring, its station; the O2 sheet digests before and after the creases.
- It is a **limited exact special case**: faces with exact integer charts only (§2.3), parallel planes only, closed bands only.

## 8. Error codes and precedence (total)

\`assemble\`, in this order (the first failing check wins; within a step, sheets by uid and seams by id, and within a seam side a before b, then chain order):
1. \`malformed-input\`: types, keys, nesting, \`bool\` where a number is required, a float where an integer is required, NaN or ±∞, a non-string id, an empty \`tolerance_source\` with g > 0.
2. \`out-of-bounds\`: more than 256 sheets; more than 1024 seams; a chain longer than 1024 intervals; g > 10⁹; root translation |t| > 10⁹ q per coordinate; a rational entry of R₀ with |num| or den > 10⁹.
3. \`duplicate-sheet\` (two sheets with one uid); then per sheet, \`operator-rejected\` (O2 \`make_sheet\`, then each insertion in order, then \`pose\`).
4. \`unknown-sheet\` (the root), then \`improper-rotation\`.
5. Per seam: \`duplicate-seam\` → \`unknown-sheet\` → \`invalid-boundary-id\` / \`stale-boundary-id\` (by chain position) → \`chain-discontinuous\` → \`chain-order\` → \`boundary-reused\` → \`count-mismatch\` → \`length-mismatch\` → \`angle-out-of-range\`. (\`boundary-reused\` across two seams is reported on the later seam id.)
6. \`disconnected-assembly\`.

\`compose_o1\`: \`malformed-input\` (plan) → O1 \`operator-rejected\` (any O1 code, including \`unsupported-plane\` and \`malformed-input\` of a station) → \`unsupported-topology\` → \`chart-not-exact\` → \`unknown-sheet\` (a plan entry that names no sheet) → then \`assemble\`'s order.

Every error is \`{"ok": false, "error": {"code", "detail"}}\`; \`operator-rejected\` adds \`"operator": "o1" | "o2"\` and \`"cause"\`: the operator's code. No exception is raised for an expected failure. \`detail\` is informative only.

## 9. Output, canonical form and determinism

- \`assemble\` returns \`{"ok": true, "assembly": exact, "report": float}\`.
- **Exact part** \`assembly\`: \`version\` (\`"m3-contract-v1"\`); \`sheets\` sorted by uid, each \`{"uid", "sheet": the O2 sheet value, "digest": o2 digest, "intervals": [ids in boundary order]}\`; \`seams\` sorted by id, each with canonical sides P, Q, their chains, kind (\`tree\` or \`closing\`), the anchor; \`root\` \`{"sheet", "rotation", "translation"}\`; \`tree\` (the BFS order of sheets with depths); \`classes\` (vertex classes, each a sorted list of member points, with \`interior\`); \`edges\` (counts of creases, seam pairs and free intervals); \`chi\`.
- **Float part** \`report\`: placements, per-seam r_pos, r_rot, tolerances, measured dihedrals per segment, \`locally_dissolvable\`, verdicts; per-class totals; \`closure\`; S, τ, M.
- **Canonical JSON** as O1 v1.1 §4.2: \`json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)\`. **digest** = SHA-256 (lower-case hex) of the canonical JSON of the exact part. Floats never enter the digest.
- **Allowed input permutations**, which must give a byte-identical exact part and the same verdicts: the order of sheets and of seams in the input; swapping the a and b sides of any seam; the cyclic rotation and orientation of a synthetic sheet's outline; the insertion order of commuting creases (O2 E5) with their recipes. Float values may differ in the last bits under these permutations; verdicts may not.
- **Determinism tests**: the permutations above; \`PYTHONHASHSEED\` 0 and 12345 give the same digest.
- **Cross-engine (P3D-6)**: exact outputs only, and only if a second implementation is actually compared; floats are never claimed across engines or platforms.

## 10. Units, bounds and arithmetic

- Integers in quanta (1 q = 1e-6 L), as O1 and O2. Chart coordinates are integers by admissibility. R₀ entries are rationals; the chart rotations have denominators |N|·|n| ≤ (√3·4·10⁹)·(√2·2·10⁹) < 2⁶⁴ by the O1 bounds.
- Interval parameters t are rationals with denominators that divide the O2 chord denominators (O2 §2: |den| ≤ 8·10¹⁸).
- Squared lengths compared as exact rationals.
- Float: positions in L (float64), angles in degrees, \`math.atan2\` only (never \`acos\`).

## 11. Fixtures and frozen expected results

Coordinates in L; the fixture file stores them × 10⁶ as integers. "Closed" means \`closure = "closed"\` with every seam closed; residuals of closed fixtures are within their tolerances. Angles ≈ to 1e-4°.

### 11.1 Synthetic assemblies (\`assemble\`)

| ID | Input | Expected (closed forms) |
|---|---|---|
| Y1 identity | sheet \`S\` = square (0,0), (6,0), (6,6), (0,6); insert x = 4, then x = 2 into the face containing it | the §3.1 counterexample. Before the second insertion the bottom edge's intervals are t = [0, 2/3], [2/3, 1]; after, [0, 1/3], [1/3, 2/3], [2/3, 1]. \`remap_boundary\`: [2/3, 1] **kept** with the same id; [0, 2/3] **split** into [0, 1/3], [1/3, 2/3]. A seam that references [0, 2/3] on the new sheet is \`stale-boundary-id\` with those two children. The same two creases inserted in the other order give the same interval ids (I3) |
| Y2 cube corner | sheets \`T1\`, \`T2\`, \`T3\`, each the triangle (0,0), (1,0), (0,1). Seams \`s12\`: T1's edge (0,0)→(1,0) with T2's edge (0,1)→(0,0); \`s23\`: T2's (0,0)→(1,0) with T3's (0,1)→(0,0); \`s31\`: T3's (0,0)→(1,0) with T1's (0,1)→(0,0). Root T1, R₀ = I, t₀ = 0 | (a) all θ = −90°: **closed**; one interior class (the apex) with total 270°, three boundary classes; χ = 4 − 6 + 3 = 1. (b) all θ = +90°: **closed** (the mirror corner, fronts inward). (c) all θ = 0: **open**; the closing seam has r_pos = √2 L = 1.414214 L and r_rot = 90° |
| Y3 tube (self-seam) | sheet \`R\` = rectangle (0,0), (8,0), (8,1), (0,1); creases x = 2, 4, 6 (mountain); self-seam of the edge (8,0)→(8,1) with the edge (0,1)→(0,0), θ = −90° | (a) crease angles −90°, −90°, −90°: **closed**; the posed faces are congruent to the four lateral faces of v1.1 F2 (rectangles 2 × 1 L); χ = 8 − 12 + 4 = 0. (b) −90°, −90°, −80°: **open**, r_pos = 4 sin 5° L = 0.348623 L, r_rot = 10° |
| Y4 bent vs straight | sheet \`P\` = square (0,0), (2,0), (2,2), (0,2), chain (2,0)→(2,2)→(0,2) (two intervals, a 90° turn). Sheet \`Q\` = rectangle (0,0), (4,0), (4,1), (0,1) with crease x = 2 (θ = 0), chain (0,0)→(2,0)→(4,0). One seam, θ = 0, root P | lengths 2 = 2 and 2 = 2 (S-2 holds exactly); the seam is a **tree** seam; **open** with r_pos = 2√2 L = 2.828427 L. With Q's chain replaced by a chain bent the same way (Q = square, chain (0,2)→(0,0)→(2,0)): **closed**. Gap boundary: with g = 2828428 q the bent-vs-straight seam is **closed**; with g = 2828427 q it is **open** |
| Y5 hinge | Y2 (a), but the closing seam's declared θ is −60° | **open** with r_pos ≤ tol_pos (≈ 0) and r_rot = 30°: the positional residual alone would have passed (T4) |
| Y6 frame | four sheets, the trapezoids of the square frame between (±3, ±3) and (±1, ±1): bottom (−3,−3), (3,−3), (1,−1), (−1,−1), and its quarter turns. Four seams along the diagonal edges, θ = 0 | **closed**; every seam \`locally_dissolvable\`; no interior class; χ = 8 − 12 + 4 = 0 (an annulus): not globally dissolvable into one O2 sheet (§6.3) |
| Y7 mirrors | (a) Y2 (a) with R₀ = diag(1, 1, −1); (b) Y2 (a) with T2's chain of \`s12\` listed against T2's boundary order; (c) Y2 (a) with every θ = +90° on two seams and −90° on one | (a) \`improper-rotation\`; (b) \`chain-order\`; (c) **open** |
| Y8 reuse and chains | (a) Y2 (a) plus a fourth seam that reuses T1's interval (0,0)→(1,0); (b) a self-seam of \`R\` whose two chains share an interval; (c) a chain with the same interval twice; (d) a chain that skips an interval; (e) an interval id with t₀ = t₁; (f) an interval id with an endpoint that is not a breakpoint | (a)–(c) \`boundary-reused\`; (d) \`chain-discontinuous\`; (e), (f) \`invalid-boundary-id\` |
| Y9 counts | a seam of one interval of length 2 with two intervals of lengths 1 and 1; a seam of lengths (2) against (2 + 1 q) | \`count-mismatch\`; \`length-mismatch\` |

### 11.2 Compositions (\`compose_o1\`)

| ID | Input | Expected (closed forms) |
|---|---|---|
| H1 box | stations: square (±1, ±1) at z = 0 and z = 1; caps both | 6 sheets, 12 seams (4 lateral, 8 cap), every θ = −90°; **closed**; 8 interior classes, total 270° each (defect 90°, sum 720°); χ = 2 |
| H2 frustum | square (±6, ±6) at z = 0, square (±3, ±3) at z = 4; caps both. Without caps as H2′ | every lateral chart is the trapezoid (0,0), (12,0), (9,5), (3,5). Lateral θ = −acos(9/25) = −68.8998°; bottom cap θ = −acos(−3/5) = −126.8699°; top cap θ = −acos(3/5) = −53.1301°. **Closed**; totals 2·atan2(5, 3) + 90° = 208.0725° at A and 2·(180° − atan2(5, 3)) + 90° = 331.9275° at B; defects sum to 720°; χ = 2. H2′: 4 sheets, 4 seams, **closed**, χ = 0 |
| H3 waist (off-path) | (±6, ±6) at z = 0, (±3, ±3) at z = 4, (±6, ±6) at z = 8; no caps | O1: \`seam-ring\`. 8 sheets, 12 seams (8 lateral, 4 ring); ring θ = +acos(7/25) = +73.7398° (valley); lateral θ = −68.8998°; **closed**; the 4 K classes are interior, total 4·(180° − atan2(5, 3)) = 483.8550° (O1 reports the same 483.855°); χ = 0 |
| H4 on-path | (±12, ±12) at z = 0, (±9, ±9) at z = 4, (±6, ±6) at z = 8; no caps. Also with creases along the dissolved ring line v = 5 in every face (θ = 0) | O1: \`tessellation-ring\`, dissolved (Lemma R). The exact part equals that of the single band (±12) z = 0 → (±6) z = 8 (charts: trapezoid (0,0), (24,0), (18,10), (6,10)), except the provenance, which records the dissolved station. With the creases: each sheet has one crease from (3, 5) to (21, 5) (a **crease**, kept at θ = 0, not dissolved), the lateral seams become two-interval chains on both sides, **closed** |
| H5 mixed ring | (±2, ±1) at z = 0, (±5, ±1) at z = 4, (±2, ±1) at z = 8; no caps | O1: \`mixed-ring\` (±y edges \`dissolvable\`, ±x \`seam-dihedral\`). ±x charts: rectangles 2 × 5; ±y charts: trapezoids. Ring θ: ±y 0 (flat), ±x −acos(7/25) = −73.7398° (mountain, a bulge). **Closed**; the K classes are interior with total 2·acos(3/5) + 180° = 286.2602° ≠ 360°, so the flat ±y ring seams are **not** locally dissolvable; χ = 0 |
| H6 crease in a face | H2′ with a crease in the +x face sheet from (6, 0) to (6, 5) (chart), valley | (a) θ = 0: **closed**; the crease is kept; areas 22.5 + 22.5 = 45 L² exactly; lengths preserved. (b) θ = +20°: **open**; on the closing seam r_pos = 12 sin 10° L = 2.083778 L and r_rot = 20°, whichever lateral seam closes the cycle (the trapezoid is symmetric about the crease) |
| H7 segmentation | H1 with a crease in the bottom cap along x = 0, chart points (0, −1) and (0, 1) (the bottom cap chart is (x, −y)); then additionally the 3D line x = 0 in the +y wall (chart (u, v) = (1 − x, z): points (1, 0), (1, 1)), in the −y wall (chart (x + 1, z): points (1, 0), (1, 1)) and in the top cap (chart (x, y): points (0, −1), (0, 1)), all valley at θ = 0 | first: \`count-mismatch\` on a bottom cap seam; second: **closed**, with the four affected cap seams and the wall seams as two-interval chains (matched segmentation) |
| H8 rejections | (a) v1.1 F1 (square → diamond); (b) (±6, ±6) at z = 0 → (±3, ±3) at z = 3 (N ∝ (1, 0, 1), |N|² = 2); (c) a station with \`normal\` [0, 1, 1]; (d) a point station; (e) a crease plan entry naming an unknown sheet; (f) a crease that O2 rejects (a line missing the face) | (a), (b) \`chart-not-exact\`; (c) \`operator-rejected\` (o1, \`unsupported-plane\`); (d) \`unsupported-topology\`; (e) \`unknown-sheet\`; (f) \`operator-rejected\` (o2, \`line-misses-panel\`) |

## 12. Tests, oracles and properties (frozen before tests are written)

### 12.1 Mandatory tests

Every fixture of §11 and every negative control below is a test, through the public functions only (\`sheet_boundary\`, \`remap_boundary\`, \`assemble\`, \`compose_o1\`, \`canonical_json\`, \`digest\`). No mocks, spies or sleeps; seeded generators (\`random.Random(seed)\`); expected values from the fixture file and the oracles, never from \`m3.py\`.

| ID | Property | Cases |
|---|---|---|
| P1 | identity stability: after random O2 insertions, every interval id of the previous sheet is either kept or split exactly into its \`remap_boundary\` children (oracle BI), and ids not touched by the new crease are byte-identical | seed 20261201: 100 sheets (outlines as O2 Q1), 8 insertions each |
| P2 | permutation invariance (§9): sheets, seams, side swap, outline rotation and orientation, commuting insertion orders | Y2, Y3, Y6, H2, H3, H7, and 50 random permutations from seed 20261202 |
| P3 | \`PYTHONHASHSEED\` 0 and 12345: same digest | all fixtures |
| P4 | rigid invariance: replacing R₀, t₀ by another exact proper rotation (a signed permutation, det +1) and integer translation leaves every verdict, r_pos within tol_pos and r_rot within tol_rot | all closed fixtures, the 23 non-identity signed-permutation rotations |
| P5 | O1 reproduction: for H1–H5 with zero crease angles, every assembled vertex equals its O1 3D vertex within (d + 1)·τ (oracle OP) | H1–H5 |
| P6 | atomicity: every negative control returns exactly its code and nothing else; the canonical JSON of the input is unchanged after every call | all controls |
| P7 | random seams: seeded random corruptions of valid fixtures (an id's t perturbed, a chain reversed, an interval duplicated or dropped, a length changed by 1 q) return the code the oracle classifies | seed 20261203: 300 cases |

### 12.2 Oracles (in \`oracles_m3.py\`, which must not import \`m3.py\`, \`o1.py\`, \`o1v2.py\` or \`o2.py\`; a test checks that)

| Oracle | Algorithm (different from the implementation) | Exactness |
|---|---|---|
| BI: boundary intervals | from the fixture's crease endpoints and outline only: for each outline edge, the exact parameters of every endpoint that lies on it (a point-on-segment test), sorted | exact |
| CH: chart | for a face: every pairwise squared distance of the chart outline equals the 3D one, and the chart's signed area has the sign of the 3D Newell normal against N | exact |
| QP: placement | quaternion composition along a BFS rebuilt from the seam list, with the anchor frames of §5.2 recomputed from the posed outlines and the O2 fold convention | float |
| RES: residuals | r_pos from QP placements; r_rot from the quaternion of C_e: 2·atan2(|v|, |w|) | float |
| TOP: topology | vertex classes by union-find on paired points; χ; corner-graph path/cycle check (M1) | exact |
| ANG: totals and dihedrals | totals from face rings; dihedrals by the convention from Newell normals | float |
| OP: O1 reproduction | the O1 3D vertices from the independent hull oracle H of \`oracles.py\` (which does not import \`o1.py\`) | exact (compared within bands after placement) |

### 12.3 Negative controls

Every code of §8 has at least one control with exactly one cause, and the precedence pairs below: (i) an out-of-bounds g **and** an unknown sheet → \`out-of-bounds\`; (ii) a stale id **and** a count mismatch on the same seam → \`stale-boundary-id\`; (iii) \`chain-order\` **and** \`length-mismatch\` → \`chain-order\`; (iv) two seams reusing an interval and a later \`length-mismatch\` on a third seam → \`boundary-reused\` if its seam id is smaller, else the length error; (v) a tilted station **and** a non-admissible face → \`operator-rejected\`.

### 12.4 Fault controls and measurements (after green)

- **Targeted fault controls** (by the independent final reviewer): at least 30 mutants of \`m3.py\` covering the anchor sign, the axis direction, tree vs closing classification, the depth factor, the side canonicalisation, reverse pairing, the stale/invalid split, \`boundary-reused\` scope, length comparison, dissolution, chart orientation and the error order. Every surviving mutant is reported with a reason; none is hidden.
- **Coverage**: line coverage of \`m3.py\` by the suite with the standard-library \`trace\` module, reported as measured.
- **Measured, not budgeted**: the worst r_pos/τ over all closed fixtures; time of \`compose_o1\` and \`assemble\` against the number of seam segments (a zigzag waist chain of 2…64 stations and a tube of 4…64 creases), with the interpreter and machine named. No performance claim.

## 13. Resolution of the D-8 deficiencies (what changed from the design note)

| D-8 text | Deficiency | M3 resolution |
|---|---|---|
| §2 canonical id \`(sheet, k, j)\`, "stable … apart from appending" | ordinal j shifts when an endpoint is inserted earlier on the edge (§3.1) | exact interval ids by parent edge and rational parameters; lineage and stale ids (§3) |
| §2 "sheet id … unique", digest not separated | identity vs content unclear | \`uid\` vs O2 digest (§3.2) |
| §3 S-2 "or within a declared … tolerance" | a length tolerance cannot be fixed by posing | exact lengths only; a declared gap applies only to positions (§4.3, §5.5) |
| §3 S-4 "front normals … on the same side" | ambiguous; adjacent normals need not align | the signed seam dihedral by the repository convention (§4.4) |
| §4 "two points and the front normal fix the motion" | true only with the dihedral; one segment leaves a hinge rotation | θ mandatory; X_e (§5.2); T4 |
| §4 "for a tree of seams it is 0 by construction" | only the anchor of each tree seam; other paired vertices are free | T1; r_pos over all vertex pairs |
| §4 "six scalar equations" per cycle, residual S-5 as max distance only | a collinear closing chain hides a rotation | C_e, r_rot, T2–T4 |
| §2 dissolvable "only if" dihedral 0 and 360° | stated as if sufficient | necessary only; Y6 counterexample (§6.3) |
| CX4 tetrahedral corner | not representable on integer sheets | cube corner Y2 (§5.8) |

## 14. Not verified, deferred and open

- Not verified: collision, a folding path, physical seam closure, thickness, contact, support, bond behaviour (§5.7); cross-engine float agreement; any visual reading.
- Deferred: faces with a rational chart that is not the M3 chart (|N| integer, |n| irrational); band nets as sheets; seams with differing subdivisions; three-sheet edges; holes; multi-host attachments (all M4 under D-9); tilted chains (D-12).
- Open owner questions are unchanged: Q1, Q2 and Q4 (D-11 resolves none of them for production), ADR 0019.

## 15. Versions

| Version | Commit | Change |
|---|---|---|
| v1.0 | this commit | draft for the independent review, before any M3 test or script |
