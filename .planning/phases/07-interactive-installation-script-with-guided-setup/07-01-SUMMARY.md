---
phase: 07-interactive-installation-script-with-guided-setup
plan: 01
subsystem: infra
tags: [installer, interactive, x25519, hcloud, vultr, cryptography, yaml, pydantic]

# Dependency graph
requires:
  - phase: 01-foundation
    provides: src/config.py Config pydantic models and config.yaml schema
  - phase: 03-server-provisioning
    provides: HetznerAdapter / VultrAdapter ssh_key_name semantics (name vs UUID)
provides:
  - install.py single-file interactive installer (stages 1-6)
  - Reality X25519 keypair generation and derivation helpers
  - Idempotent SSH key registration for Hetzner (by fingerprint) and Vultr (by name)
  - Atomic config.yaml write with Config.model_validate() pre-check
  - Interleaved rotation_queue builder from multi-provider location lists
affects:
  - 07-02-PLAN (will add stage_deploy_control_server and stage_first_rotation to main())

# Tech tracking
tech-stack:
  added: [cryptography.hazmat.primitives.asymmetric.x25519.X25519PrivateKey]
  patterns:
    - Dispatch dict pattern for provider-specific SSH key registration (_SSH_KEY_REGISTRARS)
    - from __future__ import annotations for Python 3.9 import compat (script enforces 3.11+ at runtime)
    - Atomic file write via tempfile.NamedTemporaryFile + shutil.move
    - zip_longest interleaving for round-robin rotation queue construction

key-files:
  created:
    - install.py
  modified: []

key-decisions:
  - "from __future__ import annotations added so install.py can be imported on Python 3.9 test environments while still requiring 3.11+ at runtime via stage_prerequisites()"
  - "Vultr SSH key registration matches by name (not fingerprint) because Vultr API does not expose fingerprint in list_keys response"
  - "Hetzner SSH key registration matches by MD5 fingerprint — idempotent even if key name changes"
  - "_register_ssh_key uses dispatch dict pattern (_SSH_KEY_REGISTRARS) — custom/unknown providers fall back to manual prompt"
  - "stage_review_and_write redacts api_key, bot_token, reality_private_key in display but writes full values to disk"
  - "allowed_user_ids always includes admin_user_id — enforced in stage_telegram(), not left to user to remember"

patterns-established:
  - "Atomic config write: write to temp file in same directory, then shutil.move — prevents partial writes on crash"
  - "Config validated before write: Config.model_validate(config_data) catches schema mismatches early"
  - "Section headers via section() helper with ANSI bold borders — consistent visual flow for all stages"

requirements-completed: [INST-01, INST-02, INST-03, INST-04, INST-05]

# Metrics
duration: 2min
completed: 2026-03-04
---

# Phase 7 Plan 01: Interactive Installer (Stages 1-6) Summary

**Single-file install.py with 16 functions covering prerequisites, multi-provider SSH key auto-registration, X25519 Reality keypair generation/derivation, Cloudflare/Telegram credential collection, and atomic config.yaml write with pydantic validation**

## Performance

- **Duration:** 2 min
- **Started:** 2026-03-04T03:36:17Z
- **Completed:** 2026-03-04T03:38:00Z
- **Tasks:** 2
- **Files modified:** 1

## Accomplishments
- Full install.py with all 16 required functions implementing stages 1-6 of the interactive installer
- X25519 keypair generation produces correct base64url no-padding 43-char strings; derive_public_key round-trips correctly
- SSH key registration is idempotent for both Hetzner (MD5 fingerprint lookup) and Vultr (name-based lookup)
- Atomic config.yaml write using temp file + rename, with Config.model_validate() pre-validation and user confirmation

## Task Commits

Each task was committed atomically:

1. **Task 1: Create install.py scaffold with helpers and stages 1-4** - `08a1f43` (feat)
2. **Task 2: Add stages 5-6 (Telegram, Review+Write) and wire main()** - `c8481d4` (feat)

**Plan metadata:** _(docs commit follows)_

## Files Created/Modified
- `install.py` - Single-file interactive installer: section/prompt/confirm helpers, stage_prerequisites(), stage_providers() with _register_ssh_key_hetzner()/_register_ssh_key_vultr(), stage_vpn_secrets() with _generate_reality_keypair()/_derive_public_key(), stage_cloudflare(), stage_telegram(), _build_rotation_queue(), stage_review_and_write(), write_config_yaml(), main()

## Decisions Made
- `from __future__ import annotations` added so the file imports cleanly on Python 3.9 (the system default); `stage_prerequisites()` still enforces Python 3.11+ at runtime
- Vultr SSH key matching uses name (not fingerprint) because the Vultr `list_keys` API response does not expose a fingerprint field; Hetzner uses MD5 fingerprint for true idempotency
- `_SSH_KEY_REGISTRARS` dispatch dict keeps provider-specific logic separate and makes adding new providers trivial
- `allowed_user_ids` always starts with `[admin_user_id]` — admin is never accidentally excluded

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Added `from __future__ import annotations` to fix Python 3.9 import**
- **Found during:** Task 2 verification (`python3 -c "import install"`)
- **Issue:** `str | None` union type syntax in function signatures (requires Python 3.10+) caused `TypeError: unsupported operand type(s) for |: 'type' and 'NoneType'` when importing under system Python 3.9
- **Fix:** Added `from __future__ import annotations` at top of file — makes all annotations string literals at parse time, compatible with any Python 3.7+
- **Files modified:** install.py
- **Verification:** `python3 -c "import install; print('import OK')"` passed
- **Committed in:** c8481d4 (Task 2 commit)

---

**Total deviations:** 1 auto-fixed (Rule 1 - compatibility bug)
**Impact on plan:** Essential for the done criteria `python -c "import install"` to pass. No scope creep.

## Issues Encountered
None beyond the Python 3.9 annotation compatibility fix above.

## User Setup Required
None - no external service configuration required for this plan. Credentials are collected interactively at runtime.

## Next Phase Readiness
- `install.py` stages 1-6 are fully implemented and importable
- Plan 02 will add `stage_deploy_control_server()` and `stage_first_rotation()` calls in `main()` — the extension point comment is already in place
- `write_config_yaml()` and `_build_rotation_queue()` are importable by Plan 02 if needed
- All 5 requirements (INST-01 through INST-05) addressed

---
*Phase: 07-interactive-installation-script-with-guided-setup*
*Completed: 2026-03-04*

## Self-Check: PASSED

- install.py: FOUND
- 07-01-SUMMARY.md: FOUND
- Commit 08a1f43 (Task 1): FOUND
- Commit c8481d4 (Task 2): FOUND
