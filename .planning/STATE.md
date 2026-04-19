---
gsd_state_version: 1.0
milestone: v26.3
milestone_name: milestone
status: unknown
last_updated: "2026-04-19T00:03:27.624Z"
progress:
  total_phases: 12
  completed_phases: 9
  total_plans: 20
  completed_plans: 20
---

# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-03-02)

**Core value:** When the current server gets blocked, rotation completes automatically — the user's config keeps working within minutes.
**Current focus:** Phase 11 COMPLETE — Finalmask Fallback Transports (3 of 3 plans complete)

## Current Position

Phase: 11 of 13 (Finalmask Fallback Transports) -- COMPLETE
Plan: 3 of 3 in phase -- Plan 3 COMPLETE
Status: Phase 11 complete -- all fallback transport tests verified, 100 tests passing
Last activity: 2026-04-18 -- Phase 11 plan 03 complete: Fallback transport test coverage. 3 new gap tests (firewall regression, bot broadcast conditional). 100 total tests, zero regressions. Commits: f155aaa..d24c41d.

Progress: [██████████] 100%

## Performance Metrics

**Velocity:**
- Total plans completed: 5
- Average duration: 2 min
- Total execution time: 10 min

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 01-foundation | 3 | 6 min | 2 min |
| 02-bot-core | 1 | 2 min | 2 min |

**Recent Trend:**
- Last 5 plans: 01-01 (1 min), 01-02 (3 min), 01-03 (2 min), 02-01 (2 min), 03-01 (2 min)
- Trend: consistent 2 min average

*Updated after each plan completion*

| 03-server-provisioning | 1 | 2 min | 2 min |
| Phase 03-server-provisioning P02 | 2 | 2 tasks | 2 files |
| Phase 04-dns-config-distribution P01 | 1 | 2 tasks | 3 files |
| Phase 04-dns-config-distribution P02 | 2 | 2 tasks | 3 files |
| Phase 05-user-outage-reporting P01 | 1 | 1 tasks | 1 files |
| Phase 05-user-outage-reporting P02 | 2 | 1 tasks | 1 files |
| Phase 07-interactive-installation-script-with-guided-setup P01 | 2 | 2 tasks | 1 files |
| Phase 07 P02 | 2 | 2 tasks | 1 files |
| Phase 07-interactive-installation-script-with-guided-setup P03 | 2 | 1 tasks | 1 files |
| Phase 09-transport-upgrade P01 | 7 min | 2 tasks | 3 files |
| Phase 09 P02 | 2min | 2 tasks | 4 files |
| Phase 10-sni-pool P01 | 2min | 2 tasks | 6 files |
| Phase 10-sni-pool P02 | 2min | 2 tasks | 3 files |
| Phase 11-finalmask P01 | 6min | 2 tasks | 4 files |
| Phase 11-finalmask P02 | 5min | 2 tasks | 6 files |
| Phase 11-finalmask P03 | 5min | 2 tasks | 2 files |

## Accumulated Context

### Decisions

Decisions are logged in PROJECT.md Key Decisions table.
Recent decisions affecting current work:

