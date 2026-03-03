# Project State

## Project Reference

See: .planning/PROJECT.md (updated 2026-03-02)

**Core value:** When the current server gets blocked, rotation completes automatically — the user's config keeps working within minutes.
**Current focus:** Phase 1 — Foundation

## Current Position

Phase: 1 of 6 (Foundation)
Plan: 2 of TBD in current phase
Status: In progress
Last activity: 2026-03-03 — Plan 02 complete: config loader, ProviderAdapter interface, HetznerAdapter

Progress: [██░░░░░░░░] 10%

## Performance Metrics

**Velocity:**
- Total plans completed: 2
- Average duration: 2 min
- Total execution time: 4 min

**By Phase:**

| Phase | Plans | Total | Avg/Plan |
|-------|-------|-------|----------|
| 01-foundation | 2 | 4 min | 2 min |

**Recent Trend:**
- Last 5 plans: 01-01 (1 min), 01-02 (3 min)
- Trend: —

*Updated after each plan completion*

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

### Pending Todos

None yet.

### Blockers/Concerns

None yet.

## Session Continuity

Last session: 2026-03-03
Stopped at: Completed 01-02-PLAN.md — config loader, ProviderAdapter interface, HetznerAdapter
Resume file: None
