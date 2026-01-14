Mek-lab Defeaturing Data Generator (v0)
=======================================

Goal
----
Generate defeaturing datasets from STEP files using a headless FreeCAD pipeline.
The focus is data generation (operations + success/failure logs), not perfect
feature removal.

How to run
----------
Local (preferred):
- Ensure FreeCAD is installed and `freecadcmd` is available.
- Use env vars to avoid the FreeCAD CLI argument pitfall.

Run the sample pipeline:

  make defeature

Alias:

  make run

After each run, a short status summary is printed from `summary.json`/`operations.json`.

Override inputs:

  make defeature RUN_STEP=path/to/file.stp RUN_OUT=artifacts/custom_job
  make defeature RUN_RULES=rules/defeature_rules.json RUN_MODE=automatic
  make defeature RUN_MODE=manual RUN_SELECTED=path/to/selected_items.json
  make defeature RUN_SCRIPT=scripts/defeature_runner.py
  make defeature RUN_STATUS=   # disable status print
  make defeature-one RUN_STEP=path/to/file.stp
  make defeature RUN_LLM_TIMEOUT=120

LLM (Ollama) optional:

  make defeature LLM_MODEL="gpt-oss:20b" RUN_LLM_URL=http://localhost:11434
  make batch BATCH_LLM_MODEL="gpt-oss:20b" BATCH_LLM_URL=http://localhost:11434
  make defeature LLM_MODEL=off  # disable LLM and use rules only
  make defeature LLM_TEMPERATURE=0 LLM_SEED=42

Note:
- If `LLM_MODEL` is not set, it defaults to `gpt-oss:20b`.
- Default LLM timeout is 120 seconds.

Model evaluation helper:

  make eval_models RUN_STEP=path/to/file.stp
  make eval_models RUN_STEP=path/to/file.stp EVAL_MODELS="llama3.2:3b qwen2.5:7b phi4:14b gpt-oss:20b"

Batch run (all STEP files under input_files):

  make batch
  make batch-llm
  make batch_defeature

Custom batch settings:

  make batch BATCH_INPUT=input_files BATCH_OUT=artifacts/batch_custom
  make batch BATCH_LIMIT=5
  make batch-llm BATCH_LLM_TIMEOUT=120

Mesh benchmark (after defeature):

  make mesh RUN_OUT=artifacts/<job_id>
  make mesh RUN_OUT=artifacts/<job_id> RUN_MESH_H=2.5

Reports (rebuild runs.csv from artifacts + labels):

  make report

Label file (create if missing):

  make label RUN_OUT=artifacts/<job_id>

LLM teacher label (writes labels.json via Ollama):

  make label-llm RUN_OUT=artifacts/<job_id> LLM_MODEL="gpt-oss:20b" RUN_LLM_URL=http://localhost:11434
  make label-llm RUN_OUT=artifacts/<job_id> RUN_LABEL_OUT="artifacts/<job_id>/labels_qwen2.5_7b.json" LLM_MODEL="qwen2.5:7b"

Mesh batch (optional):

  make mesh-batch

Manual selection format (JSON):

```json
{
  "selected_items": [
    { "type": "face", "ref": "Face12", "note": "manual selection" }
  ]
}
```

Manual grouping:
- Selected faces are grouped by connectivity and surface type.
- Groups are written to `operations.json` as `selected_groups`.

Automatic grouping:
- Candidate faces are grouped by LLM output when available.
- If no LLM grouping is provided, connectivity+surface type grouping is used.
- Groups are written to `operations.json` as `candidate_groups`.

Artifacts
---------
Each run writes to `artifacts/<job_id>/` and includes:
- input.step (copied from source)
- operations.json (most important)
- before_metrics.json
- summary.json
- defeatured.step (only if export succeeds)
- after_metrics.json (only if after-shape exists)
- defeature_script.py (auto-generated FreeCAD replay script)
- labels.json (human review template)
- mesh_metrics.json
- mesh_summary.json
- datasets/defeature_train.jsonl (append-only training data)
- reports/runs.csv (append-only run log)

Notes:
- `defeatured.step` is exported even when no geometry changes; it may match `input.step`.
- mesh outputs may be omitted if gmsh is missing; `mesh_summary.json` records errors.
- LLM policy output is validated as strict JSON; invalid output falls back to rules.
- If batch progress is needed, install `tqdm` (already in requirements.txt).

Dataset + labeling
------------------
- Each job appends one line to `datasets/defeature_train.jsonl` with:
  - input: shape_summary + candidates + preserve rules + objective
  - target: thresholds_used + selected_groups + label (if present)
- A `labels.json` template is created in each job folder. Fill it after visual review:
  - human: overall checks (defeaturing_ok, over_defeature, geometry_broken, mesh_time_improved)
  - feature_labels: expected/removed counts per feature type
- `make label-llm` can generate labels.json using Ollama as a teacher (weak labels).
- Use RUN_LABEL_OUT to save per-model labels without overwriting teacher labels.
- `make report` regenerates `reports/runs.csv` to reflect updated labels.json.
- Do not edit `operations.json` manually; only update `labels.json`.

Batch artifacts
---------------
- Each STEP file writes to `artifacts/batch_<timestamp>/<job_name>/`.
- `artifacts/batch_<timestamp>/batch_summary.json` contains per-job exit codes and log paths.

Next steps (v1)
---------------
- Add more defeaturing rules (fillets, chamfers, pockets)
- Improve removal success rate and track per-operation outcomes
- Add preview images and richer metrics
- Integrate with a UI or job API
