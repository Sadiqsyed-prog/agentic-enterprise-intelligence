# Stage 2 Contract — `02_tests/`

## Purpose
Verify correctness, security guardrails, authorization, retrieval accuracy, UI behavior, and RAG/SQL quality against Stage 1 (`01_source/`).

## Inputs
- Source modules in `01_source/backend/` and `01_source/frontend/`.
- Synthetic benchmark fixtures in `_reference/sample_data/`.
- Security and citation contracts in `_shared/`.

## Outputs
- Automated unit and integration test suites (`02_tests/backend/`, `02_tests/frontend/`).
- Executable evaluation harness and benchmark scorecards (`02_tests/evaluation/`).

## Acceptance Gate
- All backend tests (`pytest`), lint checks (`ruff`), frontend type/unit tests (`tsc --noEmit`, `vitest`), and evaluation checks pass cleanly, with skipped/unavailable external services explicitly logged.
