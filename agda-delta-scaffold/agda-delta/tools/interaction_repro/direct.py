#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import selectors
import subprocess
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CASE_ROOT = ROOT / "cases"
DEFAULT_FILE = CASE_ROOT / "Verification" / "SourceHash.agda"


def main() -> None:
    parser = argparse.ArgumentParser(description="Naive interaction-json load client that waits for EOF/process exit.")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE)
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

    cmd = f'IOTCM "{target}" None Indirect (Cmd_load "{target}" [])'
    assert proc.stdin is not None
    assert proc.stdout is not None
    proc.stdin.write(cmd + "\n")
    proc.stdin.flush()

    start = time.monotonic()
    lines: list[str] = []
    status = "timeout"
    try:
        while time.monotonic() - start < args.timeout_seconds:
            selector = selectors.DefaultSelector()
            selector.register(proc.stdout, selectors.EVENT_READ)
            events = selector.select(timeout=0.1)
            selector.close()
            if not events:
                continue
            line = proc.stdout.readline()
            if not line:
                status = "eof"
                break
            stripped = line.rstrip("\n")
            if stripped.startswith("JSON> "):
                stripped = stripped[6:]
            if stripped and stripped != "JSON>":
                lines.append(stripped)
        payload = {
            "mode": "direct",
            "target": str(target),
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
