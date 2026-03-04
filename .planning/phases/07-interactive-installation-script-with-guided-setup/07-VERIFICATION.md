---
phase: 07-interactive-installation-script-with-guided-setup
verified: 2026-03-03T00:00:00Z
status: passed
score: 12/12 must-haves verified
re_verification: false
gaps: []
human_verification:
  - test: "Run `python install.py` on a fresh machine without any config"
    expected: "Welcome header appears, script walks through all 8 stages interactively, writes config.yaml, provisions control server, triggers first rotation, prints VLESS URI"
    why_human: "Interactive input/output cannot be verified programmatically without mocking all stdin; real cloud API calls require live credentials"
  - test: "Verify SSH key registration is idempotent"
    expected: "Running install.py a second time with the same SSH public key does not create a duplicate key in Hetzner or Vultr — it finds and reuses the existing one"
    why_human: "Requires live Hetzner/Vultr API credentials to test"
  - test: "Verify control server systemd service starts and bot connects to Telegram"
    expected: "After `stage_deploy_control_server` completes, `systemctl status vpn-rotation` shows 'active (running)' on the control server"
    why_human: "Requires a live cloud account and an SSH-accessible control server"
---

# Phase 7: Interactive Installation Script — Verification Report

**Phase Goal:** A single `install.py` script takes a user from zero to a fully operational VPN rotation service — checking prerequisites, configuring providers (with SSH key auto-registration), generating VPN secrets, writing config.yaml, deploying the control server, and provisioning the first VPN instance.
**Verified:** 2026-03-03
**Status:** PASSED
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Running `python install.py` greets the user with a welcome header and begins guided setup | VERIFIED | `main()` calls `section("VPN Rotation Service — Installation")` then each stage sequentially; `if __name__ == "__main__": main()` entrypoint confirmed at line 879 |
| 2 | Script checks Python 3.11+, SSH key, and pip deps — offering to fix each missing prerequisite | VERIFIED | `stage_prerequisites()` (lines 77-144): version check at line 88 (`sys.exit(1)` on fail), SSH key search + `ssh-keygen` offer, `hcloud` import check + `pip install -e .` offer |
| 3 | User configures one or more providers; SSH public key is registered with each provider API automatically | VERIFIED | `stage_providers()` (lines 224-287) prompts for N providers; calls `_register_ssh_key()` dispatch to `_register_ssh_key_hetzner()` / `_register_ssh_key_vultr()` |
| 4 | Hetzner SSH key registration is idempotent (fingerprint-based); Vultr by name | VERIFIED | `_register_ssh_key_hetzner()` computes MD5 fingerprint, calls `get_all(fingerprint=fingerprint)` and returns existing name if found (lines 151-177). Vultr matches by name (lines 180-202) |
| 5 | User generates a new Reality keypair automatically OR pastes existing private key and has public key derived | VERIFIED | `stage_vpn_secrets()` (lines 325-376): `confirm()` branch calls `_generate_reality_keypair()` or `_derive_public_key(priv)`. Round-trip verified by test suite |
| 6 | Script collects Cloudflare and Telegram credentials | VERIFIED | `stage_cloudflare()` (lines 383-404): api_key, zone_id, record_name. `stage_telegram()` (lines 411-445): bot_token, admin_user_id, allowed_user_ids with admin auto-included |
| 7 | Script builds config dict, shows redacted summary, validates with pydantic, and writes config.yaml atomically only after user confirms | VERIFIED | `stage_review_and_write()` (lines 512-551): `_redacted_config()` hides secrets, `Config.model_validate()` pre-validation, `write_config_yaml()` uses `NamedTemporaryFile + shutil.move` atomic pattern |
| 8 | Script provisions control server, deploys via SFTP, and starts vpn-rotation systemd service | VERIFIED | `stage_deploy_control_server()` (lines 737-771): provisions via `_provision_control_server()`, deploys via `_deploy_via_ssh()` which includes apt-get, SFTP whitelist upload, venv install, systemd unit write, and `systemctl enable + start` |
| 9 | Script triggers first VPN rotation inline using asyncio.run(rotate()), updates DNS, and prints VLESS URI | VERIFIED | `stage_first_rotation()` (lines 800-824) calls `asyncio.run(_run_first_rotation())` which imports and calls `rotate(config, None)`, `save_state()`, `update_dns()`, `build_vless_uri()` |
| 10 | Done section prints control server IP and VLESS URI in readable format | VERIFIED | `main()` lines 863-876: prints control_ip, VLESS connection string with clear label, fallback message if no VLESS generated |
| 11 | Errors during deploy or rotation are caught with clear message — no uncaught tracebacks | VERIFIED | Both `stage_deploy_control_server()` and `stage_first_rotation()` wrap their calls in `try/except Exception`, print error, offer `confirm("Continue anyway?")` or `sys.exit(1)` |
| 12 | All 15 unit tests for pure functions pass without network or cloud API access | VERIFIED | `pytest tests/test_install.py -v` → 15 passed, 0 failed. Full suite: 54 passed, 0 failed |

