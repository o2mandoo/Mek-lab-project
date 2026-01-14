Defeaturing Pipeline Spec (v0)
===============================

Goal
----
Generate defeaturing datasets from STEP files using FreeCAD headless.

Inputs (env vars)
-----------------
- STEP_FILE: path to input .stp/.step
- OUT_DIR: artifacts output directory (artifacts/<job_id>)
- RULES_JSON: path to rules JSON (optional; defaults apply if missing; mesh_size_mm required)
- MODE: automatic | manual (optional; default: automatic)
- SELECTED_ITEMS_JSON: path to manual selections JSON (optional)
- LLM_MODEL: Ollama model name (optional)
- LLM_URL: Ollama server URL (optional)
- LLM_TIMEOUT_SEC: Ollama request timeout in seconds (optional)

Rules JSON schema
-----------------
{
  "mesh_size_mm": 3.0,
  "small_hole_max_diameter_mm": 3.0,
  "small_fillet_max_radius_mm": 1.0
}

Artifacts (written to OUT_DIR)
------------------------------
- input.step (copy of input STEP)
- summary.json (always written)
- operations.json (always written)
- before_metrics.json (always written)
- defeatured.step (only when export succeeds)
- after_metrics.json (only if after-shape exists)
- defeature_script.py (auto-generated FreeCAD replay script)
- mesh_metrics.json
- mesh_summary.json
- runs.csv (appended per run, stored in artifacts/)

Notes:
- `defeatured.step` may match the input if no geometry changes occur.

operations.json schema (v0 minimal)
-----------------------------------
{
  "job_id": "20260112_173000_abcd",
  "mode": "automatic|manual",
  "rules": {
    "mesh_size_mm": 3.0,
    "small_hole_max_diameter_mm": 3.0,
    "small_fillet_max_radius_mm": 1.0
  },
  "thresholds_used": {
    "bbox_diag_mm": 120.0,
    "mesh_size_recommended_mm": 2.5,
    "mesh_size_used_mm": 3.0,
    "mesh_size_source": "input|recommended",
    "remove_hole_max_diameter_mm": 6.0,
    "remove_fillet_max_radius_mm": 2.25,
    "remove_chamfer_max_width_mm": 2.25,
    "remove_slot_max_width_mm": 4.5,
    "remove_pocket_max_depth_mm": 4.5,
    "preserve_hole_min_diameter_mm": 12.0,
    "preserve_large_planar_faces_top_n": 10
  },
  "scale_class": "small|medium|large",
  "shape_summary": {
    "bbox": { "x_len_mm": 10.0, "y_len_mm": 20.0, "z_len_mm": 30.0, "diag_mm": 40.0 },
    "face_count": 120,
    "edge_count": 240,
    "vertex_count": 180,
    "planar_face_ratio": 0.6,
    "cylindrical_face_ratio": 0.2,
    "hole_candidates_count": 4,
    "cylindrical_diameter_min_mm": 2.0,
    "cylindrical_diameter_max_mm": 10.0
  },
  "timing": {
    "defeature_elapsed_sec": 1.234,
    "llm_elapsed_sec": 0.321,
    "mesh_h_reco_mm": 2.5
  },
  "llm": {
    "used": true,
    "model": "gpt-oss:20b",
    "url": "http://localhost:11434",
    "latency_ms": 250,
    "status": "ok|timeout|invalid_json|error"
  },
  "generated_script": "defeature_script.py",
  "selected_items": [
    { "type": "face", "ref": "Face12", "note": "manual selection" }
  ],
  "selected_groups": [
    {
      "group_id": "g1",
      "candidate_refs": ["Face12", "Face13"],
      "type": "hole_candidate",
      "reason": "small feature"
    }
  ],
  "candidate_groups": [
    {
      "group_id": "candidate_group_1",
      "type": "hole_candidate",
      "refs": ["Face7", "Face8"],
      "rule": "llm_grouping|connected+surface_type"
    }
  ],
  "candidates": [
    {
      "type": "hole_candidate|fillet_candidate|chamfer_candidate|slot_candidate|pocket_candidate",
      "refs": ["Face7", "Face8"],
      "estimated_size_mm": 3.0,
      "confidence": 0.7,
      "preserve_reason": ""
    }
  ],
  "attempts": [
    {
      "op": "remove_hole_candidate",
      "group_id": "hole_group_1",
      "target_refs": ["Face7", "Face8"],
      "params": { "remove_hole_max_diameter_mm": 6.0 },
      "status": "success|fail",
      "error": "..."
    }
  ],
  "result": { "status": "completed|failed", "notes": ["..."] }
}

summary.json schema (v0 minimal)
--------------------------------
{
  "job_id": "20260112_173000_abcd",
  "step_file": "path/to/input.stp",
  "out_dir": "artifacts/<job_id>",
  "rules_json": "path/to/rules.json",
  "mode": "automatic|manual",
  "status": "completed|failed",
  "runtime_sec": 1.234,
  "defeature_time_ms": 1234,
  "DEFEATURE_TIME_MS": 1234,
  "generated_script": "defeature_script.py",
  "notes": ["..."],
  "error": "optional",
  "traceback": "optional"
}

mesh_metrics.json / mesh_summary.json schema (v0 minimal)
--------------------------------------------------------
{
  "status": "completed|failed",
  "mesh_time_sec": 1.23,
  "mesh_elements": 12345,
  "mesh_nodes": 6789,
  "h_used_mm": 2.5,
  "h_recommended_mm": 2.5,
  "gmsh_version": "4.15.0",
  "started_at": "2026-01-14T10:00:00",
  "finished_at": "2026-01-14T10:00:01"
}

before_metrics.json / after_metrics.json schema (v0 minimal)
------------------------------------------------------------
{
  "status": "completed|failed",
  "face_count": 123,
  "solid_count": 1,
  "volume_mm3": 123.456,
  "notes": ["..."]
}

Definition of Done (DoD)
------------------------
- Headless script runs with no FreeCADGui imports.
- summary.json and operations.json are always written.
- before_metrics.json is always written.
- Defeaturing v0 identifies small cylindrical hole candidates by diameter threshold.
- Makefile has a target that runs the pipeline and writes artifacts/<job_id>/.
