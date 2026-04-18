---
phase: 11-finalmask-fallback-transports
plan: 02
subsystem: dns, vless-uri, bot-broadcast
tags: [xdns, xicmp, mkcp, finalmask, dns-tunneling, icmp-tunneling, cloudflare-api, vless-uri]

# Dependency graph
requires:
  - phase: 11-finalmask-fallback-transports
    provides: VpnConfig with xdns_enabled/xdns_domain/xicmp_enabled/xicmp_id/mkcp_password, multi-inbound Xray config
  - phase: 04-dns-config-distribution
    provides: update_dns Cloudflare pattern, build_vless_uri, bot broadcast pattern
provides:
  - XDNS DNS record management via Cloudflare API (update_xdns_records)
  - Fallback VLESS URI builders (build_vless_xdns_uri, build_vless_xicmp_uri)
  - Bot broadcast of primary + fallback URIs after rotation
  - config.yaml.example documentation of all fallback fields
affects: [11-03-tests, 12-provider-diversification]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Finalmask JSON in VLESS URI fm= parameter for client-side transport wrapping"
    - "Conditional DNS record upsert (create if missing, update if exists)"
    - "Multi-URI bot broadcast with conditional fallback sections"

key-files:
  created: []
  modified:
    - src/dns.py
    - src/vless.py
    - src/bot.py
    - config.yaml.example
    - tests/test_dns.py
    - tests/test_vless.py

key-decisions:
  - "XDNS URI uses xdns_domain as host (not server IP) since client connects via DNS resolver"
  - "XICMP URI uses server_ip directly since ICMP connects to server without DNS"
  - "NS record only created when missing (idempotent); A record always updated on rotation"
  - "Broadcast message conditionally includes fallback sections based on config flags"

patterns-established:
  - "DNS record upsert pattern: list all records, check existence, create or update"
  - "Finalmask URI builder pattern: JSON -> urlencode -> fm= query param"

requirements-completed: [FM-05, FM-06]

# Metrics
duration: 5min
completed: 2026-04-18
---

# Phase 11 Plan 02: XDNS Record Management, Fallback URI Builders, and Bot Broadcast Summary

**XDNS Cloudflare NS/A record creation, VLESS URI builders for XDNS and XICMP with finalmask, bot broadcasts all enabled transport URIs after rotation**

## Performance

- **Duration:** 5 min
- **Started:** 2026-04-18T23:45:53Z
- **Completed:** 2026-04-18T23:50:36Z
- **Tasks:** 2
- **Files modified:** 6

## Accomplishments
- update_xdns_records creates/updates A record for NS hostname and NS record for tunnel domain via Cloudflare API, following existing update_dns client pattern
- build_vless_xdns_uri produces VLESS URI with kcp transport, DNS resolver finalmask JSON, mtu=130, tti=50 for DNS tunneling
- build_vless_xicmp_uri produces VLESS URI with kcp transport, ICMP id finalmask JSON, mtu=1350, tti=50 for ICMP tunneling
- Both URI builders support optional mkcp-aes128gcm encryption layer via mkcp_password
- Bot _make_rotation_task now calls update_xdns_records and broadcasts primary + fallback URIs conditionally
- config.yaml.example documents all 5 new fallback fields with explanatory comments
- 15 new tests added (4 DNS + 11 VLESS), total test suite: 97 tests passing

## Task Commits

Each task was committed atomically:

1. **Task 1: Add XDNS DNS record management and fallback VLESS URI builders**
   - `396b6f4` (test: RED - failing tests for XDNS records and fallback URIs)
   - `723378d` (feat: GREEN - XDNS record management and URI builders implemented)
2. **Task 2: Wire fallback URIs into bot broadcast and document config**
   - `eb8b8e3` (feat: bot broadcast and config.yaml.example updated)

_TDD: Task 1 has RED (failing test) then GREEN (implementation) commits_

## Files Created/Modified
- `src/dns.py` - Added update_xdns_records for Cloudflare NS/A record upsert
- `src/vless.py` - Added build_vless_xdns_uri and build_vless_xicmp_uri with finalmask JSON encoding
- `src/bot.py` - Wired XDNS record update and fallback URI broadcast into _make_rotation_task
- `config.yaml.example` - Documented xdns_enabled, xdns_domain, xicmp_enabled, xicmp_id, mkcp_password
- `tests/test_dns.py` - 4 new tests for update_xdns_records create/update/skip logic
- `tests/test_vless.py` - 11 new tests for XDNS and XICMP URI builders

## Decisions Made
- XDNS URI uses xdns_domain as host (client connects via DNS resolver, not directly to server)
- XICMP URI uses server_ip directly as host (ICMP connects to server without DNS indirection)
- NS record only created when missing (idempotent) -- A record always updated with new IP on rotation
- Broadcast message conditionally appends fallback sections only when xdns_enabled/xicmp_enabled are True

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required. XDNS requires NS record setup before deployment, documented in config.yaml.example comments.

## Next Phase Readiness
- Full fallback transport stack complete (config -> server-side -> client URIs -> bot broadcast)
- Plan 03 (test coverage) can verify the complete fallback transport stack end-to-end
- XDNS requires actual Cloudflare NS/A record setup before production use

## Self-Check: PASSED

All 6 files verified present. All 3 task commits verified in git log.

---
*Phase: 11-finalmask-fallback-transports*
*Completed: 2026-04-18*
