# agda-delta

Incremental Agda experimentation scaffold with:
- deterministic acceptance boundary
- Δ-cone scheduler
- divergence/cycle guards
- goal index
- rewrite DB
- autonomous prover loop
- project-level file graph traversal
- multi-goal prioritisation
- deterministic learning from trace history

## Prioritized roadmap
- Keep the upstream reduction narrow: maintain the minimal interaction reproducer and avoid broad Agda-repo claims.
- Separate orchestration wins from semantic-cost wins.
- Prototype incremental checking outside Agda before attempting deep kernel work.
- Design a sound normalization-cache key before implementing cache reuse.
- Preserve deterministic project traversal, advisory learning semantics, and explicit contracts on canonical surfaces.

Details live in [`ROADMAP.md`](ROADMAP.md).

## Constraints
- Learned/neural components are advisory only.
- Agda remains the deterministic truth/acceptance engine.
- Proposal -> replay -> promote boundary must be preserved.
- Trace learning may reorder candidates, but it may not promote results on its own.

## Contracts

### Invariants
- Agda is the sole acceptance boundary.
- `solve_project` uses all-files-success semantics.
- Project traversal and candidate ordering are deterministic for fixed source and trace inputs.
- Guard stops must be explainable from recorded state.

### Preconditions
- `agda` is installed and supports `--interaction-json`.
- `--project` points to an existing root containing `.agda` files.
- `data/` is writable when trace or index persistence is active.
- Goal parsing depends on the current Agda JSON interaction payload shape.

### Postconditions
- Runs emit trace data sufficient to explain project/file outcomes.
- Each CLI run writes to its own trace file by default, or to an explicit `--trace-path` when supplied.
- Each CLI run also emits a run-scoped live witness bundle with codec-stable `zkperf_sample_trace.json`, plus `agda_trace.jsonl`, `agda_machine_witness.json`, `compact.json`, `roundtrip.json`, `stats.json`, and `manifest.json`.
- `stats.json` and `manifest.json` expose stable run-level RSS summaries derived from emitted trace rows.
- Optional environment budget `AGDA_DELTA_RSS_MB_BUDGET` marks bundle-level memory nonconformance through `rss_budget_mb` and `rss_budget_exceeded`.
- Interaction startup failure is surfaced explicitly.
- Ranking remains deterministic under cold-start or sparse trace history.
- Promotion targets the selected goal identity, not a heuristic-first hole position.
- Accepted promotion requires disappearance of the targeted goal id after replay.
- Accepted and replayed attempts carry goal ranges sourced from Agda's interaction metadata.
- The scaffold may stop without promotion, but it must not silently cross the acceptance boundary.

## Current implementation status
- `autoprove.py` supports single-file runs and `--project` traversal.
- `file_graph.py` scans `.agda` files and solves them in import/dependency order.
- `goal_index.py` can rebuild a lemma index from a whole project tree.
- `learning.py` ranks candidates from prior trace outcomes using deterministic sorting.
- `trace_summary.py` summarizes isolated run traces for operator review.
- `scripts/export-zkperf-agda.py` is a thin wrapper over the live runtime witness bundle and can hand that bundle off to the sibling `zkperf` HF publisher.
- `scripts/export-zkperf-agda.py` derives stable HF dataset paths from the target plus `run_id` when no explicit HF path is supplied.
- `scripts/check-live-zkperf-roundtrip.py` is the narrow regression gate for the live `zkperf` bundle contract.
- The refine/replay path replays real `Cmd_give` commands through Agda and promotes only on replay-confirmed state change in a shadow workspace.
- Promotion now targets the selected goal identity through Agda's native JSON goal/range metadata.
- Trace records carry before/after goal-id sets and restart/mutation facts for accepted and rejected replay attempts.
- Trace records are run-scoped through `run_id` and isolated trace paths.
- Live witness bundles keep the `zkperf` sample-trace surface codec-stable and write richer Agda-specific state-machine annotations to `agda_machine_witness.json`.
- Live witness bundles also summarize memory telemetry at bundle level through RSS fields in `stats.json` and `manifest.json`.
- When `AGDA_DELTA_RSS_MB_BUDGET` is set, live witness bundles also expose whether peak RSS exceeded that threshold.
- HF publication refuses bundles whose `zkperf` sample trace does not round-trip exactly.
- `tools/interaction_repro/` now carries the current upstream reduction artifact: a tiny reproducible interaction-mode benchmark with one copied target, two minimal clients, and an issue draft.

## Upstream interpretation

