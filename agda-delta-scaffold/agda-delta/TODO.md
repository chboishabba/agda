# TODO

## Immediate
- [ ] Keep `tools/interaction_repro/` small, runnable, and maintainable as the canonical upstream reduction artifact.
- [ ] Freeze one repeated-run benchmark target and baseline command for the deep optimization pass.
- [ ] Prototype an external file-level incremental-checking wrapper that can skip unchanged work safely.
- [ ] Record the fingerprint and dependency snapshot formats for the incremental checker.
- [ ] Define the cache-key contract for normalization reuse, including environment/import sensitivity and invalidation rules.

## Medium-term
- [ ] Measure the file-level incremental checker on one real repeated-run target.
- [ ] Decide whether declaration-level incremental checking is justified by the measurements.
- [ ] Add one structural reuse surface for repeated terms or proof fragments rather than recomputing them.

## Deferred / research
- [ ] Investigate lazy or demand-driven elaboration in interaction mode.
- [ ] Investigate external proof certificates or replayable proof fragments.

## Deep optimization checkpoint

- [x] Freeze Phase 0 baseline on `tools/interaction_repro/cases/Verification/SourceHash.agda`
- [x] Freeze canonical command: `python3 tools/interaction_repro/run_benchmark.py`
- [x] Implement conservative file-level incremental wrapper in `scripts/incremental_file_run.py`
- [ ] Validate the Phase 0 variance gate on five back-to-back baseline runs
- [ ] Measure cold-run versus warm-skip behavior on the frozen target
