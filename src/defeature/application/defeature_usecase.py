import os
import time
import traceback
from datetime import datetime
from typing import Any, Dict, List, Optional

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None

from defeature.application.llm_policy import build_llm_prompt, parse_llm_response
from defeature.application.script_generator import write_defeature_script
from defeature.domain.defeature_logic import (
    DEFAULT_RULES,
    compute_metrics,
    compute_bbox_diag_mm,
    compute_mesh_recommended_mm,
    compute_scale_class,
    compute_thresholds_used,
    collect_cylindrical_faces,
    collect_torus_faces,
    detect_chamfer_faces,
    detect_slot_pocket_faces,
    group_face_refs,
    group_cylindrical_faces,
    group_radius_faces,
    group_selected_faces,
    is_step_file,
    parse_face_ref,
    select_large_planar_faces,
)
from defeature.domain.shape_summary import build_shape_summary
from defeature.infrastructure import freecad_adapter, io_adapter
from defeature.infrastructure.llm_client_ollama import call_ollama


def build_job_id(out_dir: Optional[str]) -> str:
    if out_dir:
        base = os.path.basename(os.path.normpath(out_dir))
        if base:
            return base
    stamp = time.strftime("%Y%m%d_%H%M%S")
    return f"{stamp}_{os.getpid()}"


def resolve_out_dir(out_dir: Optional[str], job_id: str) -> str:
    return out_dir or os.path.join("artifacts", job_id)


