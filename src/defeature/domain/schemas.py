from typing import Any, Dict, List, Tuple


ALLOWED_TOP_LEVEL_KEYS = {
    "mode",
    "thresholds_used",
    "selected_groups",
    "notes",
}
ALLOWED_GROUP_TYPES = {
    "hole_candidate",
    "fillet_candidate",
    "chamfer_candidate",
    "slot_candidate",
    "pocket_candidate",
}
ALLOWED_THRESHOLD_KEYS = {
    "small_hole_max_diameter_mm",
    "small_fillet_max_radius_mm",
    "small_chamfer_max_width_mm",
}
ALLOWED_GROUP_KEYS = {
    "group_id",
    "candidate_refs",
    "type",
    "reason",
}


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_llm_json(obj: Any) -> Tuple[bool, List[str]]:
    errors: List[str] = []
    if not isinstance(obj, dict):
        return False, ["LLM output must be a JSON object."]

    extra_keys = set(obj.keys()) - ALLOWED_TOP_LEVEL_KEYS
    if extra_keys:
        errors.append("Unexpected top-level keys: " + ", ".join(sorted(extra_keys)))

    if "mode" in obj:
        mode = obj.get("mode")
        if not isinstance(mode, str):
            errors.append("mode must be a string")
        elif mode not in ("automatic", "manual"):
            errors.append("mode must be automatic or manual")

    if "thresholds_used" in obj:
        thresholds = obj.get("thresholds_used")
        if not isinstance(thresholds, dict):
            errors.append("thresholds_used must be an object")
        else:
            extra_thresholds = set(thresholds.keys()) - ALLOWED_THRESHOLD_KEYS
            if extra_thresholds:
                errors.append(
                    "Unexpected thresholds_used keys: "
                    + ", ".join(sorted(extra_thresholds))
                )
            for key, value in thresholds.items():
                if key in ALLOWED_THRESHOLD_KEYS and not _is_number(value):
                    errors.append(f"thresholds_used.{key} must be numeric")

    if "selected_groups" in obj:
        groups = obj.get("selected_groups")
        if not isinstance(groups, list):
            errors.append("selected_groups must be a list")
        else:
            for index, group in enumerate(groups):
                if not isinstance(group, dict):
                    errors.append(f"selected_groups[{index}] must be an object")
                    continue
                extra_group_keys = set(group.keys()) - ALLOWED_GROUP_KEYS
                if extra_group_keys:
                    errors.append(
                        f"selected_groups[{index}] has unexpected keys: "
                        + ", ".join(sorted(extra_group_keys))
                    )
                group_type = group.get("type")
                if group_type is not None and group_type not in ALLOWED_GROUP_TYPES:
                    errors.append(f"selected_groups[{index}].type is invalid")
                refs = group.get("candidate_refs")
                if refs is not None and not isinstance(refs, list):
                    errors.append(
                        f"selected_groups[{index}].candidate_refs must be a list"
                    )
                if "reason" in group and not isinstance(group.get("reason"), str):
                    errors.append(
                        f"selected_groups[{index}].reason must be a string"
                    )

    if "notes" in obj:
        notes = obj.get("notes")
        if not isinstance(notes, list):
            errors.append("notes must be a list")
        else:
            for index, note in enumerate(notes):
                if not isinstance(note, str):
                    errors.append(f"notes[{index}] must be a string")

    return len(errors) == 0, errors


def coerce_and_fill_defaults(
    obj: Dict[str, Any], defaults: Dict[str, float]
) -> Dict[str, Any]:
    normalized: Dict[str, Any] = {
        "mode": "automatic",
        "thresholds_used": dict(defaults),
        "selected_groups": [],
        "notes": [],
    }

    mode = obj.get("mode")
    if isinstance(mode, str) and mode in ("automatic", "manual"):
        normalized["mode"] = mode

    thresholds = obj.get("thresholds_used")
    if isinstance(thresholds, dict):
        for key in ALLOWED_THRESHOLD_KEYS:
            value = thresholds.get(key)
            if _is_number(value):
                normalized["thresholds_used"][key] = float(value)

    groups = obj.get("selected_groups")
    if isinstance(groups, list):
        for group in groups:
            if not isinstance(group, dict):
                continue
            refs = group.get("candidate_refs")
            if not isinstance(refs, list):
                continue
            cleaned_refs = [
                str(ref)
                for ref in refs
                if isinstance(ref, str) and ref.lower().startswith("face")
            ]
            if not cleaned_refs:
                continue
            group_type = group.get("type")
            if group_type not in ALLOWED_GROUP_TYPES:
                group_type = "hole_candidate"
            normalized_group = {
                "group_id": str(group.get("group_id") or ""),
                "type": group_type,
                "candidate_refs": cleaned_refs,
                "reason": str(group.get("reason") or ""),
            }
            normalized["selected_groups"].append(normalized_group)

    notes = obj.get("notes")
    if isinstance(notes, list):
        normalized["notes"] = [str(note) for note in notes if isinstance(note, str)]

    return normalized
