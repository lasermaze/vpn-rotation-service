---
phase: 11-finalmask-fallback-transports
plan: 01
subsystem: vpn-config, server-provisioning
tags: [xray, xdns, xicmp, mkcp, finalmask, dns-tunneling, icmp-tunneling, multi-inbound]

# Dependency graph
requires:
  - phase: 09-transport-upgrade
    provides: XHTTP+Reality config builder, mux/padding, TLS fragment
  - phase: 10-sni-pool
    provides: SNI pool support, _build_xray_config(vpn_config, sni) signature
provides:
  - VpnConfig with xdns_enabled, xdns_domain, xicmp_enabled, xicmp_id, mkcp_password fields
  - Multi-inbound Xray config generation (primary + XDNS + XICMP)
  - Fallback transport firewall and sysctl provisioning
affects: [11-02-client-uri, 11-03-tests, 12-provider-diversification]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Multi-inbound Xray config with conditional fallback transports"
    - "Finalmask UDP array for XDNS/XICMP outermost obfuscation"
    - "Conditional firewall/sysctl provisioning based on config flags"

key-files:
  created: []
  modified:
    - src/config.py
    - src/rotation.py
    - tests/test_config.py
    - tests/test_rotation.py

key-decisions:
  - "Fallback inbounds share same UUID as primary -- single client identity across transports"
  - "Sniffing settings shared across all inbounds -- consistent traffic detection"
  - "mkcp_password applied as second finalmask entry after xdns/xicmp (outermost first)"
  - "XICMP sysctl persisted to /etc/sysctl.d/99-xicmp.conf for reboot survival"

patterns-established:
  - "Conditional inbound append pattern: build primary first, append fallbacks based on config flags"
  - "make_config_mock accepts **vpn_overrides for flexible test setup"

requirements-completed: [FM-01, FM-02, FM-03, FM-04, FM-07]

# Metrics
duration: 6min
completed: 2026-04-18
---

# Phase 11 Plan 01: Fallback Transport Config and Multi-Inbound Builder Summary

**VpnConfig extended with XDNS/XICMP fallback fields; _build_xray_config produces 1-3 inbounds with finalmask; provisioning opens UDP/53 and configures ICMP sysctl**

## Performance

- **Duration:** 6 min
- **Started:** 2026-04-18T23:37:24Z
- **Completed:** 2026-04-18T23:43:02Z
- **Tasks:** 2
- **Files modified:** 4

## Accomplishments
- VpnConfig schema extended with 5 fallback transport fields (xdns_enabled, xdns_domain, xicmp_enabled, xicmp_id, mkcp_password), all defaulting to disabled for backward compatibility
- _build_xray_config conditionally generates XDNS inbound (port 53, mKCP, finalmask xdns) and XICMP inbound (port 1, mKCP, finalmask xicmp) alongside primary XHTTP+Reality inbound
- _install_xray_sync conditionally opens UDP/53 for XDNS and configures iptables+sysctl for XICMP
- 18 new tests added (7 config + 11 rotation), total test suite: 82 tests passing

## Task Commits

Each task was committed atomically:

1. **Task 1: Add fallback transport fields to VpnConfig with validation**
   - `d9ab21d` (test: RED - failing tests for config fields)
   - `fc8ee2f` (feat: GREEN - VpnConfig fallback fields implemented)
2. **Task 2: Update Xray config builder for multi-inbound and provisioning**
   - `2785ff9` (test: RED - failing tests for multi-inbound)
   - `3b12698` (feat: GREEN - multi-inbound config and provisioning)

_TDD: each task has RED (failing test) then GREEN (implementation) commits_

## Files Created/Modified
- `src/config.py` - Added 5 fallback transport fields and xdns_domain model_validator
- `src/rotation.py` - Multi-inbound _build_xray_config and fallback firewall/sysctl in _install_xray_sync
- `tests/test_config.py` - 7 new tests for fallback config defaults, validation, and combined loading
- `tests/test_rotation.py` - 11 new tests for multi-inbound generation and provisioning commands

## Decisions Made
- Fallback inbounds share same UUID as primary -- single client identity across all transports
- Sniffing settings (http, tls destOverride) shared across all inbounds for consistent behavior
- mkcp-aes128gcm finalmask entry placed after xdns/xicmp entry (xdns/xicmp must be outermost)
- XICMP sysctl persisted to /etc/sysctl.d/99-xicmp.conf so kernel ICMP ignore survives reboot
- Primary inbound has no "tag" field (unchanged from before) -- only fallback inbounds are tagged

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed test_build_xray_config_both_fallbacks tag collection**
- **Found during:** Task 2 (GREEN phase)
- **Issue:** Test collected tags from all inbounds including primary which has no tag field, causing KeyError
- **Fix:** Changed to `ib.get("tag") for ib in xray["inbounds"] if "tag" in ib` to skip untagged primary
- **Files modified:** tests/test_rotation.py
- **Verification:** All 11 rotation fallback tests pass
- **Committed in:** 3b12698 (part of Task 2 GREEN commit)

---

**Total deviations:** 1 auto-fixed (1 bug)
**Impact on plan:** Minor test fix, no scope creep.

## Issues Encountered
None

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- Config fields and server-side config builder ready for Plan 02 (client URI builder)
- Plan 03 (test coverage) can verify the complete fallback transport stack
- XDNS requires DNS NS record setup before actual deployment (documented in research)

---
*Phase: 11-finalmask-fallback-transports*
*Completed: 2026-04-18*
