---
phase: 03-server-provisioning
plan: 02
subsystem: testing
tags: [pytest, pytest-asyncio, telegram-bot, rotation, state, asyncio]

# Dependency graph
requires:
  - phase: 03-01
    provides: src/state.py (RotationState, load_state, save_state) and src/rotation.py (rotate coroutine)
  - phase: 02-01
    provides: src/bot.py handler factory pattern and run_bot() structure
provides:
  - Unit test suite for state persistence and rotation engine (tests/test_rotation.py, 9 tests)
  - /status handler reads real state.json instead of stub response
  - /rotate admin handler triggers rotate() as asyncio background task, saves state on success
affects: [04-dns-update, 05-client-distribution]

# Tech tracking
tech-stack:
  added: [pytest-asyncio (installed to enable async test execution)]
  patterns: [asyncio.create_task for fire-and-forget background rotation, closure factory for /rotate handler, state-pure rotate() with caller-side save]

key-files:
  created: [tests/test_rotation.py]
  modified: [src/bot.py]

key-decisions:
  - "pytest-asyncio installed as blocking dep — pyproject.toml declares it in dev extras but it was absent from the environment"
  - "asyncio.create_task(_do_rotate()) used for background rotation so handler returns immediately and event loop stays responsive during 2-5min provisioning"
  - "save_state() called only on successful rotation — failed rotation leaves previous state.json intact (safe fallback)"
  - "Non-admin users see explicit 'admin only' message from /rotate, same guard pattern as /status"

patterns-established:
  - "Background task pattern: async inner function + asyncio.create_task in handler closures"
  - "State guard: load_state before rotation, save_state only after successful new_state returned"

requirements-completed: [PRV-01, PRV-02, PRV-05, PRV-06]

# Metrics
duration: 2min
completed: 2026-03-03
---

# Phase 3 Plan 02: Unit Tests and Bot Rotation Wiring Summary

**9 pytest tests covering state roundtrip and rotation queue logic with mocked adapters, plus /status and /rotate bot handlers wired to the live state.json and rotate() coroutine**

## Performance

- **Duration:** 2 min
- **Started:** 2026-03-03T02:57:59Z
- **Completed:** 2026-03-03T03:00:00Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments
- Full unit test suite for state.py (4 tests) and rotation.py (5 tests) — no real Hetzner API or SSH connections
- /status handler now reads from state.json via load_state(), shows IP/provider/location/slot or "no state" message
- /rotate admin handler fires rotation as asyncio background task, reports completion with new IP, saves state on success only
- All 25 tests pass (9 new + 16 pre-existing)

## Task Commits

Each task was committed atomically:

1. **Task 1: Unit tests for state and rotation** - `18c5a5a` (test)
2. **Task 2: Wire rotation into bot — /status and /rotate handlers** - `ea1b4a4` (feat)

**Plan metadata:** (docs commit — see below)

## Files Created/Modified
- `tests/test_rotation.py` - 9 unit tests: state roundtrip, missing/malformed file, atomic write, rotate queue logic, destroy/no-destroy behavior, returned RotationState correctness
- `src/bot.py` - Updated make_status_handler (real state read), added make_rotate_handler (background task), registered /rotate in run_bot(), updated /help admin section

## Decisions Made
- pytest-asyncio installed at runtime (missing from environment despite being in pyproject.toml dev extras) — Rule 3 auto-fix
- asyncio.create_task used for background rotation so the Telegram event loop stays responsive during 2-5 min server provisioning
- save_state() called only after rotate() returns successfully — safe fallback: failed rotation preserves old state
- Non-admin users get explicit "admin only" message from /rotate, consistent with /status guard pattern

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] Installed pytest-asyncio to enable async test execution**
- **Found during:** Task 1 (running tests)
- **Issue:** pytest-asyncio not installed in environment; all 5 async tests failed with "You need to install a suitable plugin for your async framework"
- **Fix:** Ran `pip3 install pytest-asyncio`
- **Files modified:** None (environment-level install)
- **Verification:** All 9 tests pass after install
- **Committed in:** 18c5a5a (Task 1 commit, noted in message)

---

**Total deviations:** 1 auto-fixed (1 blocking)
**Impact on plan:** Essential for test execution. No scope creep.

## Issues Encountered
- urllib3 NotOpenSSLWarning appears on every test run (LibreSSL 2.8.3 vs OpenSSL 1.1.1+). Pre-existing, unrelated to this plan. Deferred.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- PRV-01 through PRV-06 all implemented and tested
- Bot handles /status and /rotate end-to-end
- Ready for Phase 4 DNS update (Cloudflare API) to wire IP propagation into rotation flow

---
*Phase: 03-server-provisioning*
*Completed: 2026-03-03*
