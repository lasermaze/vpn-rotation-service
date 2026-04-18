# Requirements: Resilient VPN Service with Auto-Rotation

**Defined:** 2026-03-02
**Core Value:** When the current server gets blocked, rotation completes automatically — the user's config keeps working within minutes.

## v1 Requirements

### Bot

- [x] **BOT-01**: Bot receives and routes commands from registered users and admin
- [x] **BOT-02**: Bot enforces allowlist — only registered Telegram user IDs can interact
- [x] **BOT-03**: Bot distinguishes admin from regular users (separate command sets)

### Configuration

- [x] **CONF-01**: A single config file defines all providers: API keys, available locations, server specs, and enabled/disabled status
- [x] **CONF-02**: Config file defines the rotation queue as an ordered list of provider+location slots (e.g. `hetzner:hel1`, `vultr:ams`, `hetzner:fsn1`)
- [x] **CONF-03**: Config file holds VPN secrets: VLESS UUID, Reality keypair, domain name
- [x] **CONF-04**: Config file holds Cloudflare credentials: API key, zone ID, record name
- [x] **CONF-05**: Adding a new location within an existing provider requires only a config edit — no code changes
- [x] **CONF-06**: Adding a new provider requires writing one adapter module — no changes to rotation logic, bot, or other code

### Reporting

- [x] **RPT-01**: User sends a specific command (e.g. `/rotate` or "не работает") to report an outage
- [x] **RPT-02**: Bot asks user to confirm before starting rotation
- [x] **RPT-03**: Bot notifies user(s) that rotation is in progress
- [x] **RPT-04**: Bot notifies all users when rotation completes

### Server Provisioning

- [x] **PRV-01**: Bot destroys current VPS via the current provider's adapter
- [x] **PRV-02**: Bot creates a new VPS at the next slot in the config-defined rotation queue
- [x] **PRV-03**: Bot provisions Xray on new VPS with the same UUID and Reality keypair from config
- [x] **PRV-04**: Bot verifies the VLESS connection is healthy before declaring rotation complete
- [x] **PRV-05**: System ships with a Hetzner adapter (primary provider)
- [x] **PRV-06**: Rotation queue position is persisted — survives bot restarts

### DNS Management

- [x] **DNS-01**: After new server is ready, bot updates Cloudflare DNS A record to new server IP
- [x] **DNS-02**: Domain A record TTL is set to 60s (configured once, not per rotation)

### Config Distribution

- [x] **CFG-01**: After DNS update, bot sends fresh `vless://` link to all registered users
- [x] **CFG-02**: `vless://` link preserves same UUID and Reality keypair — only endpoint IP/domain changes

### Admin Controls

- [ ] **ADM-01**: Admin can view current server status: IP, provider, location, uptime
- [ ] **ADM-02**: Admin can trigger manual rotation via bot command
- [ ] **ADM-03**: Admin can add a user to the allowlist (by Telegram user ID)
- [ ] **ADM-04**: Admin can remove a user from the allowlist
- [ ] **ADM-05**: Admin receives notifications on all rotation events and errors

## v2 Requirements

### Additional Provider Adapters

- **ADAPT-01**: Vultr adapter
- **ADAPT-02**: DigitalOcean adapter
- **ADAPT-03**: OVH adapter
- **ADAPT-04**: Research and add cost-optimized EU providers close to Russia (Contabo, Netcup, etc.)

### Auto Health Monitoring

- **MON-01**: Bot periodically pings VPN server to detect blocks proactively
- **MON-02**: Auto-rotate (with admin notification) when health check fails N consecutive times
- **MON-03**: Admin can configure health check interval and failure threshold via config

### Rotation History

- **HIST-01**: Admin can view rotation log (timestamp, old IP, new IP, trigger, duration)
- **HIST-02**: Admin can see which slots have been used recently (avoid cycling back to recently-blocked locations)

## Out of Scope

| Feature | Reason |
|---------|--------|
| Custom VPN client app | Amnezia app handles client side |
| User self-registration | Close circle; admin manages the list manually |
| Payment / subscription system | Private service, not commercial |
| Complex obfuscation (obfs4, Shadowsocks) | VLESS+Reality already DPI-resistant for this threat model |
| Mobile/desktop admin dashboard | Telegram bot is sufficient for this scale |
| Multi-server (serving multiple VPNs simultaneously) | Single server at a time — rotation handles resilience |
| Multi-cloud abstraction library (Pulumi/Terraform) | Thin adapter pattern is simpler and sufficient |

## Traceability

Updated during roadmap creation: 2026-03-02

| Requirement | Phase | Status |
|-------------|-------|--------|
| CONF-01 | Phase 1 | Complete (01-01) |
| CONF-02 | Phase 1 | Complete (01-01) |
| CONF-03 | Phase 1 | Complete (01-01) |
| CONF-04 | Phase 1 | Complete (01-01) |
| CONF-05 | Phase 1 | Complete (01-02) |
| CONF-06 | Phase 1 | Complete (01-02) |
| BOT-01 | Phase 2 | Complete |
| BOT-02 | Phase 2 | Complete |
| BOT-03 | Phase 2 | Complete |
| PRV-01 | Phase 3 | Complete |
| PRV-02 | Phase 3 | Complete |
| PRV-03 | Phase 3 | Complete |
| PRV-04 | Phase 3 | Complete |
| PRV-05 | Phase 3 | Complete |
| PRV-06 | Phase 3 | Complete |
| DNS-01 | Phase 4 | Complete |
| DNS-02 | Phase 4 | Complete |
| CFG-01 | Phase 4 | Complete |
| CFG-02 | Phase 4 | Complete |
| RPT-01 | Phase 5 | Complete |
| RPT-02 | Phase 5 | Complete |
| RPT-03 | Phase 5 | Complete |
| RPT-04 | Phase 5 | Complete |
| ADM-01 | Phase 6 | Pending |
| ADM-02 | Phase 6 | Pending |
| ADM-03 | Phase 6 | Pending |
| ADM-04 | Phase 6 | Pending |
| ADM-05 | Phase 6 | Pending |
| ANTI-01 | Phase 9 | Complete (09-01) |
| ANTI-02 | Phase 9 | Complete (09-01) |
| ANTI-03 | Phase 9 | Complete (09-01) |
| ANTI-04 | Phase 9 | Complete (09-01) |
| ANTI-05 | Phase 9 | Complete (09-01) |
| ANTI-06 | Phase 9 | Complete (09-01) |
| ANTI-07 | Phase 9 | Complete |

**Coverage:**
- v1 requirements: 28 total
- v2 anti-censorship requirements: 7 total (6 complete, 1 pending)
- Mapped to phases: 35
- Unmapped: 0 (complete coverage)

---
*Requirements defined: 2026-03-02*
*Last updated: 2026-04-18 — ANTI-01 through ANTI-06 complete after Phase 9 plan 01 execution*
