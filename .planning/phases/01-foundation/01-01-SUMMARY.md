---
phase: 01-foundation
plan: 01
subsystem: infra
tags: [python, pyyaml, pyproject, xray, vless, reality, hetzner, cloudflare, telegram]

# Dependency graph
requires: []
provides:
  - pyproject.toml defining vpn-rotation package with all runtime dependencies
  - config.yaml as single source of truth for provider credentials, rotation queue, VPN secrets, and Cloudflare DNS
  - src/ and src/providers/ package structure ready for adapter modules
  - tests/ package structure ready for pytest
affects: [01-02, 01-03, 01-04, 01-05]

# Tech tracking
tech-stack:
  added:
    - python-telegram-bot>=21.0
    - pyyaml>=6.0
    - hcloud>=2.0 (Hetzner Cloud API client)
    - cloudflare>=3.0 (Cloudflare API client)
    - paramiko>=3.0 (SSH provisioning)
    - pydantic>=2.0 (config validation)
    - pytest>=8.0 + pytest-asyncio>=0.23 (dev)
  patterns:
    - Single config.yaml as runtime config source — all modules read this file
    - Provider adapter pattern: one module per cloud provider under src/providers/
    - rotation_queue as ordered list of "provider:location" strings — no code change to add locations

key-files:
  created:
    - pyproject.toml
    - config.yaml
    - src/__init__.py
    - src/providers/__init__.py
    - tests/__init__.py
    - .gitignore
  modified: []

key-decisions:
  - "Used PEP 517 setuptools backend (no setup.py) — modern Python packaging standard"
  - "rotation_queue uses 'provider:location' string format — simple, human-readable, extensible to any provider"
  - "VPN secrets (UUID, Reality keypair) placed in config.yaml vpn section — constant across rotations, only IP changes"

patterns-established:
  - "Config pattern: config.yaml → yaml.safe_load → typed access in src/config.py (plan 02)"
  - "Provider extension pattern: add block under providers + write src/providers/{name}.py — no rotation logic changes"
  - "Location extension pattern: add entry to rotation_queue + locations list — zero code changes (CONF-05)"

requirements-completed: [CONF-01, CONF-02, CONF-03, CONF-04]

# Metrics
duration: 1min
completed: 2026-03-03
---

# Phase 1 Plan 01: Project Scaffold and Master Config Summary

**Python package scaffold with pyproject.toml and config.yaml capturing VPN UUID, Reality keypair, Hetzner provider credentials, Cloudflare DNS config, and rotation queue — ready for plan 02 to load and validate**

## Performance

- **Duration:** 1 min
- **Started:** 2026-03-03T02:08:44Z
- **Completed:** 2026-03-03T02:10:01Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments
- Created pyproject.toml with PEP 517 build system and all 6 runtime dependencies (python-telegram-bot, pyyaml, hcloud, cloudflare, paramiko, pydantic)
- Created config.yaml with all required sections: providers (Hetzner, 3 EU locations), rotation_queue, vpn (real UUID + Reality keypair), cloudflare, telegram
- Established src/ and src/providers/ package structure with empty __init__.py markers, ready for plan 02 adapters
- CONF-05/CONF-06 satisfied structurally: new locations and providers require only config.yaml edits, no code changes

## Task Commits

Each task was committed atomically:

1. **Task 1: Project scaffold** - `ff6d810` (feat)
2. **Task 2: Write config.yaml** - `f9d2c7d` (feat)

**Plan metadata:** *(final docs commit — see below)*

## Files Created/Modified
- `/Users/peter/Documents/vpn_service/pyproject.toml` - PEP 517 project definition with all runtime + dev dependencies
- `/Users/peter/Documents/vpn_service/config.yaml` - Single source of truth: providers, rotation_queue, vpn secrets, cloudflare, telegram
- `/Users/peter/Documents/vpn_service/src/__init__.py` - Python package marker for src/
- `/Users/peter/Documents/vpn_service/src/providers/__init__.py` - Python package marker for provider adapters
- `/Users/peter/Documents/vpn_service/tests/__init__.py` - Python package marker for test discovery
- `/Users/peter/Documents/vpn_service/.gitignore` - Ignores __pycache__, .venv, .egg-info, .env

## Decisions Made
- Used PEP 517 setuptools backend (no setup.py) — modern Python packaging standard
- rotation_queue uses "provider:location" string format (e.g., "hetzner:hel1") — simple, human-readable, extensible to any cloud provider without code changes
- VPN secrets placed in config.yaml vpn section — they remain constant across rotations; only the server IP changes

## Deviations from Plan

None - plan executed exactly as written.

Note: System python3 is 3.9 (tomllib stdlib added in 3.11). The TOML verification in the plan's `<verify>` block uses `tomllib` which is unavailable on system Python 3.9. Verified pyproject.toml structure manually via string assertions instead. The project itself correctly requires Python >=3.11 in pyproject.toml — users will run it in a 3.11+ venv.

## Issues Encountered
- System `python3` is 3.9 (macOS default), which lacks `tomllib` (added in 3.11). The plan's automated verification command uses `tomllib`. Worked around by verifying pyproject.toml content via string matching. Not a project bug — the project correctly declares `requires-python = ">=3.11"`.

## User Setup Required
None - no external service configuration required. Users will need to fill in placeholder values in config.yaml (HETZNER_API_KEY, CLOUDFLARE credentials, TELEGRAM_BOT_TOKEN) before running the service — this is expected and intentional.

## Next Phase Readiness
- config.yaml and src/ package structure ready for plan 02 (src/config.py — config loader + Pydantic validation)
- src/providers/ ready for plan 02 (base.py + hetzner.py adapter)
- tests/ ready for plan 03 (test_config.py)
- No blockers — all scaffolding in place

## Self-Check: PASSED

- FOUND: pyproject.toml
- FOUND: config.yaml
- FOUND: src/__init__.py
- FOUND: src/providers/__init__.py
- FOUND: tests/__init__.py
- FOUND: .gitignore
- FOUND: ff6d810 (Task 1 commit)
- FOUND: f9d2c7d (Task 2 commit)

---
*Phase: 01-foundation*
*Completed: 2026-03-03*
