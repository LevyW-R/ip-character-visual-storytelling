#!/usr/bin/env python3
"""Private local memory store for the ip-character-visual-storytelling skill.

Uses only the Python standard library. The skill decides how to interpret
feedback; this utility persists the structured result and enforces history
constraints deterministically.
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
SIGNATURE_FIELDS = (
    "support_team",
    "fixture",
    "scoreboard",
    "expression",
    "action",
    "prop_ability",
    "outfit_integration",
    "fan_element",
)
VALID_STATUSES = {"pending", "accepted", "needs_revision", "rejected"}


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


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
        "index": state_dir / "index.json",
        "global": state_dir / "global.json",
        "runs": state_dir / "runs.jsonl",
    }


def empty_index() -> Dict[str, Any]:
    return {"version": 1, "characters": {}, "runs": {}, "pending_run_ids": []}


def empty_global() -> Dict[str, Any]:
    return {"version": 1, "rules": []}


def load_state(state_dir: Path) -> Tuple[Dict[str, Any], Dict[str, Any], Dict[str, Path]]:
    paths = state_paths(state_dir)
    index = load_json(paths["index"], empty_index())
    if "pending_run_ids" not in index:
        legacy_pending = index.get("last_pending_run_id")
        index["pending_run_ids"] = [legacy_pending] if legacy_pending else []
    global_rules = load_json(paths["global"], empty_global())
    return index, global_rules, paths


def pending_run_ids(index: Dict[str, Any]) -> List[str]:
    runs = index.get("runs", {})
    pending = index.setdefault("pending_run_ids", [])
    valid: List[str] = []
    seen = set()
    for run_id in pending:
        if run_id not in seen and runs.get(run_id, {}).get("status") == "pending":
            valid.append(run_id)
            seen.add(run_id)
    for run_id, run in runs.items():
        if run.get("status") == "pending" and run_id not in seen:
            valid.append(run_id)
            seen.add(run_id)
    index["pending_run_ids"] = valid
    return index["pending_run_ids"]


def remove_pending_run(index: Dict[str, Any], run_id: str) -> None:
    index["pending_run_ids"] = [pending_id for pending_id in pending_run_ids(index) if pending_id != run_id]


def save_state(index: Dict[str, Any], global_rules: Dict[str, Any], paths: Dict[str, Path]) -> None:
    atomic_write(paths["index"], index)
    atomic_write(paths["global"], global_rules)


def normalize(value: Any) -> str:
    return " ".join(str(value or "").strip().casefold().split())


def character_key(character: Dict[str, Any]) -> str:
    explicit = normalize(character.get("id"))
    if explicit:
        return explicit
    source = normalize(character.get("source"))
    name = normalize(character.get("name"))
    if not name:
        raise SystemExit("character.name is required")
    return f"{source}::{name}" if source else name


def ensure_character(index: Dict[str, Any], character: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
    key = character_key(character)
    characters = index.setdefault("characters", {})
    entry = characters.get(key)
    if entry is None:
        entry = {
            "character": {
                "name": character.get("name", ""),
                "source": character.get("source", ""),
                "english_name": character.get("english_name", ""),
                "aliases": list(character.get("aliases", [])),
            },
            "runs": [],
            "locks": [],
            "avoid": [],
            "latest_run_id": None,
        }
        characters[key] = entry
    else:
        for field in ("name", "source", "english_name"):
            if character.get(field):
                entry.setdefault("character", {})[field] = character[field]
        aliases = entry.setdefault("character", {}).setdefault("aliases", [])
        for alias in character.get("aliases", []):
            if alias and alias not in aliases:
                aliases.append(alias)
    return key, entry


def read_payload() -> Dict[str, Any]:
    try:
        payload = json.load(sys.stdin)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Expected JSON payload on stdin: {exc}")
    if not isinstance(payload, dict):
        raise SystemExit("Expected JSON object payload on stdin")
    return payload


def emit(payload: Dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def compact_note(value: Any) -> str:
    return " ".join(str(value or "").strip().split())


def normalize_signature(signature: Dict[str, Any]) -> Dict[str, str]:
    return {field: compact_note(signature.get(field, "")) for field in SIGNATURE_FIELDS}


def signature_difference(previous: Dict[str, Any], current: Dict[str, Any]) -> List[str]:
    previous_normalized = normalize_signature(previous)
    current_normalized = normalize_signature(current)
    return [field for field in SIGNATURE_FIELDS if previous_normalized[field] != current_normalized[field]]


def signature_key(signature: Dict[str, Any]) -> str:
    return json.dumps(normalize_signature(signature), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def latest_character_run(index: Dict[str, Any], character_entry: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    run_id = character_entry.get("latest_run_id")
    return index.get("runs", {}).get(run_id) if run_id else None


def action_prepare(args: argparse.Namespace) -> None:
    payload = read_payload()
    character = payload.get("character", {})
    index, global_rules, _ = load_state(args.state_dir)
    key = character_key(character)
    entry = index.get("characters", {}).get(key)
    runs = index.get("runs", {})
    recent: List[Dict[str, Any]] = []
    if entry:
        for run_id in entry.get("runs", [])[-args.limit :]:
            run = runs.get(run_id)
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
            "character_key": key,
            "character_memory": {
                "locks": entry.get("locks", []) if entry else [],
                "avoid": entry.get("avoid", []) if entry else [],
                "latest_run": latest_character_run(index, entry) if entry else None,
                "recent_runs": recent,
            },
            "global_rules": global_rules.get("rules", []),
            "pending_run_ids": pending_run_ids(index),
            "variation_fields": list(SIGNATURE_FIELDS),
            "minimum_changed_fields": 4,
        }
    )


def action_finalize_pending(args: argparse.Namespace) -> None:
    index, global_rules, paths = load_state(args.state_dir)
    run_ids = list(pending_run_ids(index)) if args.all_pending else [args.run_id]
    if not run_ids:
        emit({"updated": False, "reason": "no_pending_run"})
        return
    updated_runs: List[str] = []
    for run_id in run_ids:
        run = index.get("runs", {}).get(run_id)
        if not run:
            raise SystemExit(f"Unknown run_id: {run_id}")
        if run.get("status") != "pending":
            continue
        timestamp = now()
        run["status"] = "accepted"
        run["accepted_at"] = timestamp
        run["acceptance_reason"] = args.reason
        remove_pending_run(index, run_id)
        append_jsonl(
            paths["runs"],
            {"event_type": "status", "event_id": str(uuid.uuid4()), "timestamp": timestamp, "run_id": run_id, "status": "accepted", "reason": args.reason},
        )
        updated_runs.append(run_id)
    save_state(index, global_rules, paths)
    emit({"updated": bool(updated_runs), "run_ids": updated_runs, "status": "accepted", "reason": args.reason})


def action_record_generation(args: argparse.Namespace) -> None:
    payload = read_payload()
    character = payload.get("character", {})
    prompt = payload.get("prompt")
    signature = payload.get("signature", {})
    if not isinstance(prompt, str) or not prompt.strip():
        raise SystemExit("prompt is required")
    if not isinstance(signature, dict):
        raise SystemExit("signature must be an object")

    index, global_rules, paths = load_state(args.state_dir)
    key, entry = ensure_character(index, character)
    previous = latest_character_run(index, entry)
    normalized_signature = normalize_signature(signature)
    changed_fields: List[str] = list(SIGNATURE_FIELDS)
    if previous:
        changed_fields = signature_difference(previous.get("signature", {}), normalized_signature)
        if signature_key(previous.get("signature", {})) == signature_key(normalized_signature):
            raise SystemExit("Duplicate signature: the new prompt repeats the latest character version")
        override = compact_note(payload.get("variation_override_reason"))
        if len(changed_fields) < 4 and not override:
            raise SystemExit(
                f"Insufficient variation: changed {len(changed_fields)} fields ({', '.join(changed_fields) or 'none'}); at least 4 required"
            )

    run_id = str(uuid.uuid4())
    timestamp = now()
    run = {
        "run_id": run_id,
        "character_key": key,
        "status": "pending",
        "created_at": timestamp,
        "signature": normalized_signature,
        "changed_fields_from_previous": changed_fields,
        "variation_override_reason": compact_note(payload.get("variation_override_reason")),
        "metadata": payload.get("metadata", {}),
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
            "character_key": key,
            "character": entry["character"],
            "prompt": prompt,
            "signature": normalized_signature,
            "metadata": payload.get("metadata", {}),
        },
    )
    save_state(index, global_rules, paths)
    emit({"recorded": True, "run_id": run_id, "status": "pending", "changed_fields": changed_fields})


def target_run(index: Dict[str, Any], payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    run_id = payload.get("run_id") or (pending_run_ids(index)[-1] if pending_run_ids(index) else None)
    if run_id:
        run = index.get("runs", {}).get(run_id)
        if not run:
            raise SystemExit(f"Unknown run_id: {run_id}")
        return run
    character = payload.get("character")
    if isinstance(character, dict):
        entry = index.get("characters", {}).get(character_key(character))
        if entry:
            return latest_character_run(index, entry)
    return None


def normalize_memory_items(items: Iterable[Any], run_id: Optional[str], timestamp: str) -> List[Dict[str, str]]:
    normalized: List[Dict[str, str]] = []
    for item in items:
        if isinstance(item, str):
            note = compact_note(item)
            dimension = "general"
        elif isinstance(item, dict):
            note = compact_note(item.get("note"))
            dimension = compact_note(item.get("dimension")) or "general"
        else:
            continue
        if note:
            normalized.append({"dimension": dimension, "note": note, "source_run_id": run_id or "", "created_at": timestamp})
    return normalized


def action_record_feedback(args: argparse.Namespace) -> None:
    payload = read_payload()
    scope = payload.get("scope", "character")
    status = payload.get("status")
    feedback = compact_note(payload.get("feedback"))
    if scope not in {"character", "global"}:
        raise SystemExit("scope must be character or global")
    if status not in VALID_STATUSES - {"pending"}:
        raise SystemExit("status must be accepted, needs_revision, or rejected")
    if not feedback:
        raise SystemExit("feedback is required")

    index, global_rules, paths = load_state(args.state_dir)
    timestamp = now()
    run = target_run(index, payload)
    run_id = run.get("run_id") if run else None
    locks = normalize_memory_items(payload.get("locks", []), run_id, timestamp)
    avoids = normalize_memory_items(payload.get("avoid", []), run_id, timestamp)

    if scope == "global":
        rule_id = str(uuid.uuid4())
        rule = {
            "rule_id": rule_id,
            "status": status,
            "feedback": feedback,
            "locks": locks,
            "avoid": avoids,
            "source_run_id": run_id or "",
            "created_at": timestamp,
        }
        global_rules.setdefault("rules", []).append(rule)
        if run:
            run.setdefault("feedback", []).append({"scope": "global", "status": status, "feedback": feedback, "timestamp": timestamp})
        append_jsonl(
            paths["runs"],
            {"event_type": "feedback", "event_id": str(uuid.uuid4()), "timestamp": timestamp, "scope": "global", "run_id": run_id, "status": status, "feedback": feedback, "locks": locks, "avoid": avoids},
        )
        save_state(index, global_rules, paths)
        emit({"recorded": True, "scope": "global", "rule_id": rule_id, "run_id": run_id})
        return

    character = payload.get("character")
    if not isinstance(character, dict):
        if run:
            character_key_value = run["character_key"]
            entry = index["characters"][character_key_value]
        else:
            raise SystemExit("character is required for character-scoped feedback without a target run")
    else:
        character_key_value, entry = ensure_character(index, character)
    if run is None:
        run = latest_character_run(index, entry)
        run_id = run.get("run_id") if run else None
    if run:
        run["status"] = status
        run["feedback"].append({"scope": "character", "status": status, "feedback": feedback, "timestamp": timestamp, "locks": locks, "avoid": avoids})
        remove_pending_run(index, run["run_id"])
    entry.setdefault("locks", []).extend(locks)
    if status != "accepted":
        entry.setdefault("avoid", []).extend(avoids)
    append_jsonl(
        paths["runs"],
        {"event_type": "feedback", "event_id": str(uuid.uuid4()), "timestamp": timestamp, "scope": "character", "character_key": character_key_value, "run_id": run_id, "status": status, "feedback": feedback, "locks": locks, "avoid": avoids},
    )
    save_state(index, global_rules, paths)
    emit({"recorded": True, "scope": "character", "character_key": character_key_value, "run_id": run_id, "status": status, "locks_added": len(locks), "avoid_added": len(avoids)})


def action_revise_generation(args: argparse.Namespace) -> None:
    payload = read_payload()
    run_id = compact_note(payload.get("run_id"))
    prompt = payload.get("prompt")
    if not run_id:
        raise SystemExit("run_id is required")
    if not isinstance(prompt, str) or not prompt.strip():
        raise SystemExit("prompt is required")
    index, global_rules, paths = load_state(args.state_dir)
    if run_id not in index.get("runs", {}):
        raise SystemExit(f"Unknown run_id: {run_id}")
    timestamp = now()
    append_jsonl(
        paths["runs"],
        {
            "event_type": "prompt_revision",
            "event_id": str(uuid.uuid4()),
            "timestamp": timestamp,
            "run_id": run_id,
            "prompt": prompt,
            "reason": compact_note(payload.get("reason")) or "pre_delivery_prompt_correction",
        },
    )
    save_state(index, global_rules, paths)
    emit({"revised": True, "run_id": run_id, "timestamp": timestamp})


def prompt_for_run(events: List[Dict[str, Any]], run_id: str) -> Optional[str]:
    for event in reversed(events):
        if event.get("event_type") in {"generation", "prompt_revision"} and event.get("run_id") == run_id:
            return event.get("prompt")
    return None


def action_view(args: argparse.Namespace) -> None:
    payload = read_payload()
    character = payload.get("character", {})
    index, global_rules, paths = load_state(args.state_dir)
    key = character_key(character)
    entry = index.get("characters", {}).get(key)
    if not entry:
        emit({"found": False, "character_key": key, "global_rules": global_rules.get("rules", []) if args.include_global else []})
        return
    events = read_jsonl(paths["runs"])
    history: List[Dict[str, Any]] = []
    for run_id in entry.get("runs", [])[-args.limit :]:
        run = copy.deepcopy(index["runs"].get(run_id, {}))
        if args.full:
            run["prompt"] = prompt_for_run(events, run_id)
        history.append(run)
    emit(
        {
            "found": True,
            "character_key": key,
            "character": entry.get("character", {}),
            "locks": entry.get("locks", []),
            "avoid": entry.get("avoid", []),
            "history": history,
            "global_rules": global_rules.get("rules", []) if args.include_global else [],
        }
    )


def action_clear(args: argparse.Namespace) -> None:
    index, global_rules, paths = load_state(args.state_dir)
    events = read_jsonl(paths["runs"])
    if args.all:
        run_ids = set(index.get("runs", {}).keys())
        character_keys = set(index.get("characters", {}).keys())
    else:
        if not args.character_name:
            raise SystemExit("--character-name and --character-source are required unless --all is set")
        key = character_key({"name": args.character_name, "source": args.character_source})
        entry = index.get("characters", {}).get(key)
        if not entry:
            emit({"cleared": False, "reason": "character_not_found", "character_key": key})
            return
        run_ids = set(entry.get("runs", []))
        character_keys = {key}
    summary = {"characters": len(character_keys), "runs": len(run_ids), "events": sum(1 for event in events if event.get("run_id") in run_ids or event.get("character_key") in character_keys)}
    if args.dry_run:
        emit({"cleared": False, "dry_run": True, "summary": summary})
        return
    if not args.confirmed:
        raise SystemExit("Refusing to clear image memory without --confirmed after explicit user confirmation")
    retained_events = [event for event in events if event.get("run_id") not in run_ids and event.get("character_key") not in character_keys]
    for run_id in run_ids:
        index.get("runs", {}).pop(run_id, None)
    for key in character_keys:
        index.get("characters", {}).pop(key, None)
    for run_id in run_ids:
        remove_pending_run(index, run_id)
    temporary = paths["runs"].with_suffix(".jsonl.tmp")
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
    characters = payload.get("characters")
    runs = payload.get("runs")
    pending = payload.get("pending_run_ids")
    if not isinstance(characters, dict):
        errors.append({"file": str(path), "field": "characters", "error": "characters must be an object"})
        characters = {}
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
        if not isinstance(run.get("character_key"), str) or not run.get("character_key"):
            errors.append({"file": str(path), "field": f"runs.{run_id}.character_key", "error": "character_key must be a non-empty string"})
        if not isinstance(run.get("signature"), dict):
            errors.append({"file": str(path), "field": f"runs.{run_id}.signature", "error": "signature must be an object"})
        if run.get("status") == "pending" and run_id not in seen_pending:
            errors.append({"file": str(path), "field": "pending_run_ids", "error": f"pending run is not indexed: {run_id}"})

    for character_key_value, entry in characters.items():
        if not isinstance(character_key_value, str) or not isinstance(entry, dict):
            errors.append({"file": str(path), "field": "characters", "error": "character entries must map string keys to objects"})
            continue
        if not isinstance(entry.get("character"), dict):
            errors.append({"file": str(path), "field": f"characters.{character_key_value}.character", "error": "character must be an object"})
        for field in ("runs", "locks", "avoid"):
            if not isinstance(entry.get(field), list):
                errors.append({"file": str(path), "field": f"characters.{character_key_value}.{field}", "error": f"{field} must be an array"})
        for run_id in entry.get("runs", []) if isinstance(entry.get("runs"), list) else []:
            if run_id not in runs:
                errors.append({"file": str(path), "field": f"characters.{character_key_value}.runs", "error": f"dangling run id: {run_id}"})
            elif runs[run_id].get("character_key") != character_key_value:
                errors.append({"file": str(path), "field": f"characters.{character_key_value}.runs", "error": f"run belongs to another character: {run_id}"})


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
    parser = argparse.ArgumentParser(description="Private memory store for ip-character-visual-storytelling")
    parser.add_argument("--state-dir", type=Path, default=DEFAULT_STATE_DIR)
    subparsers = parser.add_subparsers(dest="action", required=True)

    prepare = subparsers.add_parser("prepare", help="Read memory and variation constraints")
    prepare.add_argument("--limit", type=int, default=5)
    prepare.set_defaults(handler=action_prepare)

    finalize = subparsers.add_parser("finalize-pending", help="Mark an explicit pending run as accepted")
    finalize_scope = finalize.add_mutually_exclusive_group(required=True)
    finalize_scope.add_argument("--run-id")
    finalize_scope.add_argument("--all-pending", action="store_true")
    finalize.add_argument("--reason", default="implicit_new_generation_request")
    finalize.set_defaults(handler=action_finalize_pending)

    generation = subparsers.add_parser("record-generation", help="Append a generated prompt and enforce variation")
    generation.set_defaults(handler=action_record_generation)

    feedback = subparsers.add_parser("record-feedback", help="Store classified feedback")
    feedback.set_defaults(handler=action_record_feedback)

    revision = subparsers.add_parser("revise-generation", help="Append a corrected prompt revision for a run")
    revision.set_defaults(handler=action_revise_generation)

    view = subparsers.add_parser("view", help="View character memory")
    view.add_argument("--full", action="store_true")
    view.add_argument("--limit", type=int, default=5)
    view.add_argument("--include-global", action="store_true")
    view.set_defaults(handler=action_view)

    clear = subparsers.add_parser("clear", help="Clear character memory after user confirmation")
    clear.add_argument("--character-name")
    clear.add_argument("--character-source", default="")
    clear.add_argument("--all", action="store_true")
    clear.add_argument("--dry-run", action="store_true")
    clear.add_argument("--confirmed", action="store_true")
    clear.set_defaults(handler=action_clear)

    doctor = subparsers.add_parser("doctor", help="Validate memory state without modifying it")
    doctor.set_defaults(handler=action_doctor)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
