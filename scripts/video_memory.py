#!/usr/bin/env python3
"""Private local video-prompt memory for ip-character-visual-storytelling.

This utility deliberately stores video history separately from image prompt
history. It uses only the Python standard library and never reads or writes
the image memory files managed by ``memory.py``.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple


DEFAULT_STATE_DIR = Path.home() / ".codex" / "state" / "ip-character-visual-storytelling"
VIDEO_SIGNATURE_FIELDS = (
    "frame_fingerprint",
    "duration",
    "camera_plan",
    "memory_point",
    "action",
    "physical_effect",
    "dialogue",
    "audio",
    "scene_anchor",
    "negative_focus",
)
VALID_STATUSES = {"pending", "accepted", "needs_revision", "rejected"}
SILENT_DIALOGUE_VALUES = {"", "无", "none", "no dialogue", "silent", "环境声"}


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def emit(payload: Dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return copy.deepcopy(default)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON state file: {path}: {exc}")


def atomic_write(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f"{path.suffix}.tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def append_jsonl(path: Path, event: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")


def read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    events: List[Dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise SystemExit(f"Invalid JSONL state file: {path}:{line_number}: {exc}")
    return events


def state_paths(state_dir: Path) -> Dict[str, Path]:
    return {
        "index": state_dir / "video_index.json",
        "global": state_dir / "video_global.json",
        "runs": state_dir / "video_runs.jsonl",
    }


def empty_index() -> Dict[str, Any]:
    return {"version": 1, "subjects": {}, "runs": {}, "pending_run_ids": []}


def empty_global() -> Dict[str, Any]:
    return {"version": 1, "rules": []}


def load_state(state_dir: Path) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Path]]:
    paths = state_paths(state_dir)
    index = load_json(paths["index"], empty_index())
    index.setdefault("subjects", {})
    index.setdefault("runs", {})
    index.setdefault("pending_run_ids", [])
    global_rules = load_json(paths["global"], empty_global())
    global_rules.setdefault("rules", [])
    return index, global_rules, paths


def save_state(index: Dict[str, Any], global_rules: Dict[str, Any], paths: Dict[str, Path]) -> None:
    atomic_write(paths["index"], index)
    atomic_write(paths["global"], global_rules)


def compact(value: Any) -> str:
    return " ".join(str(value or "").strip().split())


def normalize(value: Any) -> str:
    return compact(value).casefold()


def as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return normalize(value) in {"1", "true", "yes", "是"}


def run_uses_dialogue(run: Dict[str, Any]) -> bool:
    metadata = run.get("metadata", {})
    if "dialogue_used" in metadata:
        return as_bool(metadata.get("dialogue_used"))
    return normalize(run.get("signature", {}).get("dialogue")) not in SILENT_DIALOGUE_VALUES


def run_is_dialogue_eligible(run: Dict[str, Any]) -> bool:
    return as_bool(run.get("metadata", {}).get("dialogue_eligible"))


def recent_eligible_dialogue_runs(index: Dict[str, Any], limit: int = 8) -> List[Dict[str, Any]]:
    ordered_runs = sorted(
        index.get("runs", {}).values(),
        key=lambda run: compact(run.get("created_at")),
    )
    eligible = [run for run in ordered_runs if run_is_dialogue_eligible(run)]
    return eligible[-limit:]


def dialogue_policy(index: Dict[str, Any]) -> Dict[str, Any]:
    recent = recent_eligible_dialogue_runs(index)
    used = [run_uses_dialogue(run) for run in recent]
    policy = "optional"
    reason = "随机选择；在滚动配额内保持有台词与无台词的变化。"
    enforced_by = "none"
    if len(used) >= 8 and sum(used[-8:]) > 4:
        policy = "silent"
        enforced_by = "window_recovery"
        reason = "最近 8 条可台词视频超过 4 条有台词，当前视频必须静音以恢复滚动配额。"
    elif len(used) >= 8 and sum(used[-8:]) < 2:
        policy = "required"
        enforced_by = "window_recovery"
        reason = "最近 8 条可台词视频少于 2 条有台词，当前视频需要一条短台词以恢复滚动配额。"
    elif len(used) >= 4 and sum(used[-7:]) >= 4:
        policy = "silent"
        enforced_by = "window_upper_bound"
        reason = "加入当前视频后最近 8 条最多允许 4 条有台词，当前视频必须静音。"
    elif len(used) >= 7 and sum(used[-7:]) <= 1:
        policy = "required"
        enforced_by = "window_lower_bound"
        reason = "加入当前视频后最近 8 条至少需要 2 条有台词，当前视频需要一条短台词。"
    elif len(used) >= 4 and not any(used[-4:]):
        policy = "required"
        enforced_by = "consecutive_silence"
        reason = "最近 4 条可台词视频均无台词，当前可台词视频需要一条短台词。"
    elif len(used) >= 2 and all(used[-2:]):
        policy = "silent"
        enforced_by = "consecutive_dialogue"
        reason = "最近 2 条可台词视频均有台词，当前可台词视频应使用环境声。"
    return {
        "recommendation": policy,
        "reason": reason,
        "enforced_by": enforced_by,
        "window_size": 8,
        "target_dialogue_count": "2-4",
        "recent_eligible_count": len(recent),
        "recent_dialogue_count": sum(used),
        "explicit_override_values": ["user_requested_dialogue", "user_requested_silence"],
    }


def read_payload() -> Dict[str, Any]:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Expected JSON on stdin: {exc}")
    if not isinstance(payload, dict):
        raise SystemExit("Expected a JSON object on stdin")
    return payload


def subject_key(subject: Dict[str, Any], frame: Dict[str, Any]) -> str:
    explicit = normalize(subject.get("id"))
    if explicit:
        return explicit
    name = normalize(subject.get("name"))
    source = normalize(subject.get("source"))
    if name:
        return f"{source}::{name}" if source else name
    fingerprint = normalize(frame.get("fingerprint"))
    if fingerprint:
        return f"frame::{fingerprint}"
    raise SystemExit("subject.name, subject.id, or frame.fingerprint is required")


def ensure_subject(index: Dict[str, Any], subject: Dict[str, Any], frame: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    key = subject_key(subject, frame)
    subjects = index.setdefault("subjects", {})
    entry = subjects.get(key)
    if entry is None:
        entry = {
            "subject": {
                "name": compact(subject.get("name")),
                "source": compact(subject.get("source")),
                "english_name": compact(subject.get("english_name")),
                "label": compact(subject.get("label")),
            },
            "runs": [],
            "locks": [],
            "avoid": [],
            "latest_run_id": None,
        }
        subjects[key] = entry
    return key, entry


def pending_run_ids(index: Dict[str, Any]) -> List[str]:
    runs = index.get("runs", {})
    pending = index.setdefault("pending_run_ids", [])
    valid: List[str] = []
    for run_id in pending:
        if run_id not in valid and runs.get(run_id, {}).get("status") == "pending":
            valid.append(run_id)
    for run_id, run in runs.items():
        if run.get("status") == "pending" and run_id not in valid:
            valid.append(run_id)
    index["pending_run_ids"] = valid
    return valid


def remove_pending(index: Dict[str, Any], run_id: str) -> None:
    index["pending_run_ids"] = [candidate for candidate in pending_run_ids(index) if candidate != run_id]


def normalize_signature(signature: Dict[str, Any]) -> Dict[str, str]:
    return {field: compact(signature.get(field)) for field in VIDEO_SIGNATURE_FIELDS}


def signature_key(signature: Dict[str, Any]) -> str:
    return json.dumps(normalize_signature(signature), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def signature_difference(previous: Dict[str, Any], current: Dict[str, Any]) -> List[str]:
    normalized_previous = normalize_signature(previous)
    normalized_current = normalize_signature(current)
    return [field for field in VIDEO_SIGNATURE_FIELDS if normalized_previous[field] != normalized_current[field]]


def latest_subject_run(index: Dict[str, Any], entry: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    run_id = entry.get("latest_run_id")
    return index.get("runs", {}).get(run_id) if run_id else None


def normalize_memory_items(items: Iterable[Any], run_id: str, timestamp: str) -> List[Dict[str, str]]:
    normalized: List[Dict[str, str]] = []
    for item in items:
        if isinstance(item, str):
            dimension, note = "general", compact(item)
        elif isinstance(item, dict):
            dimension = compact(item.get("dimension")) or "general"
            note = compact(item.get("note"))
        else:
            continue
        if note:
            normalized.append(
                {"dimension": dimension, "note": note, "source_run_id": run_id, "created_at": timestamp}
            )
    return normalized


def target_run(index: Dict[str, Any], payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    run_id = compact(payload.get("run_id"))
    if run_id:
        run = index.get("runs", {}).get(run_id)
        if run is None:
            raise SystemExit(f"Unknown run_id: {run_id}")
        return run
    subject = payload.get("subject")
    frame = payload.get("frame") or {}
    if isinstance(subject, dict) and isinstance(frame, dict):
        try:
            entry = index.get("subjects", {}).get(subject_key(subject, frame))
        except SystemExit:
            entry = None
        if entry:
            return latest_subject_run(index, entry)
    pending = pending_run_ids(index)
    return index.get("runs", {}).get(pending[-1]) if pending else None


def action_prepare(args: argparse.Namespace) -> None:
    payload = read_payload()
    subject = payload.get("subject") or {}
    frame = payload.get("frame") or {}
    if not isinstance(subject, dict) or not isinstance(frame, dict):
        raise SystemExit("subject and frame must be JSON objects")
    index, global_rules, _ = load_state(args.state_dir)
    key = subject_key(subject, frame)
    entry = index.get("subjects", {}).get(key)
    recent: List[Dict[str, Any]] = []
    if entry:
        for run_id in entry.get("runs", [])[-args.limit :]:
            run = index.get("runs", {}).get(run_id)
            if run:
                recent.append(
                    {
                        "run_id": run_id,
                        "status": run.get("status"),
                        "signature": run.get("signature", {}),
                        "created_at": run.get("created_at"),
                    }
                )
    emit(
        {
            "subject_key": key,
            "video_memory": {
                "locks": entry.get("locks", []) if entry else [],
                "avoid": entry.get("avoid", []) if entry else [],
                "latest_run": latest_subject_run(index, entry) if entry else None,
                "recent_runs": recent,
            },
            "global_rules": global_rules.get("rules", []),
            "pending_run_ids": pending_run_ids(index),
            "dialogue_policy": dialogue_policy(index),
            "variation_fields": list(VIDEO_SIGNATURE_FIELDS),
            "minimum_changed_fields": 3,
        }
    )


def action_finalize_pending(args: argparse.Namespace) -> None:
    index, global_rules, paths = load_state(args.state_dir)
    candidates = list(pending_run_ids(index)) if args.all_pending else [compact(args.run_id)]
    updated: List[str] = []
    for run_id in candidates:
        run = index.get("runs", {}).get(run_id)
        if run is None:
            raise SystemExit(f"Unknown run_id: {run_id}")
        if run.get("status") == "pending":
            run["status"] = "accepted"
            run.setdefault("feedback", []).append(
                {"scope": "implicit", "status": "accepted", "feedback": args.reason, "timestamp": now()}
            )
            remove_pending(index, run_id)
            append_jsonl(
                paths["runs"],
                {"event_type": "status", "timestamp": now(), "run_id": run_id, "status": "accepted", "reason": args.reason},
            )
            updated.append(run_id)
    save_state(index, global_rules, paths)
    emit({"updated": bool(updated), "run_ids": updated, "status": "accepted", "reason": args.reason})


def action_record_generation(args: argparse.Namespace) -> None:
    payload = read_payload()
    subject = payload.get("subject") or {}
    frame = payload.get("frame") or {}
    prompt = payload.get("prompt")
    signature = payload.get("signature") or {}
    if not isinstance(subject, dict) or not isinstance(frame, dict):
        raise SystemExit("subject and frame must be JSON objects")
    if not compact(frame.get("fingerprint")) and not compact(frame.get("summary")):
        raise SystemExit("frame.fingerprint or frame.summary is required")
    if not isinstance(prompt, str) or not prompt.strip():
        raise SystemExit("prompt is required")
    if not isinstance(signature, dict):
        raise SystemExit("signature must be an object")
    if not compact(signature.get("memory_point")):
        raise SystemExit("signature.memory_point is required")

    index, global_rules, paths = load_state(args.state_dir)
    metadata = payload.get("metadata", {})
    if not isinstance(metadata, dict):
        raise SystemExit("metadata must be an object")
    if "dialogue_eligible" not in metadata:
        raise SystemExit("metadata.dialogue_eligible is required")
    dialogue_eligible = as_bool(metadata.get("dialogue_eligible"))
    dialogue_used = as_bool(metadata.get("dialogue_used"))
    signature_uses_dialogue = normalize(signature.get("dialogue")) not in SILENT_DIALOGUE_VALUES
    if dialogue_used != signature_uses_dialogue:
        raise SystemExit("metadata.dialogue_used must match signature.dialogue")
    if dialogue_used and not dialogue_eligible:
        raise SystemExit("dialogue_used requires metadata.dialogue_eligible=true")
    if dialogue_used and not compact(metadata.get("dialogue_language")):
        raise SystemExit("dialogue_used requires metadata.dialogue_language")
    dialogue_override = compact(metadata.get("dialogue_override"))
    valid_dialogue_overrides = {"", "user_requested_dialogue", "user_requested_silence"}
    if dialogue_override not in valid_dialogue_overrides:
        raise SystemExit("metadata.dialogue_override must be user_requested_dialogue or user_requested_silence")
    if dialogue_override == "user_requested_dialogue" and not dialogue_used:
        raise SystemExit("user_requested_dialogue override requires dialogue_used=true")
    if dialogue_override == "user_requested_silence" and dialogue_used:
        raise SystemExit("user_requested_silence override requires dialogue_used=false")
    policy = dialogue_policy(index)
    if dialogue_override:
        metadata["dialogue_override_applied"] = True
        metadata["dialogue_policy_at_generation"] = policy
    elif dialogue_eligible and policy["recommendation"] == "required" and not dialogue_used:
        raise SystemExit(f"Dialogue balance requires dialogue: {policy['reason']}")
    elif dialogue_eligible and policy["recommendation"] == "silent" and dialogue_used:
        raise SystemExit(f"Dialogue balance requires silence: {policy['reason']}")
    key, entry = ensure_subject(index, subject, frame)
    previous = latest_subject_run(index, entry)
    normalized_signature = normalize_signature(signature)
    changed_fields = list(VIDEO_SIGNATURE_FIELDS)
    if previous:
        previous_signature = previous.get("signature", {})
        changed_fields = signature_difference(previous_signature, normalized_signature)
        if signature_key(previous_signature) == signature_key(normalized_signature):
            raise SystemExit("Duplicate video signature: the new prompt repeats the latest video version")
        if len(changed_fields) < 3 and not compact(payload.get("variation_override_reason")):
            raise SystemExit(
                "Insufficient video variation: changed "
                f"{len(changed_fields)} fields ({', '.join(changed_fields) or 'none'}); at least 3 required"
            )
        story_fields = ("action", "physical_effect", "dialogue")
        if all(normalized_signature[field] == compact(previous_signature.get(field)) for field in story_fields):
            raise SystemExit("Repeated video story core: action, physical_effect, and dialogue all match the latest version")

    run_id = str(uuid.uuid4())
    timestamp = now()
    run = {
        "run_id": run_id,
        "subject_key": key,
        "status": "pending",
        "created_at": timestamp,
        "frame": {"fingerprint": compact(frame.get("fingerprint")), "summary": compact(frame.get("summary"))},
        "signature": normalized_signature,
        "changed_fields_from_previous": changed_fields,
        "variation_override_reason": compact(payload.get("variation_override_reason")),
        "metadata": metadata,
        "feedback": [],
    }
    index.setdefault("runs", {})[run_id] = run
    entry.setdefault("runs", []).append(run_id)
    entry["latest_run_id"] = run_id
    pending_run_ids(index)
    append_jsonl(
        paths["runs"],
        {
            "event_type": "generation",
            "event_id": str(uuid.uuid4()),
            "timestamp": timestamp,
            "run_id": run_id,
            "subject_key": key,
            "subject": entry["subject"],
            "frame": run["frame"],
            "prompt": prompt,
            "signature": normalized_signature,
            "metadata": metadata,
        },
    )
    save_state(index, global_rules, paths)
    emit({"recorded": True, "run_id": run_id, "status": "pending", "changed_fields": changed_fields})


def action_record_feedback(args: argparse.Namespace) -> None:
    payload = read_payload()
    scope = compact(payload.get("scope")) or "subject"
    status = compact(payload.get("status")) or "needs_revision"
    feedback = compact(payload.get("feedback"))
    if scope not in {"subject", "global"}:
        raise SystemExit("scope must be subject or global")
    if status not in VALID_STATUSES:
        raise SystemExit(f"invalid status: {status}")
    if not feedback:
        raise SystemExit("feedback is required")

    index, global_rules, paths = load_state(args.state_dir)
    timestamp = now()
    if scope == "global":
        rule = {
            "rule_id": str(uuid.uuid4()),
            "status": status,
            "feedback": feedback,
            "locks": normalize_memory_items(payload.get("locks", []), "", timestamp),
            "avoid": normalize_memory_items(payload.get("avoid", []), "", timestamp),
            "created_at": timestamp,
        }
        global_rules.setdefault("rules", []).append(rule)
        append_jsonl(paths["runs"], {"event_type": "global_feedback", "timestamp": timestamp, "rule": rule})
        save_state(index, global_rules, paths)
        emit({"recorded": True, "scope": "global", "rule_id": rule["rule_id"]})
        return

    run = target_run(index, payload)
    if run is None:
        raise SystemExit("No video run is available for subject feedback")
    entry = index.get("subjects", {}).get(run["subject_key"])
    if entry is None:
        raise SystemExit("Video subject memory is missing")
    event = {"scope": "subject", "status": status, "feedback": feedback, "timestamp": timestamp}
    run.setdefault("feedback", []).append(event)
    run["status"] = status
    if status != "pending":
        remove_pending(index, run["run_id"])
    locks = normalize_memory_items(payload.get("locks", []), run["run_id"], timestamp)
    avoid = normalize_memory_items(payload.get("avoid", []), run["run_id"], timestamp)
    entry.setdefault("locks", []).extend(locks)
    entry.setdefault("avoid", []).extend(avoid)
    append_jsonl(
        paths["runs"],
        {
            "event_type": "feedback",
            "timestamp": timestamp,
            "run_id": run["run_id"],
            "status": status,
            "feedback": feedback,
            "locks": locks,
            "avoid": avoid,
        },
    )
    save_state(index, global_rules, paths)
    emit(
        {
            "recorded": True,
            "scope": "subject",
            "run_id": run["run_id"],
            "status": status,
            "locks_added": len(locks),
            "avoid_added": len(avoid),
        }
    )


def action_view(args: argparse.Namespace) -> None:
    payload = read_payload()
    subject = payload.get("subject") or {}
    frame = payload.get("frame") or {}
    if not isinstance(subject, dict) or not isinstance(frame, dict):
        raise SystemExit("subject and frame must be JSON objects")
    index, global_rules, _ = load_state(args.state_dir)
    key = subject_key(subject, frame)
    entry = index.get("subjects", {}).get(key)
    if entry is None:
        emit({"subject_key": key, "found": False, "global_rules": global_rules.get("rules", []) if args.include_global else []})
        return
    runs = [index["runs"][run_id] for run_id in entry.get("runs", []) if run_id in index.get("runs", {})]
    if not args.full:
        runs = runs[-args.limit :]
    emit(
        {
            "subject_key": key,
            "found": True,
            "subject": entry.get("subject", {}),
            "locks": entry.get("locks", []),
            "avoid": entry.get("avoid", []),
            "runs": runs,
            "global_rules": global_rules.get("rules", []) if args.include_global else [],
        }
    )


def action_clear(args: argparse.Namespace) -> None:
    index, global_rules, paths = load_state(args.state_dir)
    if args.all:
        run_ids = set(index.get("runs", {}).keys())
        subject_keys = set(index.get("subjects", {}).keys())
    else:
        subject = {"name": args.subject_name, "source": args.subject_source}
        frame = {"fingerprint": args.frame_fingerprint}
        key = subject_key(subject, frame)
        entry = index.get("subjects", {}).get(key)
        run_ids = set(entry.get("runs", [])) if entry else set()
        subject_keys = {key} if entry else set()
    summary = {"subjects": len(subject_keys), "runs": len(run_ids), "dry_run": args.dry_run}
    if args.dry_run:
        emit({"cleared": False, "dry_run": True, "summary": summary})
        return
    if not args.confirmed:
        raise SystemExit("Refusing to clear video memory without --confirmed after explicit user confirmation")
    for key in subject_keys:
        index.get("subjects", {}).pop(key, None)
    for run_id in run_ids:
        index.get("runs", {}).pop(run_id, None)
    index["pending_run_ids"] = [run_id for run_id in pending_run_ids(index) if run_id not in run_ids]
    retained_events = [event for event in read_jsonl(paths["runs"]) if event.get("run_id") not in run_ids]
    temporary = paths["runs"].with_suffix(f"{paths['runs'].suffix}.tmp")
    temporary.parent.mkdir(parents=True, exist_ok=True)
    with temporary.open("w", encoding="utf-8") as handle:
        for event in retained_events:
            handle.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")
    temporary.replace(paths["runs"])
    save_state(index, global_rules, paths)
    emit({"cleared": True, "summary": summary})


def validate_index_schema(payload: Any, path: Path, errors: List[Dict[str, Any]]) -> None:
    if not isinstance(payload, dict):
        errors.append({"file": str(path), "error": "top-level JSON value must be an object"})
        return
    if payload.get("version") != 1:
        errors.append({"file": str(path), "field": "version", "error": "version must be 1"})
    subjects = payload.get("subjects")
    runs = payload.get("runs")
    pending = payload.get("pending_run_ids")
    if not isinstance(subjects, dict):
        errors.append({"file": str(path), "field": "subjects", "error": "subjects must be an object"})
        subjects = {}
    if not isinstance(runs, dict):
        errors.append({"file": str(path), "field": "runs", "error": "runs must be an object"})
        runs = {}
    if not isinstance(pending, list):
        errors.append({"file": str(path), "field": "pending_run_ids", "error": "pending_run_ids must be an array"})
        pending = []

    seen_pending = set()
    for position, run_id in enumerate(pending):
        if not isinstance(run_id, str) or not run_id:
            errors.append({"file": str(path), "field": f"pending_run_ids[{position}]", "error": "pending run id must be a non-empty string"})
            continue
        if run_id in seen_pending:
            errors.append({"file": str(path), "field": "pending_run_ids", "error": f"duplicate pending run id: {run_id}"})
        seen_pending.add(run_id)
        run = runs.get(run_id)
        if not isinstance(run, dict):
            errors.append({"file": str(path), "field": "pending_run_ids", "error": f"dangling pending run id: {run_id}"})
        elif run.get("status") != "pending":
            errors.append({"file": str(path), "field": "pending_run_ids", "error": f"non-pending run referenced: {run_id}"})

    for run_id, run in runs.items():
        if not isinstance(run_id, str) or not isinstance(run, dict):
            errors.append({"file": str(path), "field": "runs", "error": "run entries must map string ids to objects"})
            continue
        if run.get("run_id") != run_id:
            errors.append({"file": str(path), "field": f"runs.{run_id}.run_id", "error": "run_id must match map key"})
        if run.get("status") not in VALID_STATUSES:
            errors.append({"file": str(path), "field": f"runs.{run_id}.status", "error": "invalid run status"})
        if not isinstance(run.get("subject_key"), str) or not run.get("subject_key"):
            errors.append({"file": str(path), "field": f"runs.{run_id}.subject_key", "error": "subject_key must be a non-empty string"})
        if not isinstance(run.get("frame"), dict):
            errors.append({"file": str(path), "field": f"runs.{run_id}.frame", "error": "frame must be an object"})
        if not isinstance(run.get("signature"), dict):
            errors.append({"file": str(path), "field": f"runs.{run_id}.signature", "error": "signature must be an object"})
        if not isinstance(run.get("metadata"), dict):
            errors.append({"file": str(path), "field": f"runs.{run_id}.metadata", "error": "metadata must be an object"})
        if run.get("status") == "pending" and run_id not in seen_pending:
            errors.append({"file": str(path), "field": "pending_run_ids", "error": f"pending run is not indexed: {run_id}"})

    for subject_key_value, entry in subjects.items():
        if not isinstance(subject_key_value, str) or not isinstance(entry, dict):
            errors.append({"file": str(path), "field": "subjects", "error": "subject entries must map string keys to objects"})
            continue
        if not isinstance(entry.get("subject"), dict):
            errors.append({"file": str(path), "field": f"subjects.{subject_key_value}.subject", "error": "subject must be an object"})
        for field in ("runs", "locks", "avoid"):
            if not isinstance(entry.get(field), list):
                errors.append({"file": str(path), "field": f"subjects.{subject_key_value}.{field}", "error": f"{field} must be an array"})
        for run_id in entry.get("runs", []) if isinstance(entry.get("runs"), list) else []:
            if run_id not in runs:
                errors.append({"file": str(path), "field": f"subjects.{subject_key_value}.runs", "error": f"dangling run id: {run_id}"})
            elif runs[run_id].get("subject_key") != subject_key_value:
                errors.append({"file": str(path), "field": f"subjects.{subject_key_value}.runs", "error": f"run belongs to another subject: {run_id}"})


def validate_global_schema(payload: Any, path: Path, errors: List[Dict[str, Any]]) -> None:
    if not isinstance(payload, dict):
        errors.append({"file": str(path), "error": "top-level JSON value must be an object"})
        return
    if payload.get("version") != 1:
        errors.append({"file": str(path), "field": "version", "error": "version must be 1"})
    if not isinstance(payload.get("rules"), list):
        errors.append({"file": str(path), "field": "rules", "error": "rules must be an array"})


def action_doctor(args: argparse.Namespace) -> None:
    paths = state_paths(args.state_dir)
    errors: List[Dict[str, Any]] = []
    files: Dict[str, Dict[str, Any]] = {}

    for label in ("index", "global"):
        path = paths[label]
        details: Dict[str, Any] = {"path": str(path), "exists": path.exists()}
        if path.exists():
            details["bytes"] = path.stat().st_size
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                details["json_type"] = type(payload).__name__
                if label == "index":
                    validate_index_schema(payload, path, errors)
                else:
                    validate_global_schema(payload, path, errors)
            except (OSError, UnicodeError, json.JSONDecodeError) as exc:
                errors.append({"file": str(path), "error": str(exc)})
        files[label] = details

    runs_path = paths["runs"]
    run_details: Dict[str, Any] = {"path": str(runs_path), "exists": runs_path.exists(), "events": 0}
    if runs_path.exists():
        run_details["bytes"] = runs_path.stat().st_size
        try:
            for line_number, line in enumerate(runs_path.read_text(encoding="utf-8").splitlines(), start=1):
                if not line.strip():
                    continue
                try:
                    event = json.loads(line)
                    if not isinstance(event, dict):
                        errors.append({"file": str(runs_path), "line": line_number, "error": "JSONL event must be an object"})
                    run_details["events"] += 1
                except json.JSONDecodeError as exc:
                    errors.append({"file": str(runs_path), "line": line_number, "error": str(exc)})
        except (OSError, UnicodeError) as exc:
            errors.append({"file": str(runs_path), "error": str(exc)})
    files["runs"] = run_details

    emit({"healthy": not errors, "state_dir": str(args.state_dir), "files": files, "errors": errors})
    if errors:
        raise SystemExit(1)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Private video-prompt memory for ip-character-visual-storytelling")
    parser.add_argument("--state-dir", type=Path, default=DEFAULT_STATE_DIR)
    subparsers = parser.add_subparsers(dest="action", required=True)

    prepare = subparsers.add_parser("prepare-video", help="Read private video history and constraints")
    prepare.add_argument("--limit", type=int, default=5)
    prepare.set_defaults(handler=action_prepare)

    finalize = subparsers.add_parser("finalize-video-pending", help="Accept an explicit pending video run")
    finalize_scope = finalize.add_mutually_exclusive_group(required=True)
    finalize_scope.add_argument("--run-id")
    finalize_scope.add_argument("--all-pending", action="store_true")
    finalize.add_argument("--reason", default="implicit_new_video_request")
    finalize.set_defaults(handler=action_finalize_pending)

    generation = subparsers.add_parser("record-video-generation", help="Record a video prompt and enforce variation")
    generation.set_defaults(handler=action_record_generation)

    feedback = subparsers.add_parser("record-video-feedback", help="Store video-specific feedback")
    feedback.set_defaults(handler=action_record_feedback)

    view = subparsers.add_parser("view-video", help="View private video history")
    view.add_argument("--full", action="store_true")
    view.add_argument("--limit", type=int, default=5)
    view.add_argument("--include-global", action="store_true")
    view.set_defaults(handler=action_view)

    clear = subparsers.add_parser("clear-video", help="Clear video memory after explicit confirmation")
    clear.add_argument("--subject-name", default="")
    clear.add_argument("--subject-source", default="")
    clear.add_argument("--frame-fingerprint", default="")
    clear.add_argument("--all", action="store_true")
    clear.add_argument("--dry-run", action="store_true")
    clear.add_argument("--confirmed", action="store_true")
    clear.set_defaults(handler=action_clear)

    doctor = subparsers.add_parser("doctor", help="Validate video memory state without modifying it")
    doctor.set_defaults(handler=action_doctor)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
