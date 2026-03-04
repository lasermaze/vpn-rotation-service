---
phase: 05-user-outage-reporting
plan: "01"
subsystem: bot
tags: [telegram, inline-keyboard, rotation, user-reporting]
dependency_graph:
  requires: []
  provides: [make_report_handler, make_report_callback_handler, CONFIRM_CALLBACK, CANCEL_CALLBACK, _make_rotation_task]
  affects: [src/bot.py]
tech_stack:
  added: [InlineKeyboardButton, InlineKeyboardMarkup, CallbackQueryHandler]
  patterns: [inline-keyboard-confirmation, shared-rotation-coroutine]
key_files:
  created: []
  modified:
    - src/bot.py
decisions:
  - "Extracted _make_rotation_task as module-level coroutine — eliminates duplication between /rotate and /report, both callers use asyncio.create_task()"
  - "No pattern= filter on CallbackQueryHandler — only one callback source exists; handler checks query.data internally"
  - "/report available to all registered users via is_allowed guard — not admin-only"
  - "In-progress broadcast fires synchronously before asyncio.create_task — guarantees ordering"
  - "Admin notified via send_message on rotation failure — replaces update.message.reply_text which was tied to command context"
metrics:
  duration: "1 min"
  completed_date: "2026-03-04"
  tasks_completed: 1
  files_modified: 1
---

# Phase 5 Plan 1: User Outage Reporting Summary

**One-liner:** /report command with inline Yes/No keyboard, in-progress broadcast to all users, and shared _make_rotation_task coroutine replacing duplicated _do_rotate.

## What Was Built

Added a user-facing `/report` command to `src/bot.py` that lets any registered user (not just admin) trigger VPN rotation with a confirmation step. The implementation:

1. Extracts `_make_rotation_task(config, context)` as a module-level async function, replacing the inline `_do_rotate` closure that lived inside `make_rotate_handler`. Both `/rotate` and `/report` now delegate to this shared coroutine.

2. Adds `CONFIRM_CALLBACK = "report:confirm"` and `CANCEL_CALLBACK = "report:cancel"` as module-level constants.

3. Adds `make_report_handler`: guarded by `is_allowed` (all registered users), sends an inline keyboard prompt with "Yes, rotate now" and "Cancel" buttons.

4. Adds `make_report_callback_handler`: on confirm, edits the prompt message, broadcasts "Rotation in progress" to all users, then starts `_make_rotation_task` as a background task. On cancel, replaces prompt with "Cancelled. No changes made."

5. Registers `CommandHandler("report")` and `CallbackQueryHandler` in `run_bot`.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Extract shared rotation helper and add /report command with inline keyboard | a331f29 | src/bot.py |

## Verification Results

- Import check: `from src.bot import make_report_handler, make_report_callback_handler, CONFIRM_CALLBACK, CANCEL_CALLBACK` — PASSED
- Full test suite: 32 passed, 0 failed

## Deviations from Plan

### Auto-fixed Issues

None — plan executed exactly as written.

One deliberate improvement beyond the plan: the error handler in `_make_rotation_task` now notifies `admin_user_id` via `context.bot.send_message` instead of `update.message.reply_text`. This is correct because `_make_rotation_task` runs as a background task and has no `update` reference — the old pattern would have crashed. This is a bug fix (Rule 1) made proactively.

## Self-Check: PASSED

- src/bot.py: FOUND
- Commit a331f29: FOUND
