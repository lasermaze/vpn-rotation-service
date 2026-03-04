---
phase: 07-interactive-installation-script-with-guided-setup
plan: 02
subsystem: infra
tags: [installer, interactive, paramiko, sftp, systemd, asyncio, hcloud, vultr]

# Dependency graph
requires:
  - phase: 07-01
    provides: install.py stages 1-6 (16 functions, config.yaml write, keypair gen)
  - phase: 03-server-provisioning
    provides: rotate() function and RotationState interface
  - phase: 04-dns-config-distribution
    provides: update_dns() and build_vless_uri() functions
provides:
  - install.py complete with all 8 stages (26 required functions, 880 lines)
  - stage_deploy_control_server() — provisions control server, deploys via SFTP, starts systemd
  - stage_first_rotation() — calls asyncio.run(_run_first_rotation()) for first VPN provisioning
  - Done section printing control server IP and VLESS URI
affects: []

# Tech tracking
tech-stack:
  added: [paramiko (SSH/SFTP), asyncio.run() for blocking inline rotation]
  patterns:
    - SSH retry loop (12 attempts x 10s) reused from rotation.py::_install_xray_sync
    - _sftp_put_dir recursive directory upload via paramiko SFTP
    - Provider dispatch dict (_PROVISION_FNS) for control server provisioning
    - asyncio event loop guard (asyncio.get_running_loop() check) before asyncio.run()
    - Deferred src.* imports inside coroutine to avoid circular imports at module load time

key-files:
  created: []
  modified:
    - install.py

key-decisions:
  - "paramiko imported at top-level (not deferred) — _ssh_exec type annotation references it and it is a hard dep"
  - "datetime imported at top-level — used in _provision_hetzner/_provision_vultr for server name generation"
  - "_run_first_rotation defers src.* imports (load_config, rotate, save_state, build_vless_uri, update_dns) to avoid import side effects when install.py is imported in tests"
  - "asyncio.get_running_loop() guard prevents double-loop error if stage_first_rotation is ever called from async context"
  - "_ssh_exec copied verbatim from rotation.py rather than importing it — avoids circular dependency chain at install time"

patterns-established:
  - "Control server deploy: provision → SSH retry loop → apt install python3/venv → SFTP whitelist upload → venv install → systemd unit write → systemctl enable+start"
  - "First rotation: asyncio.run(_run_first_rotation()) calls rotate(config, None) then save_state + update_dns + build_vless_uri inline"
  - "Error handling: all stage_* functions catch exceptions, print error, offer continue-or-exit via confirm()"

requirements-completed: [INST-06, INST-07]

# Metrics
duration: 2min
completed: 2026-03-04
---

# Phase 7 Plan 02: Control Server Deployment and First Rotation Summary

**Stages 7-8 added to install.py: paramiko SSH/SFTP control server deployment with systemd service setup, and inline first VPN rotation calling existing rotate() function, completing the installer at 880 lines with 28 functions**

## Performance

- **Duration:** ~2 min
- **Started:** 2026-03-04T03:41:32Z
- **Completed:** 2026-03-04T03:44:00Z
- **Tasks:** 2
- **Files modified:** 1

## Accomplishments

- Full stage_deploy_control_server() with Hetzner and Vultr control server provisioning, SSH/SFTP deployment, systemd service install
- SSH retry loop (12 attempts × 10s) matches rotation.py pattern — consistent across all SSH operations
- _sftp_put_dir() recursively uploads src/ directory preserving structure
- _SYSTEMD_UNIT writes vpn-rotation.service with ExecStart pointing to src/main.py inside the venv
- stage_first_rotation() calls asyncio.run(_run_first_rotation()) which calls rotate(config, None), save_state, update_dns, build_vless_uri in sequence
- asyncio event loop guard prevents errors if called from async context
- main() fully wired with all 8 stages ending in a Done section with control server IP and VLESS URI
- install.py: 880 lines, 28 functions (26 required + _register_ssh_key + _redacted_config from Plan 01)

## Task Commits

Each task was committed atomically:

1. **Task 1: Add stage_deploy_control_server() with paramiko SSH deployment** - `2c1b4a9` (feat)
2. **Task 2: Add stage_first_rotation() and complete main() wiring** - `d946a7d` (feat)

**Plan metadata:** _(docs commit follows)_

## Files Created/Modified

- `install.py` — Added stages 7-8: _SYSTEMD_UNIT constant, _control_server_type(), _provision_hetzner(), _provision_vultr(), _provision_control_server(), _sftp_put_dir(), _ssh_exec(), _deploy_via_ssh(), stage_deploy_control_server(), _run_first_rotation() (async), stage_first_rotation(); updated main() with full 8-stage wiring and Done section

## Decisions Made

- `paramiko` and `datetime` moved to top-level imports — both are hard dependencies needed at module load time
- `src.*` imports (load_config, rotate, etc.) deferred inside `_run_first_rotation()` coroutine — avoids import side effects and circular dependency issues when install.py is imported outside the project root
- `_ssh_exec` copied verbatim from `src/rotation.py` rather than imported — install.py is designed to be self-contained for deployment
- asyncio event loop guard (`asyncio.get_running_loop()`) added before `asyncio.run()` — protects against being called from an async REPL or test runner

## Deviations from Plan

### Auto-fixed Issues

None — plan executed exactly as written with one minor structural improvement (top-level imports for paramiko/datetime instead of deferred, since they are hard dependencies).

## Issues Encountered

None.

## User Setup Required

None — the installer collects all credentials interactively at runtime.

## Next Phase Readiness

- `install.py` is fully complete with all 8 stages
- Plan 03 (if any) would add documentation or testing for the installer
- All requirements INST-06 and INST-07 addressed

---
*Phase: 07-interactive-installation-script-with-guided-setup*
*Completed: 2026-03-04*

## Self-Check: PASSED

- install.py: FOUND
- 07-02-SUMMARY.md: FOUND
- Commit 2c1b4a9 (Task 1): FOUND
- Commit d946a7d (Task 2): FOUND
