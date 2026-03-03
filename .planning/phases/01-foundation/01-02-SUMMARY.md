---
phase: 01-foundation
plan: 02
subsystem: infra
tags: [python, pydantic, pyyaml, hcloud, provider-adapter, config, abstract-interface]

# Dependency graph
requires:
  - phase: 01-01
    provides: src/ and src/providers/ package structure, pyproject.toml with hcloud+pydantic deps, config.yaml structure
provides:
  - src/providers/base.py — ProviderAdapter abstract interface with ServerSpec and CreatedServer dataclasses
  - src/providers/hetzner.py — HetznerAdapter implementing ProviderAdapter (create/destroy/get_ip)
  - src/config.py — load_config() + Pydantic-validated Config, ProviderConfig, VpnConfig, CloudflareConfig, TelegramConfig
  - tests/test_config.py — 14 pytest tests covering config loader behavior
affects: [01-03, 01-04, 01-05, 02-rotation, 03-bot]

# Tech tracking
tech-stack:
  added:
    - Pydantic v2 BaseModel with field_validator and model_validator
    - yaml.safe_load for raw config loading
    - hcloud.Client as Hetzner API client (used in HetznerAdapter)
  patterns:
    - ProviderAdapter abstract interface — rotation logic depends only on ProviderAdapter, never on HetznerAdapter
    - load_config() as single entry point — any module calls load_config() to get typed Config object
    - Fail-fast validation — placeholder values (YOUR_*) rejected at load time, not at API-call time
    - Python 3.9 compatibility via typing.List/Dict/Set + from __future__ import annotations

key-files:
  created:
    - src/providers/base.py
    - src/providers/hetzner.py
    - src/config.py
    - tests/test_config.py
  modified: []

key-decisions:
  - "Used typing.List/Dict/Set instead of built-in generics for Python 3.9 compatibility (system Python is 3.9)"
  - "Placeholder validator rejects YOUR_* values at load_config() time — catches misconfiguration early before any API call"
  - "HetznerAdapter polls server status every 5s up to 150s before raising TimeoutError — balances latency vs. reliability"

patterns-established:
  - "Provider extension (CONF-06): create src/providers/{name}.py implementing ProviderAdapter — no rotation logic changes"
  - "Config access pattern: call load_config() → receive typed Config object → access config.vpn.uuid etc."
  - "rotation_queue validation: every entry resolved at load time — unknown provider or location fails fast with descriptive error"

requirements-completed: [CONF-05, CONF-06]

# Metrics
duration: 3min
completed: 2026-03-03
---

# Phase 1 Plan 02: Config Loader, Provider Interface, and Hetzner Adapter Summary

**Pydantic v2 config loader + abstract ProviderAdapter interface + HetznerAdapter — the typed contracts every downstream phase imports for config access and server lifecycle management**

## Performance

- **Duration:** 3 min
- **Started:** 2026-03-03T02:12:25Z
- **Completed:** 2026-03-03T02:15:03Z
- **Tasks:** 2 (Task 1: provider interface + adapter; Task 2: config loader TDD)
- **Files modified:** 4

## Accomplishments
- Created ProviderAdapter abstract interface (base.py) enforcing CONF-06: adding a new provider requires only one new file under src/providers/ — rotation logic never references HetznerAdapter directly
- Created HetznerAdapter (hetzner.py) implementing all three abstract methods: create_server (polls until "running"), destroy_server (polls until deletion confirmed), get_server_ip
- Created load_config() with full Pydantic v2 validation: rotation_queue entries validated against defined providers and locations at load time; placeholder values (YOUR_*) rejected early
- 14 pytest tests covering all config behavior: FileNotFoundError, field access, rotation_queue validation, missing required fields, placeholder detection

## Task Commits

Each task was committed atomically:

1. **Task 1: Provider adapter interface and Hetzner adapter** - `ac36f0f` (feat)
2. **Task 2 TDD RED: Failing config tests** - `a8e1ff4` (test)
3. **Task 2 TDD GREEN: Config loader implementation** - `299fb66` (feat)