**Score:** 12/12 truths verified

---

### Required Artifacts

| Artifact | Expected | Min Lines | Actual Lines | Status | Details |
|----------|----------|-----------|-------------|--------|---------|
| `install.py` | Single-file interactive installer (all 8 stages) | 500 | 880 | VERIFIED | 28 functions, all stages implemented substantively |
| `tests/test_install.py` | Unit tests for install.py pure functions | 60 | 138 | VERIFIED | 15 tests across 3 test classes |

---

### Key Link Verification

All key links from PLAN frontmatter verified present and wired:

| From | To | Via | Pattern | Status | Evidence |
|------|----|-----|---------|--------|---------|
| `stage_providers()` | Hetzner/Vultr SSH key registration APIs | `_register_ssh_key_hetzner()` / `_register_ssh_key_vultr()` | `_register_ssh_key_` | WIRED | Lines 151, 180; called at line 275 from `stage_providers()` |
| `stage_vpn_secrets()` | cryptography X25519 | `_generate_reality_keypair()` / `_derive_public_key()` | `_generate_reality_keypair\|_derive_public_key` | WIRED | Both defined (lines 294, 308); called at lines 338, 344 |
| `stage_review_and_write()` | config.yaml on disk | `write_config_yaml()` atomic write | `write_config_yaml` | WIRED | Defined at line 500 (temp+rename); called at line 551 |
| `stage_deploy_control_server()` | cloud provider API | `_provision_control_server()` using hcloud/vultr SDK | `_provision_control_server` | WIRED | Defined at line 648; called at line 754 |
| `_deploy_via_ssh()` | control server /opt/vpn-rotation/ | paramiko SSH + SFTP | `_deploy_via_ssh` | WIRED | Defined at line 683; called at line 764 |
| `stage_first_rotation()` | `src/rotation.rotate()` | `asyncio.run(_run_first_rotation(config_path))` | `asyncio.run.*rotate` | WIRED | Line 819: `asyncio.run(_run_first_rotation(config_path))`; `_run_first_rotation` imports and calls `rotate(config, None)` at line 788 |
| `tests/test_install.py` | `install._generate_reality_keypair` | direct import | `from install import` | WIRED | Line 14: `from install import (_build_rotation_queue, _derive_public_key, _generate_reality_keypair)` |

---

### Requirements Coverage

