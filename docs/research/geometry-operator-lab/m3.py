"""M3 seams and O1 + O2 composition, laboratory milestone M3, per m3-seam-composition-contract.md v1.1.

RESEARCH ARTEFACT ONLY (owner decisions D-11, D-12, D-13). STUB for the red run of freeze-first TDD: it
has the six public functions and their documented return shapes, and no implementation logic. A separate
agent writes the implementation against test_m3.py, oracles_m3.py and m3-fixtures.json.

Return shapes the tests rely on (contract sections 3.4, 5.0, 7.1, 8 and 9; key names that section 9 leaves
open are fixed by test_m3.py, see its module docstring):
- sheet_boundary(uid, sheet) -> {"ok": True, "intervals": [interval id, ...]} in boundary order, or an error.
- remap_boundary(uid, old_sheet, new_sheet) -> {"ok": True, "kept": [ids], "split": [{"id", "children"}]},
  or {"ok": False, "error": {"code": "not-a-refinement", "detail"}}.
- assemble(assembly_input) -> {"ok": True, "assembly": exact part, "report": floats, "provenance": ...}
  or {"ok": False, "error": {"code", "detail"[, "operator", "cause"]}}.
- compose_o1(stations, plan) -> {"ok": True, "assembly_input", "provenance", "assembly", "report"} or an error.
- canonical_json(obj) -> json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).
- digest(assembly) -> SHA-256 (lower-case hex) of canonical_json(assembly), the exact part.
No exception is raised for an expected failure. Python 3 standard library only.
"""

_STUB = {"ok": False, "error": {"code": "not-implemented", "detail": "stub"}}


def sheet_boundary(uid, sheet):
    """The current boundary intervals of one O2 sheet, in boundary order (contract 3.4)."""
    return {"ok": False, "error": dict(_STUB["error"])}


def remap_boundary(uid, old_sheet, new_sheet):
    """Kept and split interval ids from an O2 sheet to a refinement of it (contract 3.4)."""
    return {"ok": False, "error": dict(_STUB["error"])}


def assemble(assembly_input):
    """Static assembly and closure of O2 sheets joined by seams (contract 5.0 to 6, 8, 9)."""
    return {"ok": False, "error": dict(_STUB["error"])}


def compose_o1(stations, plan):
    """The restricted exact O1 v1.1 + O2 v1.1 composition (contract 7)."""
    return {"ok": False, "error": dict(_STUB["error"])}


def canonical_json(obj):
    """Canonical JSON of contract 9 (as O1 v1.1 section 4.2)."""
    raise NotImplementedError("m3 stub")


def digest(assembly):
    """SHA-256 of the canonical JSON of the exact part of an assembly (contract 9)."""
    raise NotImplementedError("m3 stub")
