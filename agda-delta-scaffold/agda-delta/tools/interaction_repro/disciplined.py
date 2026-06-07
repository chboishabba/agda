#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import queue
import subprocess
import threading
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CASE_ROOT = ROOT / "cases"
DEFAULT_FILE = CASE_ROOT / "Verification" / "SourceHash.agda"


def _read_loop(stdout: object, out: "queue.Queue[str]") -> None:
    assert stdout is not None
    for line in stdout:
        stripped = line.rstrip("\n")
        if stripped == "JSON>":
            continue
        if stripped.startswith("JSON> "):
            stripped = stripped[6:]
        if stripped:
            out.put(stripped)


def main() -> None:
    parser = argparse.ArgumentParser(description="Disciplined interaction-json load client that stops after an idle gap.")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
    parser.add_argument("--idle-seconds", type=float, default=0.4)
    parser.add_argument("--timeout-seconds", type=float, default=10.0)
    args = parser.parse_args()

    target = args.file.resolve()
    proc = subprocess.Popen(
        ["agda", "--interaction-json"],
        cwd=str(CASE_ROOT),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    out: "queue.Queue[str]" = queue.Queue()
    reader = threading.Thread(target=_read_loop, args=(proc.stdout, out), daemon=True)
    reader.start()

    cmd = f'IOTCM "{target}" None Indirect (Cmd_load "{target}" [])'
    assert proc.stdin is not None
    proc.stdin.write(cmd + "\n")
    proc.stdin.flush()

    start = time.monotonic()
    lines: list[str] = []
    status = "idle_batch_complete"
    try:
        while time.monotonic() - start < args.timeout_seconds:
            try:
                line = out.get(timeout=args.idle_seconds)
            except queue.Empty:
                break
            lines.append(line)
        else:
            status = "timeout"

        payload = {
            "mode": "disciplined",
            "target": str(target),
            "idle_seconds": args.idle_seconds,
            "timeout_seconds": args.timeout_seconds,
            "elapsed_s": round(time.monotonic() - start, 3),
            "status": status,
            "line_count": len(lines),
            "first_lines": lines[:6],
        }
        print(json.dumps(payload, indent=2))
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=1)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=1)


if __name__ == "__main__":
    main()
