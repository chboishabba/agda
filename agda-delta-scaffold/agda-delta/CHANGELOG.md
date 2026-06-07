# CHANGELOG

## 2026-04-04
- Align the repo docs around the current conclusion: the scaffold has demonstrated orchestration wins, not a universal Agda speedup.
- Add a compact context file and a TODO surface so the next work is explicitly aimed at semantic-cost reduction.
- Record the next implementation priorities as external incremental checking, sound normalization-cache design, and structural reuse.
- Expand the deep optimization roadmap into explicit phases, deliverables, risks, and promotion gates so the next pass can execute as a bounded program rather than a loose direction.

- freeze Phase 0 of the deep optimization pass on the `interaction_repro` `SourceHash` benchmark surface and add `scripts/incremental_file_run.py` as the first file-level incremental-checking implementation slice. The wrapper uses target fingerprints, direct dependency snapshots, and canonical command keys to skip only unchanged successful deterministic runs.
