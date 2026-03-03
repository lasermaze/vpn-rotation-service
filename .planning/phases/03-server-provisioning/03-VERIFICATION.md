---
phase: 03-server-provisioning
verified: 2026-03-02T00:00:00Z
status: passed
score: 11/11 must-haves verified
re_verification: false
---

# Phase 3: Server Provisioning Verification Report

**Phase Goal:** The system can destroy the current VPS and provision a fresh one with Xray installed and verified — using the Hetzner adapter, with rotation queue position persisted across restarts
**Verified:** 2026-03-02
**Status:** PASSED
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths (Plan 03-01)

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Rotation queue position (slot index + server ID) is saved to state.json and survives bot restart | VERIFIED | `RotationState` dataclass in `src/state.py` with `queue_index`, `current_server_id`, `current_provider`, `current_location`, `current_ip`; `save_state()` uses atomic `.tmp`-then-rename write; `load_state()` returns `None` for missing/malformed — 4 passing tests confirm roundtrip |
| 2 | rotate() destroys the current server via the Hetzner adapter | VERIFIED | `src/rotation.py` line 262: `await asyncio.to_thread(adapter.destroy_server, state.current_server_id)` guarded by `if state is not None and state.current_server_id` |
| 3 | rotate() provisions a new server at the next rotation queue slot | VERIFIED | `src/rotation.py` lines 227-286: computes `next_index = (state.queue_index + 1) % len(queue)`, parses slot string, builds `ServerSpec`, calls `await asyncio.to_thread(adapter.create_server, spec)` |
| 4 | rotate() installs Xray on the new server via SSH using config VPN secrets (no new keys generated) | VERIFIED | `_install_xray_sync()` in `src/rotation.py`: SSH retry 12x10s, installs curl/unzip, runs Xray install script, writes config built from `config.vpn` fields (uuid, reality_private_key, reality_short_id, reality_sni, port) via SFTP, restarts service |
| 5 | rotate() verifies the VLESS port is reachable before returning | VERIFIED | `_verify_vless()` in `src/rotation.py` (lines 164-193): `asyncio.open_connection(ip, port)` with 10s timeout, 6 retries with 10s sleep, raises `RuntimeError` on exhaustion |
| 6 | rotate() returns the new server's public IP and slot info on success | VERIFIED | `src/rotation.py` lines 304-311: builds and returns `RotationState(queue_index=next_index, current_server_id=new_server.server_id, current_provider=..., current_location=..., current_ip=new_server.public_ip)` — rotate() is pure, does not call save_state() internally |

**Score (Plan 03-01):** 6/6 truths verified

### Observable Truths (Plan 03-02)

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 7 | Unit tests verify state persistence roundtrip and queue advancement logic | VERIFIED | `tests/test_rotation.py` — 9 tests, all passing: roundtrip, missing file, malformed JSON, atomic write, first-slot selection, queue index advancement, destroy-called/not-called, returned RotationState correctness |
| 8 | Unit tests mock adapter calls so no real Hetzner API is needed for CI | VERIFIED | Tests patch `src.rotation.HetznerAdapter`, `src.rotation._install_xray_sync`, and `src.rotation._verify_vless` — confirmed 9 tests pass in 0.16s with no network activity |
| 9 | Bot /status command reports real current server IP and slot from state.json | VERIFIED | `src/bot.py` `make_status_handler()` lines 76-90: calls `load_state(config.state_file)` and renders IP, provider, location, server_id, and queue slot string |
| 10 | Bot /rotate command (admin only) triggers the full rotation coroutine as a background task | VERIFIED | `src/bot.py` `make_rotate_handler()` line 128: `asyncio.create_task(_do_rotate())` — inner `_do_rotate` awaits `rotate(config, current_state)` and calls `save_state()` on success |
| 11 | Bot responds immediately to /rotate, then sends a completion message with new IP when done | VERIFIED | `src/bot.py` lines 110-128: `reply_text("Rotation started...")` called before `asyncio.create_task()`; completion message `reply_text(f"Rotation complete.\n  New IP: ...")` sent from inside `_do_rotate()` after success |

**Score (Plan 03-02):** 5/5 truths verified

**Combined Score:** 11/11 truths verified

---

## Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `src/state.py` | RotationState dataclass + load_state() + save_state() functions | VERIFIED | Exists, 50 lines, fully substantive — dataclass with 5 fields, load_state handles missing/malformed file, save_state uses atomic .tmp write |
| `src/rotation.py` | rotate() coroutine implementing full destroy-provision-install-verify lifecycle | VERIFIED | Exists, 312 lines, fully substantive — async rotate() with all 7 steps, _install_xray_sync (blocking paramiko), _verify_vless (async), _build_xray_config, _ssh_exec helpers |
| `tests/test_rotation.py` | Unit tests for state module and rotation engine using mock adapter | VERIFIED | Exists, 175 lines, 9 tests — all pass without real API calls; mocks at HetznerAdapter, _install_xray_sync, _verify_vless |
| `src/bot.py` | Updated /status handler reading from state.json + new /rotate admin handler | VERIFIED | Both make_status_handler and make_rotate_handler present; /rotate registered in run_bot() at line 149; /help updated to include `/rotate — Rotate to a new server` |

---

## Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `src/rotation.py` | `src/state.py` | load_state() / save_state() calls | VERIFIED | `from src.state import RotationState` (line 15); rotate() references RotationState in return type; save_state mentioned in docstring — rotate() deliberately does NOT call save_state (kept pure) |
| `src/rotation.py` | `src/providers/hetzner.py` | HetznerAdapter.destroy_server + create_server | VERIFIED | `from src.providers.hetzner import HetznerAdapter` (line 14); `adapter = HetznerAdapter(api_key=...)` (line 249); `await asyncio.to_thread(adapter.destroy_server, ...)` (line 262); `await asyncio.to_thread(adapter.create_server, spec)` (line 286) |
| `src/rotation.py` | `src/config.py` | Config.vpn for UUID/keypair, Config.rotation_queue for next slot | VERIFIED | `config.rotation_queue` (line 227); `config.vpn` (line 127, 298, 300, 301); `config.providers` (line 241) |
| `src/bot.py` | `src/rotation.py` | asyncio.create_task(rotate(config, state)) in /rotate handler | VERIFIED | `from src.rotation import rotate` (line 18); `new_state = await rotate(config, current_state)` (line 116); `asyncio.create_task(_do_rotate())` (line 128) — pattern matches `create_task.*rotate` |
| `src/bot.py` | `src/state.py` | load_state() in /status handler, save_state() in /rotate completion | VERIFIED | `from src.state import load_state, save_state` (line 17); `load_state(config.state_file)` in /status (line 76) and /rotate (line 109); `save_state(new_state, config.state_file)` in _do_rotate success path (line 117) |

---

## Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|----------|
| PRV-01 | 03-01, 03-02 | Bot destroys current VPS via the current provider's adapter | SATISFIED | `adapter.destroy_server(state.current_server_id)` via `asyncio.to_thread` in rotate(), guarded by state != None check |
| PRV-02 | 03-01, 03-02 | Bot creates a new VPS at the next slot in the config-defined rotation queue | SATISFIED | `adapter.create_server(spec)` via `asyncio.to_thread` with ServerSpec built from next queue slot's location config |
| PRV-03 | 03-01 | Bot provisions Xray on new VPS with the same UUID and Reality keypair from config | SATISFIED | `_install_xray_sync()` builds Xray config from `config.vpn` fields (uuid, reality_private_key, reality_short_id, reality_sni); writes via SFTP; no new keys generated |
| PRV-04 | 03-01 | Bot verifies the VLESS connection is healthy before declaring rotation complete | SATISFIED | `_verify_vless()` calls `asyncio.open_connection(ip, config.vpn.port)` with retries; rotate() only returns RotationState after this passes |
| PRV-05 | 03-01, 03-02 | System ships with a Hetzner adapter (primary provider) | SATISFIED | `HetznerAdapter` imported and instantiated in rotate(); provider check raises ValueError for unknown providers; mock tests patch at HetznerAdapter level |
| PRV-06 | 03-01, 03-02 | Rotation queue position is persisted — survives bot restarts | SATISFIED | `RotationState.queue_index` field saved to state.json via `save_state()`; loaded via `load_state()` on bot startup and in /rotate handler; test_save_load_roundtrip confirms persistence |

All 6 required requirement IDs from PLAN frontmatter: SATISFIED.

No orphaned requirements — REQUIREMENTS.md traceability table maps PRV-01 through PRV-06 exclusively to Phase 3 and marks all as Complete.

---

## Anti-Patterns Found

No anti-patterns detected in any phase files:

- No TODO / FIXME / PLACEHOLDER comments in src/state.py, src/rotation.py, src/bot.py, or tests/test_rotation.py
- No empty implementations (return {}, return [], return null)
- No stub handlers (only preventDefault or console.log)
- No orphaned artifacts — all four artifacts are imported and used

The urllib3/LibreSSL warning in test output is pre-existing, unrelated to this phase, and does not affect test outcomes.

---

## Human Verification Required

Two behaviors cannot be verified programmatically:

### 1. Live Rotation Against Real Hetzner API

**Test:** Configure config.yaml with a real Hetzner API key and an SSH key named per config. Run `/rotate` from a Telegram admin account.
**Expected:** Bot replies "Rotation started..." immediately. Within 5 minutes: new Hetzner server appears in Hetzner cloud console, Xray is running on it, VLESS port 443 accepts connections, bot sends "Rotation complete. New IP: X.X.X.X". Old server is deleted.
**Why human:** SSH/Hetzner API calls are mocked in tests. Real network, provisioning timing, and systemctl behavior cannot be verified without live credentials and infrastructure.

### 2. Bot /status Output With Real state.json

**Test:** After a real rotation, run `/status` from the Telegram admin account.
**Expected:** Returns current server IP, provider, location, server ID, and queue slot index matching the real provisioned server.
**Why human:** Requires live bot session and real state.json written by a real rotation.

---

## Gaps Summary

No gaps. All 11 must-have truths verified, all 4 artifacts exist and are substantive and wired, all 5 key links confirmed, all 6 requirement IDs satisfied, no blocking anti-patterns found. The full test suite (25 tests) passes cleanly.

---

_Verified: 2026-03-02_
_Verifier: Claude (gsd-verifier)_
