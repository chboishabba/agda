# agda-delta prioritized roadmap

## Current priority order

1. Keep the upstream interaction reproducer minimal and maintainable.
2. Prototype external incremental checking so unchanged declarations can be skipped safely.
3. Specify a sound normalization-cache contract before implementing cache reuse.
4. Add richer goal/span attribution beyond the current goal-list parser contract.
5. Harden interaction lifecycle and failure signaling.
6. Preserve deterministic project traversal and trace-learning semantics.
7. Make constraints, invariants, preconditions, and postconditions explicit on canonical surfaces.

## Constraints

- Learned ranking is advisory only.
- Agda is the only acceptance boundary.
- Project traversal and candidate ranking must be deterministic for fixed inputs and fixed trace data.
- Guard stops must be explainable from recorded state.

## Invariants

- Proposal -> replay -> promote remains a strict one-way boundary.
- `solve_project` uses all-files-success semantics: one file failure makes the project result fail.
- `solve_order` is stable for a fixed project tree and falls back deterministically when cycles remain.
- Empty trace history must not destabilize candidate ranking.

## Preconditions

- `agda` must be installed and support `--interaction-json`.
- Project mode requires an existing root containing at least one `.agda` file.
- Trace and index files must be writable if persistence is enabled.
- Goal extraction assumes Agda emits JSON interaction responses matching the current payload contract.

## Postconditions

- Every run records enough trace data to explain the project/file outcome.
- Every run writes trace data to an isolated per-run sink unless an explicit trace path is requested.
- Isolated trace files can be summarized without manual JSONL inspection.
- Every run emits a live witness bundle with canonical `agda_trace.jsonl` and codec-stable `zkperf_sample_trace.json` surfaces, plus compact/reconstruction stats and an Agda-specific machine-witness sidecar.
- Every run emits stable run-level RSS summaries in `stats.json` and `manifest.json`, derived from emitted trace rows.
- When `AGDA_DELTA_RSS_MB_BUDGET` is set, every run also records whether peak RSS crossed the configured budget.
- HF publication must fail closed when `roundtrip_equal` is not exact.
- A narrow regression command must exist for the live bundle contract so exact round-trip drift is caught before publish.
- Failure to start or keep the interaction process alive is surfaced as an explicit runtime failure.
- Project scans either return a deterministic ordered file list or fail explicitly on missing inputs.
- Ranking returns a deterministic order even when no history exists.
- Promotion is tied to the selected goal identity and fails explicitly when goal metadata is unavailable.
- Accepted replay removes the targeted goal id from the post-replay goal set.

## Deferred work

- Broad upstreaming of the full scaffold before a smaller interaction reproducer exists.
- Broader protocol coverage beyond the current load/give/replay loop.
- Hole-bearing examples and protocol-focused regression tests.
- Richer goal parsing and more complete Agda interaction protocol support.

## Current upstream reduction target

The present upstream question is intentionally narrow:

- can a minimal `agda --interaction-json` client be driven into a timeout or stall by aggressive post-load sequencing
- while a slightly more disciplined sequence completes quickly on the same file and same Agda binary

The preferred next upstream artifact is an issue-grade reproducer, not a broad scaffold PR.

That reproducer should:

- avoid `zkperf`, HF publication, learning, and bundle machinery
- keep only the smallest direct-vs-disciplined interaction delta
- ask whether the behavior is expected, a performance trap, or an Agda issue
- live in a tiny standalone surface such as `tools/interaction_repro/`

## Semantic-cost roadmap

The current system has already removed a meaningful amount of orchestration waste. The next ceiling is the repeated kernel work that remains after that cleanup.

The governing rule is simple: new work should reduce semantic redundancy rather than add more orchestration features that leave kernel cost unchanged.

## Deep optimization pass: execution roadmap

### Phase 0: measurement baseline
- Scope:
  - freeze one or two real benchmark targets
  - record cold/warm repeated-run timing and output identity
- Deliverables:
  - benchmark target list
  - one repeatable measurement command
  - one baseline artifact file committed under a narrow tooling surface
- Promotion gate:
  - repeated-run variance is low enough that later improvements can be attributed

### Phase 1: external incremental checking
- Scope:
  - file-level first, declaration-level only if the file-level model is too coarse
  - no change to Agda acceptance semantics
- Deliverables:
  - fingerprint format
  - dependency snapshot format
  - wrapper that reuses prior results only when inputs are unchanged
- Risks:
  - stale dependency edges
  - false cache hits across environment changes
- Promotion gate:
  - repeated unchanged runs show measurable wall-time reduction on at least one real target
  - changed-input runs still invalidate correctly

### Phase 2: normalization-cache contract
- Scope:
  - contract first, implementation second
  - cache keys must encode enough environment identity to avoid unsound reuse
- Deliverables:
  - cache-key schema
  - invalidation rules
  - one bounded candidate cache surface identified for first implementation
- Risks:
  - keys too weak -> unsound reuse
  - keys too strong -> zero practical reuse
- Promotion gate:
  - one candidate cache insertion point is agreed and unambiguous

### Phase 3: structural reuse
- Scope:
  - repeated terms, proof fragments, or rewrite shapes only
  - do not widen into speculative whole-proof compression
- Deliverables:
  - one stable fingerprint for repeated shapes
  - one reuse path that can be measured independently of the rest of the runtime
- Risks:
  - reuse overhead exceeds saved work
  - fingerprint instability across runs
- Promotion gate:
  - memory or runtime reduction is measurable on a repeated-shape benchmark

### Phase 4: deeper kernel-adjacent research
- Lazy or demand-driven elaboration in interaction mode.
- External proof certificates or replayable proof fragments.
- These stay deferred until Phases 1 to 3 have produced concrete wins or clear blockers.

## Immediate execution order

1. keep the interaction reproducer small and stable so upstream discussion stays focused
2. freeze one repeated-run benchmark target for the deep optimization pass
3. implement external file-level incremental checking
4. measure whether declaration-level refinement is justified
5. write the normalization-cache contract before adding any normalization reuse code
6. only then pursue structural reuse

## Phase 0 frozen baseline

- target: `tools/interaction_repro/cases/Verification/SourceHash.agda`
- command: `python3 tools/interaction_repro/run_benchmark.py`
- gate: five back-to-back runs, stable statuses, per-mode elapsed-time CV `<= 0.10`

## Phase 1 first implementation slice

- implement `scripts/incremental_file_run.py`
- keep scope at file-level only
- permit skip only when target fingerprint, direct dependency snapshot, command key, and previous successful deterministic result all match