- Architecture: Rotate server IP, not VPN keys — key rotation requires config redistribution; IP rotation just needs a DNS update
- Protocol: VLESS+Reality on Xray — proven functional in Russia 2026, existing working config on <server-ip>
- Adapter pattern: One module per cloud provider, no changes to rotation logic when adding providers
- Control plane: Telegram bot — accessible in Russia, familiar UX
- [01-01] PEP 517 setuptools backend (no setup.py) — modern Python packaging standard
- [01-01] rotation_queue uses "provider:location" string format — extensible to any cloud provider without code changes
- [01-01] VPN secrets in config.yaml vpn section — constant across rotations, only IP changes on rotation
- [01-02] typing.List/Dict/Set used instead of built-in generics — Python 3.9 system compatibility for tests
- [01-02] Placeholder validator rejects YOUR_* values at load_config() time — early failure vs late API error
- [01-02] HetznerAdapter polls status every 5s up to 150s — balances latency vs reliability for server provisioning
- [01-03] pytest fixtures (valid_config_dict + config_file) replace ad-hoc tempfile pattern — cleaner isolation, DRY
- [01-03] test_new_location_no_code_change mutates fixture dict inline — proves CONF-05 structurally
- [01-03] test_mock_adapter_satisfies_interface defines MockAdapter inline — self-contained CONF-06 proof
- [Phase 02-bot-core]: Closure factory pattern for handlers — pure, testable, no global state
- [Phase 02-bot-core]: Admin guard layered after allowlist — non-allowlisted users never see any response
- [Phase 02-bot-core]: run_bot() calls app.run_polling() — correct v21 blocking entrypoint
- [Phase 03-server-provisioning]: rotate() does not call save_state() — kept pure and testable; caller saves state
- [Phase 03-server-provisioning]: asyncio.to_thread wraps blocking I/O (Hetzner adapter, paramiko SSH) to avoid blocking event loop
- [Phase 03-server-provisioning]: Xray VLESS+Reality config built inline from VpnConfig fields — no separate template file
- [Phase 03-server-provisioning]: asyncio.create_task used for background rotation so handler returns immediately during 2-5min provisioning
- [Phase 03-server-provisioning]: save_state() called only on successful rotation — failed rotation leaves previous state.json intact
- [Phase 04-dns-config-distribution]: VpnConfig.reality_public_key added as optional field — public key found in client-configs, distinct from stored private key
- [Phase 04-dns-config-distribution]: build_vless_uri uses vpn_config.domain as host — domain resolves to new server after DNS update
- [Phase 04-dns-config-distribution]: update_dns is blocking; callers use asyncio.to_thread — consistent with HetznerAdapter pattern
- [Phase 04-dns-config-distribution]: broadcast to all_user_ids = allowed_user_ids + [admin_user_id] — admin always notified even if also in allowed list
- [Phase 04-dns-config-distribution]: no separate admin-only completion reply — vless:// broadcast to all users replaces it
- [Phase 04-dns-config-distribution]: parse_mode=Markdown for vless:// broadcast so URI renders in monospace code block
- [Phase 05-user-outage-reporting]: Extracted _make_rotation_task as module-level coroutine — eliminates duplication between /rotate and /report
- [Phase 05-user-outage-reporting]: No pattern= filter on CallbackQueryHandler — only one callback source; handler checks query.data internally
- [Phase 05-user-outage-reporting]: /report available to all registered users via is_allowed guard — not admin-only
- [Phase 05-user-outage-reporting]: cancel callback test extracts edit_message_text text via .args[0] with .kwargs fallback — handles positional vs keyword arg call style
- [Phase 07-interactive-installation-script-with-guided-setup]: from __future__ import annotations added so install.py imports on Python 3.9 while enforcing 3.11+ at runtime
- [Phase 07-interactive-installation-script-with-guided-setup]: Vultr SSH key registration matches by name (not fingerprint) — Vultr API list_keys does not expose fingerprint
- [Phase 07-interactive-installation-script-with-guided-setup]: _SSH_KEY_REGISTRARS dispatch dict for provider SSH key registration — custom providers fall back to manual prompt
- [Phase 07-02]: paramiko/datetime at top-level imports — both are hard dependencies; src.* deferred inside _run_first_rotation() to avoid import side effects
- [Phase 07-02]: _ssh_exec copied verbatim from rotation.py — install.py is self-contained for deployment; asyncio loop guard added before asyncio.run()
- [Phase 07-03]: 15 tests implemented (action block authoritative over behavior spec which listed 10 names)
- [Phase 09-01]: Port changed from 443 to 8443 to avoid TSPU fingerprinting of VLESS+Reality on standard HTTPS port
- [Phase 09-01]: XHTTP transport replaces TCP to defeat DPI flow-based detection of xtls-rprx-vision
- [Phase 09-01]: Mux with padding added at inbound settings level per Xray v26.3 config schema
- [Phase 09-01]: TLS fragment uses tlshello packets with 100-200 byte length and 10-20ms interval
- [Phase 09-01]: Xray version pinned via --version flag in install-release.sh to ensure XHTTP support
- [Phase 09]: [Phase 09-02]: Removed flow=xtls-rprx-vision entirely from URI builder -- XHTTP transport does not use vision flow
- [Phase 09]: [Phase 09-02]: Changed URI type param from tcp to xhttp to match server-side XHTTP transport
- [Phase 10-01]: _build_xray_config takes explicit sni param instead of reading list -- keeps function deterministic and testable
- [Phase 10-01]: _install_xray_sync receives chosen_sni to forward to config builder -- SNI selection happens once in rotate()
- [Phase 10-01]: build_vless_uri falls back to first pool entry when current_sni is empty -- graceful default for pre-pool state
- [Phase 10-02]: Fixture and mock SNI fields updated to list format to match plan 01 signature changes
- [Phase 10-02]: Backward-compat tests verify single-string config normalizes and old state.json without current_sni defaults gracefully
- [Phase 11-01]: Fallback inbounds share same UUID as primary -- single client identity across transports
- [Phase 11-01]: Sniffing settings shared across all inbounds for consistent traffic detection
- [Phase 11-01]: mkcp-aes128gcm placed after xdns/xicmp in finalmask udp array (outermost first)
- [Phase 11-01]: XICMP sysctl persisted to /etc/sysctl.d/99-xicmp.conf for reboot survival
- [Phase 11-01]: Primary inbound has no tag field (unchanged) -- only fallback inbounds are tagged
- [Phase 11-02]: XDNS URI uses xdns_domain as host (client connects via DNS resolver, not directly to server)
- [Phase 11-02]: XICMP URI uses server_ip directly as host (ICMP connects to server without DNS indirection)
- [Phase 11-02]: NS record only created when missing (idempotent) -- A record always updated on rotation
- [Phase 11-02]: Broadcast message conditionally appends fallback sections based on config flags
- [Phase 11-03]: Most plan-specified tests already existed from Plans 01/02 TDD -- only gaps filled to avoid duplication
- [Phase 11-03]: Bot fallback tests mock the full rotation pipeline to verify conditional URI inclusion

### Roadmap Evolution

- Phase 7 added: Interactive installation script with guided setup
- Phase 8 added: Rotate servers without rotating client keys — keep stable keys per user but swap underlying server IPs
- Phase 9 added: Transport upgrade — Xray v26.3+, XHTTP/3 primary, TLS fragment, mux, non-443 port
- Phase 10 added: SNI pool and Xray version pinning — replace hardcoded microsoft.com, pin Xray >= v26.3, Aparecium-safe
- Phase 11 added: Finalmask fallback transports — XDNS and XICMP emergency tunneling when Reality is blocked
- Phase 12 added: Provider diversification — drop blocked Hetzner ranges, add obscure EU providers
- Phase 13 added: Multi-hop relay — Russian VPS first hop to bypass cross-border DPI

### Pending Todos

None yet.

### Blockers/Concerns

None yet.

## Session Continuity

Last session: 2026-04-18
Stopped at: Completed 11-03-PLAN.md -- Fallback transport test coverage. 3 gap tests added, 100 total pass. Phase 11 complete (3 of 3 plans).
Resume file: None