def run_defeature(
    step_file: str,
    out_dir: Optional[str],
    rules_path: Optional[str],
    mode: str,
    selected_items_path: Optional[str],
    llm_model: Optional[str],
    llm_url: Optional[str],
    llm_timeout_sec: float,
    llm_temperature: Optional[float],
    llm_seed: Optional[int],
) -> None:
    start_wall = datetime.now().isoformat(timespec="seconds")
    start_perf = time.perf_counter()
    job_id = build_job_id(out_dir)
    resolved_out_dir = resolve_out_dir(out_dir, job_id)

    summary_notes: List[str] = [
        "Headless defeaturing runner (no GUI imports).",
        "Candidates use mesh-size-based thresholds (holes/fillets/chamfers/slots/pockets).",
    ]

    summary: Dict[str, Any] = {
        "job_id": job_id,
        "step_file": step_file,
        "out_dir": resolved_out_dir,
        "rules_json": rules_path,
        "mode": mode,
        "status": "started",
        "runtime_sec": 0.0,
        "defeature_time_ms": None,
        "DEFEATURE_TIME_MS": None,
        "started_at": start_wall,
        "finished_at": "",
        "generated_script": None,
        "timing": {
            "defeature_elapsed_sec": None,
            "llm_elapsed_sec": None,
            "llm_status": "skipped",
        },
        "notes": summary_notes,
    }

    operations: Dict[str, Any] = {
        "job_id": job_id,
        "mode": mode,
        "rules": dict(DEFAULT_RULES),
        "thresholds_used": {},
        "scale_class": "",
        "shape_summary": {},
        "timing": {
            "defeature_elapsed_sec": None,
            "llm_elapsed_sec": None,
            "mesh_h_reco_mm": None,
        },
        "generated_script": None,
        "llm": {
            "used": False,
            "model": None,
            "url": None,
            "latency_ms": None,
            "temperature": None,
            "seed": None,
            "status": "skipped",
        },
        "selected_items": [],
        "selected_groups": [],
        "candidates": [],
        "candidate_groups": [],
        "attempts": [],
        "result": {"status": "failed", "notes": []},
    }

    before_metrics_notes: List[str] = []
    before_metrics = compute_metrics(None, "failed", before_metrics_notes)
    after_metrics: Optional[Dict[str, Any]] = None
    llm_status = "skipped"
    llm_elapsed_sec: Optional[float] = None

    write_dir = resolved_out_dir

    try:
        if mode not in ("automatic", "manual"):
            raise ValueError(f"MODE must be automatic or manual (got: {mode})")
        if not is_step_file(step_file):
            raise ValueError("Only STEP files are supported (.stp/.step).")
        if not os.path.exists(step_file):
            raise FileNotFoundError(f"STEP file not found: {step_file}")

        rules, extra_keys, has_mesh_input = io_adapter.load_rules_json(rules_path)
        operations["rules"] = rules
        if extra_keys:
            summary_notes.append(
                f"Unused rule keys ignored: {', '.join(sorted(extra_keys))}"
            )
        mesh_size_input = rules.get("mesh_size_mm") if has_mesh_input else None

        selected_items = (
            io_adapter.load_selected_items_json(selected_items_path)
            if mode == "manual"
            else []
        )
        operations["selected_items"] = selected_items
        if mode == "manual" and not selected_items:
            summary_notes.append("Manual mode selected, but no selected items provided.")

        write_dir = io_adapter.ensure_output_dir(resolved_out_dir, summary_notes)
        summary["out_dir"] = write_dir

        io_adapter.copy_input_step(step_file, write_dir, summary_notes)

        part_obj = freecad_adapter.import_step(step_file, job_id)
        before_metrics = compute_metrics(part_obj.Shape, "completed", before_metrics_notes)
        base_shape = part_obj.Shape.copy()

        bbox_diag_mm = compute_bbox_diag_mm(part_obj.Shape)
        mesh_reco_mm = compute_mesh_recommended_mm(bbox_diag_mm)
        operations["timing"]["mesh_h_reco_mm"] = float(mesh_reco_mm)
        if mesh_size_input is not None:
            h_used_mm = float(mesh_size_input)
            mesh_source = "input"
        else:
            h_used_mm = float(mesh_reco_mm)
            mesh_source = "recommended"
            rules["mesh_size_mm"] = h_used_mm
            operations["rules"] = rules

        thresholds_used = compute_thresholds_used(h_used_mm)
        thresholds_used.update(
            {
                "bbox_diag_mm": float(bbox_diag_mm),
                "mesh_size_recommended_mm": float(mesh_reco_mm),
                "mesh_size_used_mm": float(h_used_mm),
                "mesh_size_source": mesh_source,
            }
        )
        thresholds_used.setdefault(
            "small_hole_max_diameter_mm", thresholds_used["remove_hole_max_diameter_mm"]
        )
        thresholds_used.setdefault(
            "small_fillet_max_radius_mm", thresholds_used["remove_fillet_max_radius_mm"]
        )
        thresholds_used.setdefault(
            "small_chamfer_max_width_mm", thresholds_used["remove_chamfer_max_width_mm"]
        )
        operations["thresholds_used"] = thresholds_used
        operations["scale_class"] = compute_scale_class(bbox_diag_mm)

        operations["shape_summary"] = build_shape_summary(
            part_obj.Shape, thresholds_used.get("remove_hole_max_diameter_mm")
        )

        large_planar_faces = set(
            select_large_planar_faces(
                part_obj, int(thresholds_used["preserve_large_planar_faces_top_n"])
            )
        )

        def build_candidates_and_groups():
            def is_large_planar_group(refs: List[str]) -> bool:
                indices = [parse_face_ref(ref) for ref in refs]
                indices = [idx for idx in indices if idx is not None]
                if not indices:
                    return False
                return all(idx in large_planar_faces for idx in indices)

            candidates_local: List[Dict[str, Any]] = []
            groups_local: List[Dict[str, Any]] = []

            hole_faces = [
                info
                for info in collect_cylindrical_faces(part_obj)
                if info["diameter"] <= thresholds_used["preserve_hole_min_diameter_mm"]
            ]
            hole_groups = group_cylindrical_faces(part_obj, hole_faces, h_used_mm)
            diameter_map = {info["ref"]: info["diameter"] for info in hole_faces}
            for group in hole_groups:
                refs = group["refs"]
                diameters = [diameter_map.get(ref) for ref in refs if ref in diameter_map]
                if not diameters:
                    continue
                avg_diameter = sum(diameters) / len(diameters)
                size_class = (
                    "small"
                    if avg_diameter <= thresholds_used["remove_hole_max_diameter_mm"]
                    else "medium"
                )
                preserve_reason = ""
                if any(
                    diameter >= thresholds_used["preserve_hole_min_diameter_mm"]
                    for diameter in diameters
                ):
                    preserve_reason = "functional_hole"
                candidates_local.append(
                    {
                        "type": "hole_candidate",
                        "refs": refs,
                        "estimated_size_mm": float(avg_diameter),
                        "confidence": 0.7,
                        "preserve_reason": preserve_reason,
                        "size_class": size_class,
                    }
                )
            groups_local.extend(hole_groups)

            fillet_faces = [
                info
                for info in collect_torus_faces(part_obj)
                if info["radius"] <= thresholds_used["remove_fillet_max_radius_mm"]
            ]
            fillet_groups = group_radius_faces(part_obj, fillet_faces, h_used_mm, "fillet_group")
            radius_map = {info["ref"]: info["radius"] for info in fillet_faces}
            for group in fillet_groups:
                refs = group["refs"]
                radii = [radius_map.get(ref) for ref in refs if ref in radius_map]
                if not radii:
                    continue
                avg_radius = sum(radii) / len(radii)
                candidates_local.append(
                    {
                        "type": "fillet_candidate",
                        "refs": refs,
                        "estimated_size_mm": float(avg_radius),
                        "confidence": 0.6,
                        "preserve_reason": "",
                    }
                )
            groups_local.extend(fillet_groups)

            chamfer_faces, chamfer_refs = detect_chamfer_faces(
                part_obj, thresholds_used["remove_chamfer_max_width_mm"]
            )
            chamfer_widths = {item["ref"]: item["width"] for item in chamfer_faces}
            chamfer_groups, chamfer_invalid = group_face_refs(
                part_obj, chamfer_refs, "chamfer_group"
            )
            if chamfer_invalid:
                summary_notes.append(
                    "Chamfer grouping ignored invalid refs: "
                    + ", ".join(sorted(chamfer_invalid))
                )
            for group in chamfer_groups:
                refs = group["faces"]
                widths = [chamfer_widths.get(ref) for ref in refs if ref in chamfer_widths]
                if not widths:
                    continue
                estimated = float(min(widths))
                preserve_reason = (
                    "large_planar_face" if is_large_planar_group(refs) else ""
                )
                candidates_local.append(
                    {
                        "type": "chamfer_candidate",
                        "refs": refs,
                        "estimated_size_mm": estimated,
                        "confidence": 0.5,
                        "preserve_reason": preserve_reason,
                    }
                )
                groups_local.append(
                    {
                        "group_id": group["group_id"],
                        "type": "chamfer_candidate",
                        "refs": refs,
                        "rule": group["rule"],
                    }
                )

            slot_raw, pocket_raw = detect_slot_pocket_faces(
                part_obj,
                thresholds_used["remove_slot_max_width_mm"],
                thresholds_used["remove_pocket_max_depth_mm"],
            )
            slot_index = 1
            for item in slot_raw:
                refs = item["refs"]
                preserve_reason = (
                    "large_planar_face" if is_large_planar_group(refs) else ""
                )
                candidates_local.append(
                    {
                        "type": "slot_candidate",
                        "refs": refs,
                        "estimated_size_mm": float(item["width"]),
                        "confidence": 0.5,
                        "preserve_reason": preserve_reason,
                    }
                )
                groups_local.append(
                    {
                        "group_id": f"slot_group_{slot_index}",
                        "type": "slot_candidate",
                        "refs": refs,
                        "rule": "inner_wire",
                    }
                )
                slot_index += 1

            pocket_index = 1
            for item in pocket_raw:
                refs = item["refs"]
                preserve_reason = (
                    "large_planar_face" if is_large_planar_group(refs) else ""
                )
                candidates_local.append(
                    {
                        "type": "pocket_candidate",
                        "refs": refs,
                        "estimated_size_mm": float(item["depth"]),
                        "confidence": 0.4,
                        "preserve_reason": preserve_reason,
                    }
                )
                groups_local.append(
                    {
                        "group_id": f"pocket_group_{pocket_index}",
                        "type": "pocket_candidate",
                        "refs": refs,
                        "rule": "inner_wire",
                    }
                )
                pocket_index += 1

            return candidates_local, groups_local, hole_groups

        candidates: List[Dict[str, Any]] = []
        hole_groups: List[Dict[str, Any]] = []
        candidates, candidate_groups, hole_groups = build_candidates_and_groups()
        operations["candidates"] = candidates
        operations["candidate_groups"] = candidate_groups

        if mode == "automatic":
            if llm_model:
                operations["llm"]["used"] = True
                operations["llm"]["model"] = llm_model
                operations["llm"]["url"] = llm_url or "http://localhost:11434"
                operations["llm"]["temperature"] = llm_temperature
                operations["llm"]["seed"] = llm_seed
                llm_start = time.perf_counter()
                try:
                    preserve_rules = {
                        "preserve_hole_min_diameter_mm": thresholds_used.get(
                            "preserve_hole_min_diameter_mm"
                        ),
                        "preserve_large_planar_faces_top_n": thresholds_used.get(
                            "preserve_large_planar_faces_top_n"
                        ),
                    }
                    prompt = build_llm_prompt(
                        operations["shape_summary"],
                        rules,
                        thresholds_used,
                        candidates,
                        preserve_rules,
                    )
                    response = call_ollama(
                        prompt=prompt,
                        model=llm_model,
                        url=llm_url or "http://localhost:11434",
                        timeout_sec=llm_timeout_sec,
                        temperature=llm_temperature,
                        seed=llm_seed,
                    )
                    llm_elapsed_sec = round(time.perf_counter() - llm_start, 6)
                    operations["llm"]["latency_ms"] = int(round(llm_elapsed_sec * 1000))
                    policy = parse_llm_response(
                        response,
                        {
                            "small_hole_max_diameter_mm": thresholds_used[
                                "remove_hole_max_diameter_mm"
                            ],
                            "small_fillet_max_radius_mm": thresholds_used[
                                "remove_fillet_max_radius_mm"
                            ],
                            "small_chamfer_max_width_mm": thresholds_used[
                                "remove_chamfer_max_width_mm"
                            ],
                        },
                    )

                    if policy["mode"] == "manual":
                        raise ValueError(
                            "LLM mode manual not supported without selected_items."
                        )

                    llm_status = "ok"
                    operations["llm"]["status"] = "ok"
                    if policy.get("notes"):
                        summary_notes.append(
                            "LLM notes: " + "; ".join(policy.get("notes", []))
                        )
                    summary_notes.append(f"LLM model used: {llm_model}")

                    llm_thresholds = policy.get("thresholds_used", {})
                    thresholds_used.update(
                        {
                            "remove_hole_max_diameter_mm": llm_thresholds[
                                "small_hole_max_diameter_mm"
                            ],
                            "remove_fillet_max_radius_mm": llm_thresholds[
                                "small_fillet_max_radius_mm"
                            ],
                            "remove_chamfer_max_width_mm": llm_thresholds[
                                "small_chamfer_max_width_mm"
                            ],
                            "small_hole_max_diameter_mm": llm_thresholds[
                                "small_hole_max_diameter_mm"
                            ],
                            "small_fillet_max_radius_mm": llm_thresholds[
                                "small_fillet_max_radius_mm"
                            ],
                            "small_chamfer_max_width_mm": llm_thresholds[
                                "small_chamfer_max_width_mm"
                            ],
                        }
                    )
                    operations["thresholds_used"] = thresholds_used
                    normalized_selected: List[Dict[str, Any]] = []
                    for index, group in enumerate(
                        policy.get("selected_groups", []), start=1
                    ):
                        if not isinstance(group, dict):
                            continue
                        refs = group.get("candidate_refs") or []
                        if not isinstance(refs, list):
                            refs = []
                        normalized_selected.append(
                            {
                                "group_id": group.get("group_id") or f"llm_group_{index}",
                                "candidate_refs": refs,
                                "type": group.get("type") or "hole_candidate",
                                "reason": group.get("reason") or "",
                            }
                        )
                    operations["selected_groups"] = normalized_selected
                    operations["shape_summary"] = build_shape_summary(
                        part_obj.Shape, thresholds_used.get("remove_hole_max_diameter_mm")
                    )

                    candidates, auto_groups, hole_groups = build_candidates_and_groups()
                    operations["candidates"] = candidates
                    operations["candidate_groups"] = auto_groups
                except ValueError as exc:
                    llm_status = "invalid_json"
                    operations["llm"]["status"] = "invalid_json"
                    summary_notes.append(
                        f"LLM decision invalid; fallback to rules. Error: {exc}"
                    )
                    operations["result"]["notes"].append(
                        "LLM decision invalid; fallback to rules."
                    )
                except Exception as exc:
                    if requests and isinstance(exc, requests.exceptions.Timeout):
                        llm_status = "timeout"
                        operations["llm"]["status"] = "timeout"
                        summary_notes.append("LLM timeout; fallback to rules.")
                        operations["result"]["notes"].append(
                            "LLM timeout; fallback to rules."
                        )
                    elif requests and isinstance(exc, requests.exceptions.RequestException):
                        llm_status = "error"
                        operations["llm"]["status"] = "error"
                        summary_notes.append(
                            f"LLM request error; fallback to rules. Error: {exc}"
                        )
                        operations["result"]["notes"].append(
                            "LLM request error; fallback to rules."
                        )
                    else:
                        llm_status = "error"
                        operations["llm"]["status"] = "error"
                        summary_notes.append(
                            f"LLM decision failed; fallback to rules. Error: {exc}"
                        )
                        operations["result"]["notes"].append(
                            "LLM decision failed; fallback to rules."
                        )
                finally:
                    if llm_elapsed_sec is None:
                        llm_elapsed_sec = round(time.perf_counter() - llm_start, 6)
                    if operations["llm"]["latency_ms"] is None:
                        operations["llm"]["latency_ms"] = int(
                            round(llm_elapsed_sec * 1000)
                        )

        if mode == "manual":
            groups, invalid_refs = group_selected_faces(
                part_obj, selected_items, "manual_group"
            )
            operations["selected_groups"] = [
                {
                    "group_id": group.get("group_id"),
                    "candidate_refs": group.get("faces", []),
                    "type": "manual_selection",
                    "reason": group.get("rule", ""),
                }
                for group in groups
            ]
            if invalid_refs:
                summary_notes.append(
                    "Invalid selected face refs ignored: " + ", ".join(invalid_refs)
                )

        attempts: List[Dict[str, Any]] = []
        if mode == "manual":
            for group in groups:
                refs = group.get("faces", [])
                pad_mm = min(0.1 * h_used_mm, 0.5)
                new_shape, group_attempts = freecad_adapter.attempt_remove_cylindrical_faces(
                    part_obj,
                    refs,
                    base_shape,
                    radius_pad_mm=pad_mm,
                )
                for attempt in group_attempts:
                    attempt["op"] = "remove_selected"
                    attempt["group_id"] = group.get("group_id")
                    attempt["params"] = thresholds_used
                attempts.extend(group_attempts)
                if new_shape:
                    try:
                        part_obj.Shape = new_shape
                    except Exception:
                        summary_notes.append("Failed to assign updated shape to document.")
                    after_metrics = compute_metrics(new_shape, "completed", [])
        else:
            preserve_map: Dict[str, str] = {}
            size_map: Dict[str, Optional[float]] = {}
            for candidate in candidates:
                key = f"{candidate.get('type')}|{','.join(sorted(candidate.get('refs', [])))}"
                preserve_map[key] = candidate.get("preserve_reason", "")
                size_map[key] = candidate.get("estimated_size_mm")

            selected_groups = operations.get("selected_groups") or []
            target_groups = []
            if selected_groups:
                for index, group in enumerate(selected_groups, start=1):
                    refs = group.get("candidate_refs") or []
                    if not isinstance(refs, list):
                        refs = []
                    group_id = group.get("group_id") or f"llm_group_{index}"
                    group_type = group.get("type") or "hole_candidate"
                    target_groups.append(
                        {"group_id": group_id, "type": group_type, "refs": refs}
                    )
            else:
                target_groups = candidate_groups

            for group in target_groups:
                group_refs = group.get("refs", [])
                group_type = group.get("type", "")
                group_id = group.get("group_id")
                key = f"{group_type}|{','.join(sorted(group_refs))}"
                preserve_reason = preserve_map.get(key, "")
                if preserve_reason:
                    attempts.append(
                        {
                            "op": f"remove_{group_type}",
                            "group_id": group_id,
                            "target_refs": group_refs,
                            "params": thresholds_used,
                            "status": "skipped",
                            "error": f"preserve_reason: {preserve_reason}",
                        }
                    )
                    continue

                if group_type == "hole_candidate":
                    pad_mm = min(0.1 * h_used_mm, 0.5)
                    new_shape, group_attempts = freecad_adapter.attempt_remove_cylindrical_faces(
                        part_obj,
                        group_refs,
                        base_shape,
                        radius_pad_mm=pad_mm,
                    )
                    for attempt in group_attempts:
                        attempt["op"] = f"remove_{group_type}"
                        attempt["group_id"] = group_id
                        attempt["params"] = thresholds_used
                    attempts.extend(group_attempts)
                    if new_shape:
                        try:
                            part_obj.Shape = new_shape
                        except Exception:
                            summary_notes.append(
                                "Failed to assign updated shape to document."
                            )
                        after_metrics = compute_metrics(new_shape, "completed", [])
                elif group_type == "chamfer_candidate":
                    est_size = size_map.get(key)
                    if est_size is None or est_size <= 1e-6:
                        est_size = thresholds_used["remove_chamfer_max_width_mm"]
                    new_shape, group_attempts = freecad_adapter.attempt_remove_chamfer_faces(
                        part_obj, group_refs, est_size, base_shape
                    )
                    for attempt in group_attempts:
                        attempt["op"] = f"remove_{group_type}"
                        attempt["group_id"] = group_id
                        attempt["params"] = thresholds_used
                    attempts.extend(group_attempts)
                    if new_shape:
                        try:
                            part_obj.Shape = new_shape
                        except Exception:
                            summary_notes.append(
                                "Failed to assign updated shape to document."
                            )
                        after_metrics = compute_metrics(new_shape, "completed", [])
                elif group_type in ("pocket_candidate", "slot_candidate"):
                    est_size = size_map.get(key)
                    if est_size is None or est_size <= 1e-6:
                        est_size = thresholds_used["remove_pocket_max_depth_mm"]
                    new_shape, group_attempts = freecad_adapter.attempt_remove_pocket_faces(
                        part_obj, group_refs, est_size, base_shape
                    )
                    for attempt in group_attempts:
                        attempt["op"] = f"remove_{group_type}"
                        attempt["group_id"] = group_id
                        attempt["params"] = thresholds_used
                    attempts.extend(group_attempts)
                    if new_shape:
                        try:
                            part_obj.Shape = new_shape
                        except Exception:
                            summary_notes.append(
                                "Failed to assign updated shape to document."
                            )
                        after_metrics = compute_metrics(new_shape, "completed", [])
                elif group_type == "fillet_candidate":
                    new_shape, group_attempts = freecad_adapter.attempt_remove_fillet_faces(
                        part_obj, group_refs, base_shape
                    )
                    for attempt in group_attempts:
                        attempt["op"] = f"remove_{group_type}"
                        attempt["group_id"] = group_id
                        attempt["params"] = thresholds_used
                    attempts.extend(group_attempts)
                    if new_shape:
                        try:
                            part_obj.Shape = new_shape
                        except Exception:
                            summary_notes.append(
                                "Failed to assign updated shape to document."
                            )
                        after_metrics = compute_metrics(new_shape, "completed", [])
                else:
                    attempts.append(
                        {
                            "op": f"remove_{group_type}",
                            "group_id": group_id,
                            "target_refs": group_refs,
                            "params": thresholds_used,
                            "status": "stub",
                            "error": "removal not implemented in v0",
                        }
                    )

        operations["attempts"] = attempts
        if not attempts:
            operations["result"]["notes"].append("No target refs; no attempts recorded.")

        freecad_adapter.export_step(part_obj, write_dir, summary_notes)
        if after_metrics is None:
            after_metrics = compute_metrics(part_obj.Shape, "completed", [])

        summary["status"] = "completed"
        operations["result"]["status"] = "completed"

    except Exception as exc:
        summary["status"] = "failed"
        summary["error"] = str(exc)
        summary["traceback"] = traceback.format_exc()
        operations["result"]["status"] = "failed"
        operations["result"]["notes"].append("Defeaturing pipeline failed.")

    finally:
        elapsed_sec = round(time.perf_counter() - start_perf, 6)
        summary["runtime_sec"] = elapsed_sec
        summary["defeature_time_ms"] = int(round(elapsed_sec * 1000))
        summary["DEFEATURE_TIME_MS"] = summary["defeature_time_ms"]
        summary["finished_at"] = datetime.now().isoformat(timespec="seconds")
        summary_timing = summary.get("timing", {})
        summary_timing["defeature_elapsed_sec"] = elapsed_sec
        summary_timing["llm_elapsed_sec"] = llm_elapsed_sec
        summary_timing["llm_status"] = operations.get("llm", {}).get(
            "status", llm_status
        )
        summary["timing"] = summary_timing
        operations_timing = operations.get("timing", {})
        operations_timing["defeature_elapsed_sec"] = elapsed_sec
        operations_timing["llm_elapsed_sec"] = llm_elapsed_sec
        operations["timing"] = operations_timing
        write_dir = io_adapter.ensure_output_dir(write_dir, summary_notes)
        summary["out_dir"] = write_dir

        script_path = write_defeature_script(write_dir, job_id, operations, summary_notes)
        if script_path:
            script_name = os.path.basename(script_path)
            summary["generated_script"] = script_name
            operations["generated_script"] = script_name

        summary_path = os.path.join(write_dir, "summary.json")
        operations_path = os.path.join(write_dir, "operations.json")
        before_metrics_path = os.path.join(write_dir, "before_metrics.json")
        after_metrics_path = os.path.join(write_dir, "after_metrics.json")
        labels_path = os.path.join(write_dir, "labels.json")

        io_adapter.safe_write_json(operations_path, operations, summary_notes, "operations.json")
        io_adapter.safe_write_json(
            before_metrics_path, before_metrics, summary_notes, "before_metrics.json"
        )
        if after_metrics is not None:
            io_adapter.safe_write_json(
                after_metrics_path, after_metrics, summary_notes, "after_metrics.json"
            )
        if not os.path.exists(labels_path):
            labels_template = {
                "job_id": job_id,
                "human": {
                    "defeaturing_ok": None,
                    "over_defeature": None,
                    "geometry_broken": None,
                    "mesh_time_improved": None,
                    "notes": "",
                },
                "feature_labels": {
                    "hole_small": {
                        "expected_count": None,
                        "removed_count": None,
                        "missed_count": None,
                    },
                    "fillet": {"expected": None, "removed": None},
                    "chamfer": {"expected": None, "removed": None},
                    "slot": {"expected": None, "removed": None},
                    "pocket": {"expected": None, "removed": None},
                },
            }
            io_adapter.safe_write_json(
                labels_path, labels_template, summary_notes, "labels.json"
            )
        io_adapter.safe_write_json(summary_path, summary, summary_notes, "summary.json")

        print(f"[defeature_runner:{job_id}] summary written: {summary_path}")
        print(f"[defeature_runner:{job_id}] status: {summary.get('status')}")
