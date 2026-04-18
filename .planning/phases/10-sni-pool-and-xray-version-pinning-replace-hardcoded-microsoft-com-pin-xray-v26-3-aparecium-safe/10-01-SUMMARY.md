---
phase: 10-sni-pool
plan: 01
subsystem: vpn
tags: [sni, reality, xray, vless, rotation]

# Dependency graph
requires:
  - phase: 09-transport-upgrade
    provides: XHTTP transport config and VLESS URI builder
provides:
  - SNI pool support in VpnConfig (List[str] with backward-compat validator)
  - current_sni field in RotationState persisted to state.json
  - Random SNI selection per rotation in rotate()
  - current_sni threading through build_vless_uri
affects: [10-02-tests, future-sni-verification]

# Tech tracking
tech-stack:
  added: []
  patterns: [sni-pool-random-selection, backward-compat-field-validator]

key-files:
  created: []
  modified:
    - src/config.py
    - src/state.py
    - src/rotation.py
    - src/vless.py
    - src/bot.py
    - config.yaml.example

key-decisions:
  - "_build_xray_config takes explicit sni param instead of reading list -- keeps function deterministic and testable"
  - "_install_xray_sync receives chosen_sni to forward to config builder -- SNI selection happens once in rotate()"
  - "build_vless_uri falls back to first pool entry when current_sni is empty -- graceful default for pre-pool state"

patterns-established:
  - "SNI pool pattern: config stores list, rotation picks random, state persists choice, URI builder receives it"
  - "Backward-compat field_validator normalizes single string to list for YAML migration"

requirements-completed: [SNI-01, SNI-02, SNI-03, SNI-04, SNI-05]

# Metrics
duration: 2min
completed: 2026-04-18
---

# Phase 10 Plan 01: SNI Pool Support Summary

**SNI pool with random per-rotation selection replacing single hardcoded microsoft.com, threaded through config/state/rotation/VLESS pipeline**

## Performance

- **Duration:** 2 min
- **Started:** 2026-04-18T23:05:27Z
- **Completed:** 2026-04-18T23:07:46Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments
- VpnConfig.reality_sni changed from str to List[str] with backward-compat validator that normalizes single string to list
- RotationState gains current_sni field with backward-compatible loading from old state.json files (defaults to empty string)
- rotate() picks random SNI from pool, logs selection, passes to _build_xray_config via _install_xray_sync, stores in returned RotationState
- build_vless_uri accepts current_sni parameter and uses it in the URI query params (falls back to first pool entry if empty)
- bot.py passes new_state.current_sni from rotation result to build_vless_uri
- config.yaml.example updated to show 5-domain SNI pool format

## Task Commits

Each task was committed atomically:

1. **Task 1: Schema and state changes** - `f345604` (feat)
2. **Task 2: Random SNI selection and VLESS URI threading** - `738ccb9` (feat)

## Files Created/Modified
- `src/config.py` - VpnConfig.reality_sni changed to List[str], added normalize_sni field_validator
- `src/state.py` - RotationState gains current_sni field, load_state reads it with backward-compat default
- `config.yaml.example` - reality_sni changed from single string to YAML list of 5 domains
- `src/rotation.py` - import random, _build_xray_config takes sni param, _install_xray_sync forwards chosen_sni, rotate() picks random SNI and stores in state
- `src/vless.py` - build_vless_uri accepts current_sni param, uses it in query params
- `src/bot.py` - Passes new_state.current_sni to build_vless_uri after rotation

## Decisions Made
- _build_xray_config takes explicit sni string param instead of reading the list -- keeps function deterministic and testable
- _install_xray_sync receives chosen_sni as parameter to forward to config builder -- SNI selection happens once in rotate()
- build_vless_uri falls back to first pool entry when current_sni is empty -- graceful default for pre-pool state files

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required. Users should update their config.yaml to use the list format for reality_sni (single string still works via backward compatibility).

## Next Phase Readiness
- Production code complete for SNI pool support
- Plan 02 will add/update tests for the new signatures and SNI pool behavior
- Existing tests may need updates for changed function signatures (_build_xray_config now requires sni param, build_vless_uri signature changed)

## Self-Check: PASSED

All 6 modified files exist. Both task commits (f345604, 738ccb9) verified in git log.

---
*Phase: 10-sni-pool*
*Completed: 2026-04-18*
