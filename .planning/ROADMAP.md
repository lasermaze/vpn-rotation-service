# Roadmap: Resilient VPN Service with Auto-Rotation

## Overview

Build a Telegram-bot-controlled VPN rotation system from the ground up. The journey starts with the config schema that everything reads from, builds a bot capable of routing commands and enforcing access, implements the full server provisioning lifecycle (destroy → provision → install Xray → verify), wires in DNS and vless:// config distribution, then layers on user outage reporting and admin controls. When all six phases are complete, a user can report "internet not working" in Telegram and have a working VPN connection on a new IP within minutes — with zero manual intervention.

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Foundation** - Config schema that every other component reads from
- [x] **Phase 2: Bot Core** - Telegram bot with allowlist enforcement and admin/user roles
- [x] **Phase 3: Server Provisioning** - Full destroy → provision → Xray install → verify lifecycle (completed 2026-03-03)
- [x] **Phase 4: DNS + Config Distribution** - DNS update and vless:// link delivery after rotation (completed 2026-03-03)
- [x] **Phase 5: User Outage Reporting** - User-triggered rotation flow with confirmation and notifications (completed 2026-03-04)
- [ ] **Phase 6: Admin Controls** - Server status, manual rotation, user management, admin notifications

## Phase Details

### Phase 1: Foundation
**Goal**: A single config file defines all provider credentials, VPN secrets, DNS credentials, and the rotation queue — giving every downstream component a reliable, validated source of truth
**Depends on**: Nothing (first phase)
**Requirements**: CONF-01, CONF-02, CONF-03, CONF-04, CONF-05, CONF-06
**Success Criteria** (what must be TRUE):
  1. A single config file can be edited to add a new provider location (e.g. `hetzner:fsn1`) without touching any code
  2. The config file holds all VPN secrets (UUID, Reality keypair, domain) and Cloudflare credentials in one place
  3. Adding a new cloud provider requires writing exactly one adapter module with no changes to rotation logic, bot code, or other adapters
  4. The rotation queue is expressed as an ordered list of provider+location slots that the system reads at runtime
**Plans**: 3 plans

Plans:
- [x] 01-01-PLAN.md — Project scaffold (pyproject.toml, src/ structure) + config.yaml with all sections
- [x] 01-02-PLAN.md — Provider adapter interface (base.py), Hetzner adapter (hetzner.py), config loader (config.py)
- [x] 01-03-PLAN.md — Test suite: config loading, validation, adapter interface contract (CONF-05 and CONF-06 proven by tests)

### Phase 2: Bot Core
**Goal**: A running Telegram bot that accepts messages only from registered users and enforces a clear admin/user role distinction
**Depends on**: Phase 1
**Requirements**: BOT-01, BOT-02, BOT-03
**Success Criteria** (what must be TRUE):
  1. A registered user can send a command and receive a response; an unregistered user receives no response or a rejection
  2. Admin commands (e.g. view server status) are unavailable to regular users
  3. Regular user commands are available to regular users and admin alike
  4. The bot stays running and routes commands correctly after a restart
**Plans**: 1 plan

Plans:
- [x] 02-01-PLAN.md — Bot core: allowlist filter, admin guard, /start /help /status handlers, vpn-bot entry point

### Phase 3: Server Provisioning
**Goal**: The system can destroy the current VPS and provision a fresh one with Xray installed and verified — using the Hetzner adapter, with rotation queue position persisted across restarts
**Depends on**: Phase 2
**Requirements**: PRV-01, PRV-02, PRV-03, PRV-04, PRV-05, PRV-06
**Success Criteria** (what must be TRUE):
  1. The bot can destroy the current Hetzner VPS via the Hetzner API
  2. The bot creates a new VPS at the next slot in the rotation queue (e.g. `hetzner:hel1` → `hetzner:fsn1`)
  3. Xray is installed on the new VPS with the same UUID and Reality keypair from config — no new keys generated
  4. Before declaring rotation complete, the bot verifies the VLESS connection on the new server is actually reachable
  5. After a bot restart, the rotation queue resumes from the correct position (not reset to the beginning)
**Plans**: 2 plans

Plans:
- [ ] 03-01-PLAN.md — State persistence (src/state.py) + rotation engine coroutine (src/rotation.py)
- [ ] 03-02-PLAN.md — Unit tests (tests/test_rotation.py) + bot /status and /rotate command integration (src/bot.py)

### Phase 4: DNS + Config Distribution
**Goal**: After a new server is ready, the Cloudflare DNS A record is updated to the new IP and a fresh vless:// link is sent to all registered users
**Depends on**: Phase 3
**Requirements**: DNS-01, DNS-02, CFG-01, CFG-02
**Success Criteria** (what must be TRUE):
  1. After provisioning completes, the Cloudflare DNS A record for the configured domain points to the new server IP
  2. The domain A record TTL is 60 seconds (set once in Cloudflare, not changed per rotation)
  3. All registered users receive a vless:// link immediately after the DNS update
  4. The vless:// link contains the same UUID and Reality keypair as before — only the endpoint changes
**Plans**: 2 plans

