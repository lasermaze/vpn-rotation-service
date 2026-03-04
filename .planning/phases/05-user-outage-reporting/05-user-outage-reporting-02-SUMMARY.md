---
phase: 05-user-outage-reporting
plan: 02
subsystem: testing
tags: [tests, bot, report-flow, rpt-01, rpt-02, rpt-03, rpt-04]
dependency_graph:
  requires:
    - 05-01  # bot.py with make_report_handler and make_report_callback_handler
  provides:
    - tests/test_bot.py proving RPT-01 through RPT-04 behaviors
  affects:
    - tests/test_bot.py
tech_stack:
  added: []
  patterns:
    - pytest-asyncio for async handler tests
    - unittest.mock AsyncMock/MagicMock for telegram handler mocking
    - patch("src.bot.asyncio.create_task") for isolation of background task dispatch
key_files:
  created:
    - tests/test_bot.py
  modified: []
decisions:
  - "cancel callback test extracts edit_message_text text via .args[0] with .kwargs fallback — handles positional vs keyword arg call style"
  - "RuntimeWarning about unawaited coroutine is expected: patching create_task prevents actual dispatch; coroutine created by mock is GC'd"
metrics:
  duration: 2 min
  completed: 2026-03-04
  tasks_completed: 1
  files_created: 1
  files_modified: 0
---

# Phase 5 Plan 02: Unit tests for report flow Summary

6 targeted tests covering RPT-01 through RPT-04: allowed-user access, blocked-user guard, inline keyboard presence, in-progress broadcast, cancel no-op, and background task dispatch.

## Objective

Prove with fast, mocked tests that the Phase 5 /report flow satisfies all four requirements (RPT-01 through RPT-04). Follows established test_rotation.py patterns.

## What Was Built

`tests/test_bot.py` — 6 unit tests for the report command and callback handlers:

| Test | Requirement | What it proves |
|------|-------------|----------------|
| test_report_accessible_to_allowed_user | RPT-01 | Allowed non-admin user gets a reply from /report |
| test_report_blocked_for_unknown_user | RPT-01 | Unknown user is silently ignored (reply_text not called) |
| test_report_sends_inline_keyboard | RPT-02 | reply_markup kwarg is present in /report reply |
| test_confirm_callback_broadcasts_in_progress | RPT-02+RPT-03 | CONFIRM_CALLBACK sends "progress" message to all 3 user IDs and calls edit_message_text |
| test_cancel_callback_no_rotation | RPT-02 | CANCEL_CALLBACK calls edit_message_text with "cancel" text; no send_message, no create_task |
| test_confirm_callback_launches_rotation_task | RPT-04 | CONFIRM_CALLBACK calls asyncio.create_task once |

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Create tests/test_bot.py with 6 tests for the report flow | 3471294 | tests/test_bot.py |

## Verification Results

- `python3 -m pytest tests/test_bot.py -v` — 6 passed
- `python3 -m pytest tests/ -v` — 38 passed (32 existing + 6 new)

## Deviations from Plan

None - plan executed exactly as written.

## Self-Check: PASSED

- tests/test_bot.py: FOUND
- Commit 3471294: FOUND (via `git log --oneline -1`)
