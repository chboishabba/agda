#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DIRECT = ROOT / "direct.py"
DISCIPLINED = ROOT / "disciplined.py"


def _run(script: Path) -> dict[str, object]:
    completed = subprocess.run(
        [sys.executable, str(script)],
        cwd=str(ROOT),
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(completed.stdout)


def main() -> None:
    direct = _run(DIRECT)
    disciplined = _run(DISCIPLINED)
    print(
        json.dumps(
            {
                "benchmark": "interaction_load_response_completion",
                "direct": direct,
                "disciplined": disciplined,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
