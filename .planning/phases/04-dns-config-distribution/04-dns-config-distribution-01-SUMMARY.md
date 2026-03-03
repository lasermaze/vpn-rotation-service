---
phase: 04-dns-config-distribution
plan: 01
subsystem: infra
tags: [cloudflare, dns, vless, reality, xray, vpn]

# Dependency graph
requires:
  - phase: 01-foundation
    provides: CloudflareConfig and VpnConfig Pydantic models in src/config.py
  - phase: 03-server-provisioning
    provides: rotation.py pattern for asyncio.to_thread on blocking I/O
provides:
  - update_dns(cf_config, new_ip) — blocking Cloudflare DNS A record updater, TTL=60
  - build_vless_uri(vpn_config) — pure vless:// URI builder using domain as host
affects: [05-rotation-integration, bot.py integration of post-rotation steps]

# Tech tracking
tech-stack:
  added: [cloudflare Python SDK v3]
  patterns: [blocking SDK call wrapped in asyncio.to_thread (same as HetznerAdapter), pure function for URI construction]

key-files:
  created: [src/dns.py, src/vless.py]
  modified: [src/config.py]

key-decisions:
  - "VpnConfig.reality_public_key added as optional field (default empty string) — public key found in client-configs/sing-box-client-russia-reality.json, distinct from stored private key"
  - "build_vless_uri uses vpn_config.domain as host (not raw IP) — domain resolves to new server after DNS update per system design"
  - "update_dns is blocking; callers must use asyncio.to_thread — consistent with HetznerAdapter pattern in rotation.py"

patterns-established:
  - "DNS update: iterate dns.records.list() to find record by name, then call dns.records.update() with ttl=60"
  - "vless:// URI: urllib.parse.urlencode for query params, domain as both host and fragment tag"

requirements-completed: [DNS-01, DNS-02, CFG-02]

# Metrics
duration: 1min
completed: 2026-03-03
---

# Phase 4 Plan 01: DNS + vless URI Builder Summary

**Cloudflare DNS updater (TTL=60) and vless://+Reality URI builder using domain-as-host for rotation-proof client configs**

## Performance

- **Duration:** 1 min
- **Started:** 2026-03-03T03:15:43Z
- **Completed:** 2026-03-03T03:16:45Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments
- Created `src/dns.py` with `update_dns(cf_config, new_ip)` — finds the A record by name, updates it to the new IP with TTL=60 per DNS-02, raises RuntimeError if not found
- Created `src/vless.py` with `build_vless_uri(vpn_config)` — pure function returning a correctly-structured vless:// URI with all Reality parameters
- Added `reality_public_key` field to `VpnConfig` in `src/config.py` (optional, default `""`) — the public key is distinct from the stored private key and was located in `client-configs/sing-box-client-russia-reality.json`

## Task Commits

Each task was committed atomically:

1. **Task 1: DNS updater module (src/dns.py)** - `d9c0a6c` (feat)
2. **Task 2: vless URI builder module (src/vless.py)** - `f88c156` (feat)

**Plan metadata:** (docs commit follows)

## Files Created/Modified
- `src/dns.py` - Cloudflare DNS A record updater; blocking, asyncio.to_thread caller pattern
- `src/vless.py` - vless:// URI builder; pure function, no I/O
- `src/config.py` - Added `reality_public_key: str = ""` field to `VpnConfig`

## Decisions Made
- Added `reality_public_key` to `VpnConfig` as optional field with default `""` — the Reality keypair public key is NOT stored in config.yaml but IS present in working client configs; making it optional allows gradual migration and keeps validators non-breaking
- `build_vless_uri` uses `vpn_config.domain` as the URI host (not the raw server IP) — after rotation the DNS update makes the domain resolve to the new IP, so clients connecting via domain always reach the correct server
- `update_dns` is a blocking function following the same `asyncio.to_thread` wrapper convention established by HetznerAdapter in `rotation.py`

## Deviations from Plan

None - plan executed exactly as written. The public key discovery in `client-configs/` was anticipated by the plan's NOTE on public key.

## Issues Encountered
- `cloudflare` Python package was not installed in the system Python environment. Installed via `pip3 install cloudflare` (Rule 3 — blocking import). This is a planned dependency; import verification confirmed success.

## User Setup Required
None - no external service configuration required for this plan. The `reality_public_key` value from `client-configs/sing-box-client-russia-reality.json` (`<your-reality-public-key>`) should be added to `config.yaml` under `vpn.reality_public_key` when deploying.

## Next Phase Readiness
- Both utility modules are ready to be called by `bot.py` / `rotation.py` after a rotation completes
- `update_dns` and `build_vless_uri` are the two integration points Phase 5 will wire into the rotation flow
- No blockers

## Self-Check: PASSED

- FOUND: src/dns.py
- FOUND: src/vless.py
- FOUND: .planning/phases/04-dns-config-distribution/04-dns-config-distribution-01-SUMMARY.md
- FOUND commit d9c0a6c (feat(04-01): add DNS updater module)
- FOUND commit f88c156 (feat(04-01): add vless URI builder module)

---
*Phase: 04-dns-config-distribution*
*Completed: 2026-03-03*