**Plan metadata:** *(final docs commit — see below)*

_Note: TDD task has two commits (test RED → feat GREEN). No refactor needed._

## Files Created/Modified
- `/Users/peter/Documents/vpn_service/src/providers/base.py` - ProviderAdapter abstract class, ServerSpec and CreatedServer dataclasses
- `/Users/peter/Documents/vpn_service/src/providers/hetzner.py` - HetznerAdapter: Hetzner Cloud server lifecycle via hcloud library
- `/Users/peter/Documents/vpn_service/src/config.py` - load_config() + Config, ProviderConfig, VpnConfig, CloudflareConfig, TelegramConfig Pydantic models
- `/Users/peter/Documents/vpn_service/tests/test_config.py` - 14 pytest tests for config loader

## Decisions Made
- Used `typing.List/Dict/Set` instead of built-in `list[...]`/`dict[...]` generics for Python 3.9 compatibility with `from __future__ import annotations`. The project requires Python >=3.11 in pyproject.toml, but system Python is 3.9 — tests run on system Python.
- Placeholder validator rejects `YOUR_*` values at `load_config()` call time — any module that reads config will fail immediately if credentials are not filled in, rather than failing later at the API call site.
- HetznerAdapter polls server status every 5s up to 30 attempts (150s total) before raising TimeoutError — consistent with Hetzner's typical 20-60s provisioning time.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Compatibility] Used typing.List/Dict/Set instead of built-in generics**
- **Found during:** Task 2 (config.py implementation)
- **Issue:** Plan code used `list[LocationConfig]`, `dict[str, ProviderConfig]` etc. Python 3.9 does not support these as Pydantic model annotations at runtime (even with `from __future__ import annotations`, Pydantic v2 evaluates annotations)
- **Fix:** Replaced all built-in generic annotations with `typing.List`, `typing.Dict`, `typing.Set` for compatibility
- **Files modified:** src/config.py
- **Verification:** All 14 tests pass on Python 3.9
- **Committed in:** `299fb66` (Task 2 GREEN commit)

---

**Total deviations:** 1 auto-fixed (Rule 1 - compatibility)
**Impact on plan:** Required for tests to pass on system Python 3.9. Zero functional impact — typing is identical at runtime.

## Issues Encountered
- System Python is 3.9 (macOS default), which does not support built-in generic annotations in Pydantic v2 models. Plan's code sample used `list[...]` and `dict[...]` syntax. Worked around by using `typing.List/Dict/Set` with `from __future__ import annotations`. No functional impact.
- `hcloud` package not installed at system level — installed via `pip3 install hcloud` to allow import verification. This is expected; production use requires a venv with all dependencies from pyproject.toml.

## User Setup Required
None - no external service configuration required. The config.yaml already contains placeholder values that users will fill in before running the service.

## Next Phase Readiness
- `load_config()` ready for use by any module — plan 03 can import it directly
- `ProviderAdapter` interface ready for rotation logic (plan 03+) — rotation code depends only on the abstract interface
- `HetznerAdapter` ready for integration — plan 03 rotation logic can instantiate it via `load_config().providers["hetzner"]`
- 14 passing tests provide regression coverage for config loading behavior
- No blockers for subsequent plans

## Self-Check: PASSED

- FOUND: /Users/peter/Documents/vpn_service/src/providers/base.py
- FOUND: /Users/peter/Documents/vpn_service/src/providers/hetzner.py
- FOUND: /Users/peter/Documents/vpn_service/src/config.py
- FOUND: /Users/peter/Documents/vpn_service/tests/test_config.py
- FOUND: ac36f0f (Task 1 commit)
- FOUND: a8e1ff4 (Task 2 RED commit)
- FOUND: 299fb66 (Task 2 GREEN commit)

---
*Phase: 01-foundation*
*Completed: 2026-03-03*