INST-* requirements are defined in ROADMAP.md Phase 7 (not in REQUIREMENTS.md traceability table — REQUIREMENTS.md covers v1 BOT/CONF/PRV/DNS/CFG/RPT/ADM IDs only).

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|---------|
| INST-01 | 07-01, 07-03 | Script checks Python 3.11+, SSH key, pip deps — offering to fix each | SATISFIED | `stage_prerequisites()` lines 77-144: all three checks with fix offers |
| INST-02 | 07-01 | User configures one or more providers; SSH public key registered with each provider API automatically | SATISFIED | `stage_providers()` + `_register_ssh_key_hetzner()` / `_register_ssh_key_vultr()` |
| INST-03 | 07-01, 07-03 | Script generates fresh Reality keypair or derives public key from pasted private key | SATISFIED | `_generate_reality_keypair()` + `_derive_public_key()`; tested by 9 test cases |
| INST-04 | 07-01 | Script collects Cloudflare and Telegram credentials | SATISFIED | `stage_cloudflare()` + `stage_telegram()` |
| INST-05 | 07-01, 07-03 | Script builds config.yaml in memory, validates, shows summary, writes atomically only after confirm | SATISFIED | `stage_review_and_write()` with `Config.model_validate()` + atomic `write_config_yaml()` |
| INST-06 | 07-02 | Script provisions control server, deploys bot via SSH/SFTP, starts vpn-rotation systemd service | SATISFIED | `stage_deploy_control_server()` + `_deploy_via_ssh()` with SFTP whitelist and systemctl |
| INST-07 | 07-02 | Script triggers first VPN rotation inline, updates DNS, prints VLESS connection string | SATISFIED | `stage_first_rotation()` via `asyncio.run(_run_first_rotation())` → `rotate()` + `update_dns()` + `build_vless_uri()` |

**All 7 INST requirements satisfied.**

Note: INST-* IDs are not in REQUIREMENTS.md traceability table — they are Phase 7-specific requirements defined only in ROADMAP.md. No orphaned requirements found.

---

### Anti-Patterns Found

No blockers or warnings found:

- No TODO/FIXME/HACK/PLACEHOLDER comments in `install.py` or `tests/test_install.py`
- No stub patterns (`return {}`, `return []`, empty handlers) detected
- No `pass` statements in core logic (only two: IOError suppression in `_sftp_put_dir` and RuntimeError suppression in asyncio loop guard — both correctly intentional with comments)
- No console.log-only implementations

---

### Human Verification Required

#### 1. Full interactive run from zero to VLESS URI

**Test:** On a fresh machine with valid Hetzner API key, run `python install.py` and proceed through all 8 stages.
**Expected:** Welcome header displays, all 8 section headers appear, config.yaml is written, a cloud VM is provisioned, the bot service starts, and a `vless://` URI is printed at the end.
**Why human:** Interactive stdin cannot be exercised programmatically; requires live cloud credentials and real network.

#### 2. SSH key idempotency in Hetzner and Vultr

**Test:** Run `install.py` twice with the same operator SSH key. On the second run, do not create a new key — reuse the existing one.
**Expected:** Hetzner: "SSH key already registered as '...'" message. Vultr: key found by name, UUID returned without re-registration.
**Why human:** Requires live API credentials; fingerprint lookup depends on actual Hetzner response.

#### 3. Control server systemd service

**Test:** After `stage_deploy_control_server` completes, SSH into the control server and run `systemctl status vpn-rotation`.
**Expected:** Status shows `active (running)`, no crash loops.
**Why human:** Requires SSH access to a live provisioned cloud VM.

---

### Gaps Summary

No gaps. All 12 observable truths verified, all 7 INST requirements satisfied, both required artifacts exist at >minimum line count, all 6 key links verified as wired, 15/15 unit tests pass, full 54-test suite clean.

---

## Commit Evidence

| Commit | Description |
|--------|-------------|
| `08a1f43` | feat(07-01): create install.py scaffold with stages 1-4 |
| `c8481d4` | feat(07-01): add stages 5-6, main(), and `from __future__ import annotations` |
| `2c1b4a9` | feat(07-02): add `stage_deploy_control_server()` with paramiko SSH deployment |
| `d946a7d` | feat(07-02): add `stage_first_rotation()` and complete `main()` wiring |
| `38d7d54` | feat(07-03): add unit tests for install.py pure functions |

All 5 commits verified present in git log.

---

_Verified: 2026-03-03_
_Verifier: Claude (gsd-verifier)_
