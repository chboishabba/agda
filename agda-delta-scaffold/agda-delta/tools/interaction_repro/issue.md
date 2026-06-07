## Title

`--interaction-json`: naive EOF/process-exit waiting after `Cmd_load` times out, while idle-gap batch completion returns quickly

## Summary

On a small reproducing file, two minimal `agda --interaction-json` clients differ only in how they decide that the response to `Cmd_load` is finished:

- a naive client waits for EOF or process exit
- a disciplined client stops after a short idle gap in the output stream

With the same Agda binary and the same file:

- the EOF/process-exit client times out
- the idle-gap client returns quickly with the expected load response batch

## Reproducer

Files:

- `tools/interaction_repro/cases/Verification/Prelude.agda`
- `tools/interaction_repro/cases/Verification/SourceHash.agda`

Scripts:

- `tools/interaction_repro/direct.py`
- `tools/interaction_repro/disciplined.py`
- `tools/interaction_repro/run_benchmark.py`

Commands:

```bash
python3 tools/interaction_repro/direct.py
python3 tools/interaction_repro/disciplined.py
python3 tools/interaction_repro/run_benchmark.py
```

## Observed behavior

- `direct.py` waits for process termination after sending:
  - `IOTCM "<file>" None Indirect (Cmd_load "<file>" [])`
- because the interaction process stays alive, this times out even though load output is emitted

- `disciplined.py` sends the same command
- but treats a short idle gap as the end of the current response batch
- it returns quickly and captures the short `Cmd_load` output batch

## Narrow question

Is the intended client contract for `--interaction-json` that:

- clients must infer response-batch completion from the stream and not wait for EOF/process exit

If so, would it be useful to document that more explicitly or to expose a clearer machine-readable batch-completion or ready signal?

## Scope note

This issue does not claim a compiler speedup and does not propose upstreaming the wider Python scaffold.
It is only a minimal protocol/usage reproducer extracted from the broader benchmark work.

## Current measured output on the copied `Verification/SourceHash.agda` case

`python3 tools/interaction_repro/run_benchmark.py` currently reports:

- direct:
  - `elapsed_s: 10.096`
  - `status: timeout`
  - `line_count: 4`
- disciplined:
  - `elapsed_s: 0.47`
  - `status: idle_batch_complete`
  - `line_count: 3`
