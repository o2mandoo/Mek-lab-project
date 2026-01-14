Defeature Hole Fill Troubleshooting (v0)
========================================

Scope
-----
This note records why hole filling can fail even when candidates are detected,
and how to debug it from artifacts.

Where to look
------------
- `artifacts/<job_id>/operations.json`
  - `attempts[*].op` and `attempts[*].error`
- `artifacts/<job_id>/defeature_script.py`
  - Replay inside FreeCAD GUI if needed to inspect the boolean operations.

Observed error patterns (example)
--------------------------------
From `artifacts/20260115_035408/operations.json`:
- `fuse created multiple solids` (most frequent)
- `bbox expanded beyond tolerance`
- `cylinder axis mismatch in group`

Likely causes
-------------
1) `cylinder axis mismatch in group`
   - The candidate group mixes multiple holes or slightly different axes.
   - Fix: split groups by axis direction (and optionally by axis offset).

2) `bbox expanded beyond tolerance`
   - The filler cylinder/solid extends outside the original shape.
   - Causes:
     - Height derived from neighboring faces or bbox span is too large.
     - Pad radius or depth too aggressive for local geometry.
   - Fix: compute height from local face vertices, reduce pad, relax bbox tolerance.

3) `fuse created multiple solids`
   - The boolean fuse creates separate solids instead of a single body.
   - Causes:
     - Input shape already has multiple solids or open shells.
     - Filler intersects in a way that splits topology.
   - Fix ideas:
     - Validate/repair base shape before fill (e.g., `removeSplitter`, shape check).
     - If multiple solids are expected, allow limited increase and re-merge solids.
     - Try smaller padding or alternative fill (planar inner-wire extrude).

4) Non-circular / non-planar openings
   - Cylindrical fill assumes circular holes.
   - For non-circular openings, rely on planar inner-wire fallback. If the hole
     boundary is not on a planar face or has complex loops, inner-wire extraction
     may fail.

Debug workflow
--------------
1) Inspect `operations.json` errors and the target refs.
2) Replay `defeature_script.py` in FreeCAD GUI to see which boolean fails.
3) If failures cluster:
   - Adjust grouping rules (axis split vs. radius-only).
   - Reduce pad candidates and bbox tolerance.
   - Prefer local vertex-derived height over bbox span.