This scaffold is currently best understood as an experimental evidence surface around Agda interaction behavior, not as a claim that the whole Python runtime should be merged into Agda unchanged.

The strongest current finding is narrower:

- on selected files, a naive `agda --interaction-json` client timed out
- a more disciplined interaction sequence on the same file and same Agda binary completed quickly
- the observed difference was not explained by the thin transport wrapper, goal-index load, learning load, or trace writes

That is an interaction-orchestration result, not yet a proven Agda-core speedup.

The maintainer-grade next step is therefore:

- extract a minimal reproducer with one small target and two tiny clients
- ask whether the behavior is expected interaction usage, a performance trap, or an Agda issue
- upstream only a smaller issue/docs/code delta if that narrower reproducer justifies it

## Next optimization boundary

The current runtime improvements are mostly orchestration wins: better sequencing, bounded execution, and better evidence surfaces. They do not yet reduce the fundamental Agda cost of normalization, unification, or large transitive elaboration.

The next cost-reduction work therefore needs to target semantic redundancy rather than more runtime control logic:

- incremental checking to avoid re-checking unchanged declarations
- normalization caching with sound environment-sensitive cache keys
- DAG-style proof or term reuse to reduce repeated subterm work

Those are the highest-value next directions because they attack repeated kernel work rather than only reducing outer-loop waste.

## Deep optimization pass

The deep optimization pass is now staged explicitly.

### Phase 1: external incremental checking
- Goal: avoid rerunning unchanged work at file or declaration granularity without changing Agda acceptance semantics.
- First deliverable: a wrapper that fingerprints inputs, records dependency edges, and skips safe no-op rechecks.
- Promotion gate: the wrapper must show a measurable reduction in repeated-run wall time on at least one real target while preserving deterministic outcomes.

### Phase 2: normalization-cache contract
- Goal: define reuse boundaries for normalized terms without unsound cross-environment reuse.
- First deliverable: a written cache-key contract covering term identity, import/environment identity, and invalidation rules.
- Promotion gate: the contract must be precise enough to implement one bounded cache surface without ambiguity.

### Phase 3: structural reuse
- Goal: reduce repeated subterm work and proof-shape duplication.
- First deliverable: one explicit reuse surface for repeated terms or proof fragments, backed by stable fingerprints.
- Promotion gate: memory or runtime reduction must be measurable on a repeated-shape target, not only asserted.

### Deferred phases
- lazy or demand-driven elaboration
- replayable proof certificates or external proof fragments

The rule for this pass is strict: each phase must produce a narrow measurable artifact before the next phase expands the design.

## Architecture
- Whole-system metasystem view: [`docs/architecture/agda-delta-metasystem.puml`](docs/architecture/agda-delta-metasystem.puml)
- Canonical control flow:
  - `file_graph.py` orders project files
  - `autoprove.py` orchestrates solve steps
  - `scheduler.py`, `guards.py`, `goal_index.py`, `rewrite_db.py`, and `learning.py` advise candidate choice
  - `agda_interact.py` is the deterministic interaction boundary
  - `zkperf_live.py` projects the live runtime stream into `zkperf`-style witness artifacts

## Run
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m agda_delta.autoprove examples/Test.agda
python -m agda_delta.autoprove --project examples
python -m agda_delta.autoprove testdata/span/SpanTarget.agda --trace-path data/manual-span-target.jsonl
python -m agda_delta.autoprove testdata/span/SpanTarget.agda --zkperf-dir out/live-span-target
python -m agda_delta.trace_summary data/manual-span-target.jsonl
python3 scripts/export-zkperf-agda.py testdata/span/SpanTarget.agda --output-dir out/zkperf-span-target
python3 scripts/export-zkperf-agda.py testdata/span/SpanTarget.agda --hf-repo introspector/zkperf
python3 scripts/check-live-zkperf-roundtrip.py
```

## Phase 0 baseline freeze

The deep optimization pass now freezes Phase 0 on one canonical interaction benchmark surface:

- target: `tools/interaction_repro/cases/Verification/SourceHash.agda`
- command: `python3 tools/interaction_repro/run_benchmark.py`
- variance gate: five back-to-back runs with stable statuses in both modes and per-mode elapsed-time CV at or below `0.10`

## Phase 1 external incremental checking

The first implementation slice is `scripts/incremental_file_run.py`.
It provides a conservative file-level skip-or-execute wrapper around the canonical benchmark command using:

- target file fingerprinting
- direct dependency snapshots
- canonical command-key hashing
- safe invalidation on any unresolved or changed state
