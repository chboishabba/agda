#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import shlex
import subprocess
import sys
import time
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from agda_delta.file_graph import parse_agda_file

STATE_VERSION = "1"
FINGERPRINT_VERSION = "sha256-v1"
SNAPSHOT_VERSION = "1"
SCANNER_VERSION = "agda_delta.file_graph:v1"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_path(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def file_fingerprint(path: Path, root: Path) -> dict[str, Any]:
    stat = path.stat()
    content = path.read_bytes()
    digest = sha256_bytes(content)
    rel = normalize_path(path, root)
    key_material = f"{rel}\x00{stat.st_size}\x00{stat.st_mtime_ns}\x00{digest}".encode("utf-8")
    return {
        "format_version": STATE_VERSION,
        "fingerprint_version": FINGERPRINT_VERSION,
        "file_path": rel,
        "file_size": stat.st_size,
        "mtime_ns": stat.st_mtime_ns,
        "sha256": digest,
        "file_fingerprint": sha256_bytes(key_material),
    }


def resolve_import_path(module_name: str, target_root: Path) -> Path | None:
    candidate = target_root / Path(*module_name.split(".")).with_suffix(".agda")
    return candidate if candidate.exists() else None


def dependency_snapshot(target: Path, target_root: Path, command_key: str) -> tuple[dict[str, Any], str]:
    entry = parse_agda_file(target_root, target)
    edges: list[dict[str, Any]] = []
    resolved = True
    for module_name in entry.imports:
        dep_path = resolve_import_path(module_name, target_root)
        if dep_path is None:
            resolved = False
            continue
        fp = file_fingerprint(dep_path, target_root)
        edges.append(
            {
                "path": fp["file_path"],
                "sha256": fp["sha256"],
                "mtime_ns": fp["mtime_ns"],
                "size": fp["file_size"],
            }
        )
    edges.sort(key=lambda item: item["path"])
    snapshot = {
        "target_file": normalize_path(target, target_root),
        "snapshot_version": SNAPSHOT_VERSION,
        "generated_at_iso": utc_now(),
        "command_key": command_key,
        "import_edges": edges,
        "resolved": resolved,
        "scanner_version": SCANNER_VERSION,
    }
    stable_snapshot = {
        "target_file": snapshot["target_file"],
        "snapshot_version": snapshot["snapshot_version"],
        "command_key": snapshot["command_key"],
        "import_edges": snapshot["import_edges"],
        "resolved": snapshot["resolved"],
        "scanner_version": snapshot["scanner_version"],
    }
    snapshot_hash = sha256_bytes(json.dumps(stable_snapshot, sort_keys=True, separators=(",", ":")).encode("utf-8"))
    return snapshot, snapshot_hash


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def canonical_command_payload(args: argparse.Namespace) -> dict[str, Any]:
    if args.command_json:
        payload = json.loads(args.command_json.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            return {"argv": payload}
        if isinstance(payload, dict):
            return payload
        raise SystemExit("command-json must be a JSON array or object")
    if not args.command:
        raise SystemExit("either --command or --command-json is required")
    return {"argv": shlex.split(args.command)}


def normalize_command_payload(payload: dict[str, Any], target_root: Path) -> dict[str, Any]:
    argv = payload.get("argv")
    if not isinstance(argv, list) or not argv or not all(isinstance(item, str) for item in argv):
        raise SystemExit("command payload must contain a non-empty string argv array")
    env = payload.get("env")
    env_map: dict[str, str] = {}
    if env is not None:
        if not isinstance(env, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in env.items()):
            raise SystemExit("command payload env must be a string:string object")
        env_map = dict(sorted(env.items()))
    cwd = payload.get("cwd")
    normalized_cwd = normalize_path((target_root / cwd).resolve(), target_root) if isinstance(cwd, str) else "."
    return {"argv": argv, "env": env_map, "cwd": normalized_cwd}


def command_key(payload: dict[str, Any]) -> str:
    return sha256_bytes(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def build_run_id(target_rel: str, cmd_key: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{stamp}-{sha256_bytes(f'{target_rel}:{cmd_key}'.encode('utf-8'))[:12]}"


def previous_entry(state: dict[str, Any], target_rel: str, cmd_key: str) -> dict[str, Any] | None:
    entries = state.get("entries", {})
    target_entries = entries.get(target_rel, {})
    entry = target_entries.get(cmd_key)
    return entry if isinstance(entry, dict) else None


def ensure_state_shape(state: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(state, dict):
        return {"state_version": STATE_VERSION, "entries": {}}
    if state.get("state_version") != STATE_VERSION:
        return {"state_version": STATE_VERSION, "entries": {}}
    if not isinstance(state.get("entries"), dict):
        state["entries"] = {}
    return state


def decide(args: argparse.Namespace, target_fp: dict[str, Any], dep_snapshot_hash: str, dep_snapshot: dict[str, Any], state: dict[str, Any], cmd_key: str) -> tuple[str, str, dict[str, Any] | None]:
    if args.force:
        return "executed", "forced", None
    if not dep_snapshot["resolved"]:
        return "executed", "invalidation_error", None
    prev = previous_entry(state, target_fp["file_path"], cmd_key)
    if prev is None:
        return "executed", "cold", None
    if prev.get("schema_version") != STATE_VERSION:
        return "executed", "stale_state", prev
    if prev.get("command_key") != cmd_key:
        return "executed", "command_changed", prev
    if prev.get("file_fingerprint") != target_fp["file_fingerprint"]:
        return "executed", "file_changed", prev
    if prev.get("dep_snapshot_hash") != dep_snapshot_hash:
        return "executed", "dep_changed", prev
    if prev.get("last_status") != "success":
        return "executed", "cache_miss", prev
    if prev.get("deterministic") is not True:
        return "executed", "cache_miss", prev
    return "skipped", "cache_hit", prev


def execute_command(payload: dict[str, Any], target_root: Path, timeout_seconds: float | None) -> tuple[int, str, str, float]:
    argv = [str(item) for item in payload["argv"]]
    env = os.environ.copy()
    env.update(payload["env"])
    cwd = target_root if payload["cwd"] == "." else (target_root / payload["cwd"]).resolve()
    start = time.monotonic()
    completed = subprocess.run(
        argv,
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
        check=False,
    )
    elapsed = round(time.monotonic() - start, 3)
    return completed.returncode, completed.stdout, completed.stderr, elapsed


def persist_entry(state: dict[str, Any], target_rel: str, cmd_key: str, entry: dict[str, Any]) -> None:
    entries = state.setdefault("entries", {})
    target_entries = entries.setdefault(target_rel, {})
    target_entries[cmd_key] = entry


def main() -> None:
    parser = argparse.ArgumentParser(description="File-level incremental wrapper for a fixed Agda benchmark command")
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--command")
    parser.add_argument("--command-json", type=Path)
    parser.add_argument("--cache-dir", type=Path, default=Path(".agda-incremental-cache"))
    parser.add_argument("--state-file", type=Path)
    parser.add_argument("--target-root", type=Path, default=Path("."))
    parser.add_argument("--timeout-seconds", type=float)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--plan", action="store_true")
    args = parser.parse_args()

    target_root = args.target_root.resolve()
    target = args.target.resolve()
    cache_dir = args.cache_dir.resolve()
    cache_dir.mkdir(parents=True, exist_ok=True)
    state_file = args.state_file.resolve() if args.state_file else (cache_dir / "state.json")
    runs_dir = cache_dir / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)

    payload = normalize_command_payload(canonical_command_payload(args), target_root)
    cmd_key = command_key(payload)
    target_fp = file_fingerprint(target, target_root)
    dep_snapshot, dep_snapshot_hash = dependency_snapshot(target, target_root, cmd_key)
    state = ensure_state_shape(load_json(state_file, {"state_version": STATE_VERSION, "entries": {}}))

    decision, reason, prev = decide(args, target_fp, dep_snapshot_hash, dep_snapshot, state, cmd_key)
    run_id = build_run_id(target_fp["file_path"], cmd_key)
    record: dict[str, Any] = {
        "run_id": run_id,
        "target_file": target_fp["file_path"],
        "command_key": cmd_key,
        "decision": decision,
        "cached": decision == "skipped",
        "cache_hit": reason == "cache_hit",
        "reason": reason,
        "elapsed_s": 0.0,
        "result": None,
        "artifacts": [],
        "timestamp_utc": utc_now(),
        "policy_surface": "file_level_incremental_v1",
    }

    if args.plan:
        record["planned"] = True
        if args.json:
            print(json.dumps(record, indent=2))
        else:
            print(record)
        return

    if decision == "skipped":
        record["result"] = prev.get("result") if prev else None
        record["artifacts"] = prev.get("artifacts", []) if prev else []
        if args.json:
            print(json.dumps(record, indent=2))
        else:
            print(record)
        return

    summary_path = runs_dir / f"{run_id}.json"
    dep_path = runs_dir / f"{run_id}.deps.json"
    dep_path.write_text(json.dumps(dep_snapshot, indent=2), encoding="utf-8")

    try:
        returncode, stdout, stderr, elapsed = execute_command(payload, target_root, args.timeout_seconds)
        summary = {
            "run_id": run_id,
            "target_file": target_fp["file_path"],
            "command": payload,
            "returncode": returncode,
            "stdout": stdout,
            "stderr": stderr,
            "elapsed_s": elapsed,
            "timestamp_utc": utc_now(),
        }
        summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        record["elapsed_s"] = elapsed
        record["artifacts"] = [str(summary_path), str(dep_path)]
        result_payload = json.loads(stdout) if stdout.strip() else None
        record["result"] = result_payload
        last_status = "success" if returncode == 0 else "failure"
        deterministic = returncode == 0
    except subprocess.TimeoutExpired as exc:
        summary = {
            "run_id": run_id,
            "target_file": target_fp["file_path"],
            "command": payload,
            "returncode": None,
            "stdout": exc.stdout,
            "stderr": exc.stderr,
            "elapsed_s": round(args.timeout_seconds or 0.0, 3),
            "timestamp_utc": utc_now(),
            "timeout": True,
        }
        summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        record["elapsed_s"] = round(args.timeout_seconds or 0.0, 3)
        record["reason"] = "timeout"
        record["artifacts"] = [str(summary_path), str(dep_path)]
        record["result"] = None
        last_status = "failure"
        deterministic = False

    persist_entry(
        state,
        target_fp["file_path"],
        cmd_key,
        {
            "schema_version": STATE_VERSION,
            "command_key": cmd_key,
            "file_fingerprint": target_fp["file_fingerprint"],
            "dep_snapshot_hash": dep_snapshot_hash,
            "result_summary_path": str(summary_path),
            "last_status": last_status,
            "last_run_id": run_id,
            "recorded_at": utc_now(),
            "result": record["result"],
            "artifacts": record["artifacts"],
            "deterministic": deterministic,
        },
    )
    state_file.write_text(json.dumps(state, indent=2), encoding="utf-8")

    if args.json:
        print(json.dumps(record, indent=2))
    else:
        print(record)


if __name__ == "__main__":
    main()
