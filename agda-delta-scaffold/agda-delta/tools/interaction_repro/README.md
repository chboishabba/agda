## interaction_repro

This directory is the current upstream reduction artifact for the interaction-mode finding.

Purpose:

- keep the reproducer small
- avoid the wider `agda-delta` runtime and `zkperf` surfaces
- demonstrate the currently supported claim, and no more

Current claim:

- on the same Agda binary and the same file
- a naive client that waits for the interaction process to terminate after `Cmd_load`
- times out
- while a client that treats a short idle gap as the end of the response batch completes quickly

This is narrower than a compiler-speed claim.

It currently supports an upstream question of the form:

- is EOF/process-exit waiting the wrong client model for `--interaction-json`
- should the protocol expose a clearer machine-readable batch-completion or ready signal
- or should the expected usage pattern be documented more explicitly

Files:

- `cases/Verification/Prelude.agda`
- `cases/Verification/SourceHash.agda`
- `direct.py`
- `disciplined.py`
- `run_benchmark.py`
- `issue.md`

Run:

```bash
python3 tools/interaction_repro/direct.py
python3 tools/interaction_repro/disciplined.py
python3 tools/interaction_repro/run_benchmark.py
```

Expected shape:

- `direct.py` times out after the configured timeout because the interaction process stays alive
- `disciplined.py` returns quickly after the load response batch goes idle

That result is useful only as a protocol/usage artifact.
It does not claim a universal Agda runtime speedup.
