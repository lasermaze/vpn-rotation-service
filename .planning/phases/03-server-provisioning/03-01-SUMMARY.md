---
phase: 03-server-provisioning
plan: "01"
subsystem: infra
tags: [paramiko, asyncio, xray, vless, reality, hetzner, ssh, state-persistence]

# Dependency graph
requires:
  - phase: 01-foundation
    provides: Config, ProviderAdapter, HetznerAdapter, ServerSpec, CreatedServer, LocationConfig
  - phase: 02-bot-core
    provides: Bot command routing (caller of rotate())
provides:
  - RotationState dataclass with queue_index, server_id, provider, location, ip fields
  - load_state() returning Optional[RotationState] from state.json (None if missing/malformed)
  - save_state() atomic write via .tmp rename
  - rotate() async coroutine: full destroy-provision-Xray-install-verify lifecycle
affects:
  - 03-server-provisioning (subsequent plans using rotate() and save_state())
  - Any bot command handler that triggers rotation

# Tech tracking
tech-stack:
  added: [paramiko>=3.0 (already in pyproject.toml)]
  patterns:
    - "asyncio.to_thread for blocking adapter and SSH calls"
    - "Atomic file write: write .tmp then os.rename"
    - "SSH retry loop: 12 attempts x 10s for freshly provisioned servers"
    - "VLESS port verify: asyncio.open_connection with 10s timeout, 6 retries"
    - "rotate() pure: no save_state() call inside — caller persists state"

key-files:
  created:
    - src/state.py
    - src/rotation.py
  modified: []

key-decisions:
  - "rotate() does not call save_state() — kept pure and testable; caller saves state after success"
  - "asyncio.to_thread wraps all blocking adapter calls (create_server, destroy_server, SSH) to avoid blocking event loop"
  - "_install_xray_sync is sync (not async) — paramiko is inherently blocking, called via to_thread"
  - "Xray VLESS+Reality config built inline from VpnConfig fields — no separate template file needed"
  - "SSH retry: 12 attempts x 10s (120s window) — covers Hetzner 20-60s boot + sshd startup time"
  - "SFTP mkdir wrapped in try/except IOError — directory may already exist post-Xray install"

patterns-established:
  - "State persistence pattern: RotationState dataclass + load/save functions with atomic write"
  - "Async-over-sync pattern: blocking I/O functions wrapped in asyncio.to_thread"
  - "Retry pattern: fixed-count retry with sleep for unreliable external operations (SSH, TCP connect)"

requirements-completed: [PRV-01, PRV-02, PRV-03, PRV-04, PRV-05, PRV-06]

# Metrics
duration: 2min
completed: 2026-03-03
---

# Phase 3 Plan 01: Server Provisioning Summary

**Rotation state persistence (JSON + atomic write) and async rotate() lifecycle coroutine using paramiko SSH, asyncio.to_thread, and VLESS+Reality Xray config generation**

## Performance

- **Duration:** 2 min
- **Started:** 2026-03-03T02:53:25Z
- **Completed:** 2026-03-03T02:55:38Z
- **Tasks:** 2
- **Files modified:** 2

## Accomplishments
- `src/state.py`: RotationState dataclass, load_state() (returns None for missing/malformed), save_state() with atomic .tmp rename
- `src/rotation.py`: async rotate() coroutine covering full PRV-01 to PRV-06 lifecycle — destroy old server, provision new, install Xray via SSH, verify VLESS port
- All blocking I/O (Hetzner API, paramiko SSH) wrapped in asyncio.to_thread to keep event loop unblocked
- VLESS+Reality Xray config constructed inline from VpnConfig fields; write via SFTP

## Task Commits

Each task was committed atomically:

1. **Task 1: State persistence module** - `52a06fb` (feat)
2. **Task 2: Rotation engine coroutine** - `4175fe5` (feat)

**Plan metadata:** (docs commit follows)

## Files Created/Modified
- `src/state.py` - RotationState dataclass + load_state() + save_state() with atomic write
- `src/rotation.py` - async rotate() coroutine with full destroy-provision-install-verify lifecycle

## Decisions Made
- rotate() does not call save_state() — kept pure and testable; caller (bot handler) saves state after success. Separates I/O concern from business logic.
- asyncio.to_thread used for all blocking operations: adapter.destroy_server, adapter.create_server, _install_xray_sync. paramiko is inherently synchronous.
- SFTP used instead of stdin echo for config write — more reliable for larger JSON payloads.
- SSH retry: 12 x 10s (120s window). Covers Hetzner's typical 20-60s boot time plus sshd startup.
- VLESS verify: 6 x 10s (60s window). Xray starts near-instantly after systemctl restart.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
- paramiko not installed in system Python 3.9. Installed via pip3 (it was already in pyproject.toml dependencies). The verify step confirmed it works correctly.
- System Python is 3.9 (Apple CLT), not 3.11+ as specified in pyproject.toml. Tests pass regardless since code uses typing.Optional for 3.9 compatibility throughout.

## User Setup Required
None - no external service configuration required beyond existing config.yaml.

## Next Phase Readiness
- rotate() and state persistence are ready for integration in bot command handlers
- Bot's /rotate command needs to call rotate(config, state) then save_state(new_state, config.state_file)
- state.json will be created automatically on first rotation

---
*Phase: 03-server-provisioning*
*Completed: 2026-03-03*
