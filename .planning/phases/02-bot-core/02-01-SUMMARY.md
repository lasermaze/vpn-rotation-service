---
phase: 02-bot-core
plan: 01
subsystem: bot
tags: [python, telegram, python-telegram-bot, allowlist, access-control, async]

# Dependency graph
requires:
  - phase: 01-02
    provides: src/config.py — load_config(), Config, TelegramConfig with bot_token/admin_user_id/allowed_user_ids
provides:
  - src/bot.py — allowlist filter (is_allowed), admin-role guard (is_admin), command routing via ApplicationBuilder
  - src/main.py — entry point loading config.yaml and calling run_bot()
affects: [02-02, 03-rotation, 04-providers, 05-cloudflare, 06-provisioning]

# Tech tracking
tech-stack:
  added:
    - python-telegram-bot v21+ async API (ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes)
    - Closure factory pattern for handlers to capture config without module-level globals
  patterns:
    - Allowlist enforcement at handler level — every handler calls is_allowed() first, returns early silently for non-allowed users
    - Admin guard after allowlist check — non-admin allowlisted users get "admin only" message from admin-only handlers
    - make_{handler}(config) factory — handlers are pure closures, no global state required
    - run_bot() as single entry point — builds Application, registers all handlers, starts blocking polling loop

key-files:
  created:
    - src/bot.py
    - src/main.py
  modified:
    - pyproject.toml

key-decisions:
  - "Closure factory pattern (make_start_handler(config)) used instead of context.bot_data — handlers are pure and testable without patching globals"
  - "Admin guard is layered after allowlist check — non-allowlisted users never see any response including 'admin only' messages"
  - "run_bot() calls app.run_polling() (blocking) — correct v21 entrypoint for long-running bot service"
  - "vpn-bot console script registered in pyproject.toml [project.scripts] — standard Python packaging entry point"

# Metrics
duration: 2min
completed: 2026-03-03
---

# Phase 2 Plan 01: Bot Core — Allowlist Filter, Admin Guard, Command Routing Summary

**python-telegram-bot v21 Application with closure-based handlers, allowlist enforcement, and admin role gating — the access-control skeleton all future command phases extend**

## Performance

- **Duration:** 2 min
- **Started:** 2026-03-03T02:31:28Z
- **Completed:** 2026-03-03T02:34:20Z
- **Tasks:** 2 (Task 1: bot.py; Task 2: main.py + pyproject.toml)
- **Files modified:** 3

## Accomplishments

- Created `src/bot.py` with pure functions `is_allowed()` and `is_admin()` for role checking
- Implemented closure factory pattern (`make_*_handler(config)`) — handlers capture config without global state
- `/start` handler: responds to all allowed users including admin
- `/help` handler: returns user commands for all allowed users; appends admin commands section when caller is admin
- `/status` handler: admin-only stub; returns "This command is for admin only." to non-admin allowed users; silently ignores non-allowed users
- Text message handler: replies "Use /help..." to allowed users; silently ignores non-allowed users
- Created `src/main.py` as the runnable entry point with structured logging, error handling, and sys.exit(1) on config failure
- Added `[project.scripts] vpn-bot = "src.main:main"` to `pyproject.toml` for standard CLI installation

## Task Commits

Each task was committed atomically:

1. **Task 1: Bot module with allowlist filter, admin guard, and command handlers** - `d08f328` (feat)
2. **Task 2: Entry point and vpn-bot console script** - `16b06e5` (feat)

## Files Created/Modified

- `/Users/peter/Documents/vpn_service/src/bot.py` — is_allowed(), is_admin(), make_*_handler() factories, run_bot()
- `/Users/peter/Documents/vpn_service/src/main.py` — main() entry point with logging config and config error handling
- `/Users/peter/Documents/vpn_service/pyproject.toml` — added [project.scripts] section with vpn-bot entry

## Decisions Made

- Closure factory pattern chosen over `context.bot_data` injection — keeps handlers pure, avoids global state, makes future unit testing straightforward (can call `make_start_handler(mock_config)` directly)
- Admin guard is applied after allowlist check: non-allowlisted users see no response at all (not even "admin only"), preserving the "silently ignored" contract from the plan's must_haves
- `run_bot()` calls `app.run_polling()` (blocking) as the correct python-telegram-bot v21 entrypoint for a persistent service

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Missing dependency] Installed python-telegram-bot at system level**
- **Found during:** Task 1 verification
- **Issue:** `from telegram import Update` raised ModuleNotFoundError — package not installed in system Python environment
- **Fix:** `pip3 install python-telegram-bot>=21.0` — same pattern used in Phase 1 for hcloud
- **Impact:** None — expected in a venv-less dev environment; production uses full venv from pyproject.toml

None — plan executed exactly as written (aside from the expected system-level package installation).

## Issues Encountered

- python-telegram-bot not installed in system Python (same situation as hcloud in Phase 1) — installed via pip3 to allow import verification. Production deployment uses a venv with all pyproject.toml dependencies.

## Next Phase Readiness

- `run_bot(config)` ready for use by any future phase — all new commands add handlers via `app.add_handler()` before `run_polling()`
- Allowlist and admin enforcement patterns established — Phases 3-6 inherit these automatically by following the same factory pattern
- `src/main.py` is the production entry point — no further changes expected
- `vpn-bot` CLI command registered — available after `pip install -e .`

## Self-Check: PASSED

- FOUND: /Users/peter/Documents/vpn_service/src/bot.py
- FOUND: /Users/peter/Documents/vpn_service/src/main.py
- FOUND: [project.scripts] in /Users/peter/Documents/vpn_service/pyproject.toml
- FOUND: d08f328 (Task 1 commit)
- FOUND: 16b06e5 (Task 2 commit)

---
*Phase: 02-bot-core*
*Completed: 2026-03-03*
