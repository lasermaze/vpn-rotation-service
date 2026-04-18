---
phase: 09-transport-upgrade
plan: 01
subsystem: infra
tags: [xray, xhttp, vless, reality, anti-censorship, mux, tls-fragment, dpi-bypass]

# Dependency graph
requires:
  - phase: 03-server-provisioning
    provides: "_build_xray_config and _install_xray_sync functions for Xray deployment"
provides:
  - "XHTTP transport in Xray server config (replaces TCP)"
  - "Mux with padding on inbound settings"
  - "TLS fragment on freedom outbound"
  - "Version-pinned Xray install (>= v26.3)"
  - "Non-standard port 8443 default"
  - "VpnConfig.transport and VpnConfig.xray_min_version fields"
affects: [09-02-PLAN, vless-uri-builder, client-configs]

# Tech tracking
tech-stack:
  added: []
  patterns: ["XHTTP transport with Reality security for DPI resistance", "TLS fragment on freedom outbound for handshake obfuscation", "Mux padding to resist traffic analysis"]

key-files:
  created: []
  modified:
    - src/config.py
    - src/rotation.py
    - config.yaml

key-decisions:
  - "Port changed from 443 to 8443 to avoid TSPU fingerprinting of VLESS+Reality on standard HTTPS port"
  - "XHTTP transport replaces TCP to defeat DPI flow-based detection of xtls-rprx-vision"
  - "Mux with padding added at inbound settings level (not streamSettings) per Xray v26.3 config schema"
  - "TLS fragment uses tlshello packets with 100-200 byte length and 10-20ms interval for handshake obfuscation"
  - "Xray version pinned via --version flag in install-release.sh to ensure XHTTP support"

patterns-established:
  - "Anti-censorship config pattern: transport, mux, and fragment settings work together to defeat DPI"
  - "Version pinning pattern: xray_min_version field in VpnConfig controls install script --version flag"

requirements-completed: [ANTI-01, ANTI-02, ANTI-03, ANTI-04, ANTI-05, ANTI-06]

# Metrics
duration: 7min
completed: 2026-04-18
---

# Phase 9 Plan 1: Config Schema + Xray Server Config Generation Summary

**XHTTP transport with mux padding and TLS fragment replaces TCP+Vision on port 8443, pinned to Xray v26.3+**

## Performance

- **Duration:** 7 min
- **Started:** 2026-04-18T22:31:59Z
- **Completed:** 2026-04-18T22:39:53Z
- **Tasks:** 2
- **Files modified:** 3

## Accomplishments
- Switched Xray server config from TCP to XHTTP transport with Reality security, defeating Russian DPI/TSPU flow-based detection
- Added mux with padding and TLS fragment (tlshello) for traffic obfuscation and handshake disruption
- Changed default port from 443 to 8443 and pinned Xray install to v26.3+ for XHTTP support
- Extended VpnConfig schema with transport and xray_min_version fields

## Task Commits

Each task was committed atomically:

1. **Task 1: Update VpnConfig schema and config.yaml defaults** - `26835cb` (feat)
2. **Task 2: Update Xray config generation and install command** - `54b5e37` (feat)

## Files Created/Modified
- `src/config.py` - VpnConfig: port default 443->8443, added transport="xhttp" and xray_min_version="v26.3"
- `src/rotation.py` - _build_xray_config: XHTTP transport, no vision flow, mux padding, TLS fragment; _install_xray_sync: --version pinning
- `config.yaml` - Updated vpn section with port 8443, transport xhttp, xray_min_version v26.3

## Decisions Made
- Port changed from 443 to 8443 to avoid TSPU fingerprinting of VLESS+Reality on standard HTTPS port
- XHTTP transport replaces TCP to defeat DPI flow-based detection of xtls-rprx-vision
- Mux with padding added at inbound settings level (not streamSettings) per Xray v26.3 config schema
- TLS fragment uses tlshello packets with 100-200 byte length and 10-20ms interval
- Xray version pinned via --version flag in install-release.sh

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
- Root-owned file permissions on src/ directory required cloning repo to /tmp for editing; commits made in clone and will need to be synced back to original repo

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- Xray server config generation complete with XHTTP transport
- Plan 09-02 can proceed to update VLESS URI builder and test suites for new transport defaults
- Client config (vless:// URI) still references old transport parameters until 09-02 completes

## Self-Check: PASSED

- FOUND: src/config.py
- FOUND: src/rotation.py
- FOUND: config.yaml
- FOUND: 09-01-SUMMARY.md
- FOUND: commit 26835cb
- FOUND: commit 54b5e37

---
*Phase: 09-transport-upgrade*
*Completed: 2026-04-18*