Plans:
- [ ] 04-01-PLAN.md — DNS updater (src/dns.py) + vless URI builder (src/vless.py) utility modules
- [ ] 04-02-PLAN.md — Unit tests for dns.py and vless.py + wire both into bot.py rotation handler

### Phase 5: User Outage Reporting
**Goal**: Any registered user can trigger the rotation flow from Telegram, with confirmation prompt, real-time progress notification, and a completion broadcast to all users
**Depends on**: Phase 4
**Requirements**: RPT-01, RPT-02, RPT-03, RPT-04
**Success Criteria** (what must be TRUE):
  1. A registered user can send a specific command (e.g. `/rotate`) and the bot responds with a confirmation prompt before doing anything
  2. After the user confirms, all users receive a "rotation in progress" message
  3. When rotation completes, all registered users receive a completion notification (with new vless:// link)
  4. If the user cancels the confirmation, no rotation occurs
**Plans**: 2 plans

Plans:
- [ ] 05-01-PLAN.md — /report command + inline keyboard confirmation + in-progress broadcast (src/bot.py)
- [ ] 05-02-PLAN.md — Unit tests for report handler and callback handler (tests/test_bot.py)

### Phase 6: Admin Controls
**Goal**: Admin can inspect the current server, trigger manual rotation, manage the user allowlist, and receive automatic notifications on all rotation events and errors
**Depends on**: Phase 5
**Requirements**: ADM-01, ADM-02, ADM-03, ADM-04, ADM-05
**Success Criteria** (what must be TRUE):
  1. Admin can send a command and see the current server's IP, provider, location, and uptime
  2. Admin can trigger rotation directly via a bot command without going through the user report flow
  3. Admin can add a Telegram user ID to the allowlist and that user can immediately interact with the bot
  4. Admin can remove a user from the allowlist and that user is immediately blocked
  5. Admin receives a Telegram notification for every rotation event (start, complete, error) without any manual action
**Plans**: TBD

Plans:
(Defined during plan-phase)

### Phase 7: Interactive installation script with guided setup

**Goal**: A single `install.py` script takes a user from zero to a fully operational VPN rotation service — checking prerequisites, configuring providers (with SSH key auto-registration), generating VPN secrets, writing config.yaml, deploying the control server, and provisioning the first VPN instance
**Requirements**: INST-01, INST-02, INST-03, INST-04, INST-05, INST-06, INST-07
**Depends on:** Phase 6
**Plans:** 3/3 plans complete

Requirements:
- **INST-01**: Script checks Python 3.11+, SSH key, and pip deps — offering to fix each
- **INST-02**: User configures one or more providers; SSH public key is registered with each provider API automatically
- **INST-03**: Script generates a fresh Reality keypair (or derives public key from pasted private key) — never asks user to compute keys manually
- **INST-04**: Script collects Cloudflare and Telegram credentials
- **INST-05**: Script builds config.yaml in memory, validates it, shows a summary, and writes atomically only after user confirms
- **INST-06**: Script provisions a control server at the first provider/location, deploys the bot via SSH/SFTP, and starts the vpn-rotation systemd service
- **INST-07**: Script triggers the first VPN rotation inline (calls rotate() directly), updates DNS, and prints the VLESS connection string

Plans:
- [ ] 07-01-PLAN.md — install.py stages 1-6: prerequisites, providers, VPN secrets, Cloudflare, Telegram, review+write config.yaml
- [ ] 07-02-PLAN.md — install.py stages 7-8: control server deployment (paramiko SSH/SFTP + systemd) and first VPN rotation
- [ ] 07-03-PLAN.md — Unit tests for install.py pure functions (keypair gen/derivation, rotation queue builder)

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4 → 5 → 6 → 7

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Foundation | 3/3 | Complete | 2026-03-03 |
| 2. Bot Core | 1/1 | Complete | 2026-03-03 |
| 3. Server Provisioning | 2/2 | Complete    | 2026-03-03 |
| 4. DNS + Config Distribution | 2/2 | Complete   | 2026-03-03 |
| 5. User Outage Reporting | 2/2 | Complete   | 2026-03-04 |
| 6. Admin Controls | TBD | Not started | - |
| 7. Interactive Installation Script | 3/3 | Complete   | 2026-03-04 |
| 9. Transport Upgrade | 1/2 | In progress | - |
| 10. SNI Pool | 2/2 | Complete    | 2026-04-18 |
| 11. Finalmask Fallback Transports | 3/3 | Complete    | 2026-04-19 |

### Phase 8: Rotate servers without rotating client keys — keep stable keys per user but swap underlying server IPs

**Goal:** [To be planned]
**Requirements**: TBD
**Depends on:** Phase 7
**Plans:** 0 plans

Plans:
- [ ] TBD (run /gsd:plan-phase 8 to break down)

### Phase 9: Transport upgrade — Xray v26.3+, XHTTP/3 primary, TLS fragment, mux, non-443 port

**Goal**: VPN connections resist current Russian DPI/TSPU blocking by switching from fingerprinted VLESS+TCP+Vision on port 443 to XHTTP transport with mux padding, TLS fragmentation, and a non-standard port on pinned Xray v26.3+
**Requirements**: ANTI-01, ANTI-02, ANTI-03, ANTI-04, ANTI-05, ANTI-06, ANTI-07
**Depends on:** Phase 8
**Plans:** 2 plans

Requirements:
- **ANTI-01**: XHTTP transport replaces TCP in Xray server config
- **ANTI-02**: xtls-rprx-vision flow removed from server and client configs
- **ANTI-03**: Mux with padding added to Xray server config
- **ANTI-04**: Default port changed from 443 to 8443
- **ANTI-05**: TLS fragment added to freedom outbound
- **ANTI-06**: Xray-core install pinned to >= v26.3
- **ANTI-07**: VLESS URI updated for XHTTP transport (no flow, type=xhttp)

Plans:
- [x] 09-01-PLAN.md — Config schema + Xray server config generation (XHTTP, mux, TLS fragment, version pinning, port change)
- [ ] 09-02-PLAN.md — VLESS URI builder update + all test suites updated for new transport defaults

### Phase 10: SNI pool — replace hardcoded microsoft.com with a rotated pool of verified SNI domains

**Goal**: Each rotation picks a random SNI from a configurable pool of verified domains, eliminating the fingerprinting signal and single point of failure of a static hardcoded SNI value
**Requirements**: SNI-01, SNI-02, SNI-03, SNI-04, SNI-05
**Depends on:** Phase 9
**Plans:** 2/2 plans complete

Requirements:
- **SNI-01**: Config accepts reality_sni as a list of SNI domains
- **SNI-02**: Existing single-string reality_sni configs are backward compatible (auto-normalized to list)
- **SNI-03**: Each rotation randomly selects one SNI from the pool for server config
- **SNI-04**: The chosen SNI is persisted in state.json and used for VLESS URI generation
- **SNI-05**: All existing tests pass with updated SNI pool logic; new tests cover list/string normalization, random selection, and state persistence

Plans:
- [ ] 10-01-PLAN.md — Schema + state + logic: reality_sni List[str], current_sni in RotationState, random selection in rotation, VLESS URI threading
- [ ] 10-02-PLAN.md — Test suite updates: fix broken mocks, add SNI pool coverage, full regression check

### Phase 11: Finalmask fallback transports — XDNS and XICMP emergency tunneling when Reality is blocked

**Goal**: XDNS (DNS tunneling) and XICMP (ICMP tunneling) are available as emergency fallback transports alongside the primary XHTTP+Reality inbound, with automatic DNS record management, firewall provisioning, and fallback VLESS URI delivery to users after each rotation
**Requirements**: FM-01, FM-02, FM-03, FM-04, FM-05, FM-06, FM-07
**Depends on:** Phase 10
**Plans:** 3/3 plans complete

Requirements:
- **FM-01**: Config schema accepts xdns_enabled, xdns_domain, xicmp_enabled, xicmp_id, mkcp_password with safe disabled defaults
- **FM-02**: Xray server config includes VLESS+mKCP+XDNS inbound on port 53 when xdns_enabled
- **FM-03**: Xray server config includes VLESS+mKCP+XICMP inbound when xicmp_enabled
- **FM-04**: Server provisioning opens UDP/53 firewall for XDNS, allows ICMP and sets sysctl for XICMP
- **FM-05**: XDNS NS/A DNS records created/updated via Cloudflare API after rotation
- **FM-06**: Fallback VLESS URIs (kcp+finalmask format) generated and broadcast to users alongside primary URI
- **FM-07**: Both transports disabled by default; existing configs and behavior unchanged

**Success Criteria** (what must be TRUE):
  1. When xdns_enabled=True with a valid xdns_domain, rotation produces a working 3-inbound Xray config (primary + XDNS + XICMP)
  2. When both fallbacks are disabled, the system behaves identically to Phase 10
  3. After rotation with XDNS enabled, the Cloudflare zone has correct NS and A records for the tunnel domain
  4. After rotation, users receive fallback VLESS URIs with kcp transport and finalmask parameters for each enabled fallback
  5. All existing tests pass unchanged; new tests cover all 7 requirements

Plans:
- [ ] 11-01-PLAN.md — Config schema + Xray multi-inbound config builder + firewall/sysctl provisioning
- [ ] 11-02-PLAN.md — XDNS DNS records + fallback VLESS URI builders + bot broadcast wiring + config.yaml.example
- [ ] 11-03-PLAN.md — Test suite for config, multi-inbound, firewall, DNS records, fallback URIs, and bot broadcast

### Phase 12: Provider diversification — drop blocked Hetzner ranges, add obscure EU providers

**Goal:** [To be planned]
**Requirements**: TBD
**Depends on:** Phase 11
**Plans:** 0 plans

Plans:
- [ ] TBD (run /gsd:plan-phase 12 to break down)

### Phase 13: Multi-hop relay — Russian VPS first hop to bypass cross-border DPI

**Goal:** [To be planned]
**Requirements**: TBD
**Depends on:** Phase 12
**Plans:** 0 plans

Plans:
- [ ] TBD (run /gsd:plan-phase 13 to break down)
