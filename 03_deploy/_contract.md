# Stage 3 Contract — `03_deploy/`

## Purpose
Provide reproducible local Windows 11 PowerShell workflows, Docker Compose container definitions, database initialization scripts, and CI automation.

## Inputs
- Tested source code from `01_source/`.
- Passing verification suites from `02_tests/`.
- Configuration template from `.env.example`.

## Outputs
- Container definitions (`03_deploy/docker/` + root `docker-compose.yml`).
- Windows PowerShell scripts (`03_deploy/scripts/`): setup, seed, dev servers, tests, eval, and safe non-destructive reset.
- CI pipeline config (`03_deploy/ci/`).

## Safety Rules
- Reset scripts must warn clearly and only target local development databases/storage paths, never arbitrary directories.
- No production passwords or API keys committed in scripts or compose files.
