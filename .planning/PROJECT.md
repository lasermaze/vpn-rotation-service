# Resilient VPN Service with Auto-Rotation

## What This Is

An anti-censorship VPN service for personal use and a close circle (~10-50 people) in Russia. The system runs a single Xray server (VLESS+Reality) at a time and automatically rotates it to a fresh data center when the current IP gets blocked — without changing the user's connection key. Users access everything through a Telegram bot and the Amnezia app.

## Core Value

When the current server gets blocked, the system automatically provisions a new one and updates DNS — the user's config keeps working within minutes, with zero manual intervention.

## How It Works

The key insight: Russia's censorship mostly operates by banning entire data center IP ranges. Instead of fighting DPI with complex obfuscation (which requires frequent updates), we sidestep it by rotating the server's IP while keeping the VLESS UUID and Reality keypair constant.

**Rotation flow:**
1. User messages bot: "internet not working"
2. Bot destroys current VPS via cloud provider API
3. Bot creates new VPS at next data center in rotation queue
4. Bot installs Xray with same UUID + Reality keypair (same config, new IP)
5. Bot updates DNS A record (TTL: 60s) → clients reconnect automatically in ~1-2 min
6. Bot sends fresh `vless://` link to all users as instant fallback

**Protocol stack:**
- Server: Xray with VLESS+Reality (existing working config on `<server-ip>`)
- Client: Amnezia app (imports vless:// config)
- Protocol: VLESS+Reality over port 443 (looks like normal TLS to DPI)

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] Telegram bot that users can message to report outages
- [ ] Automated server rotation: destroy old VPS → provision new VPS via cloud API
- [ ] Xray auto-install on new VPS with preserved UUID + Reality keypair
- [ ] DNS auto-update after rotation (low TTL ~60s)
- [ ] Bot sends new vless:// link to all registered users after rotation
- [ ] Data center rotation queue (multiple cloud providers for IP diversity)
- [ ] Cost-optimized cloud provider selection (Hetzner + others)
- [ ] Admin controls in bot (view current server, manual rotation, add/remove users)

### Out of Scope

- Mobile/desktop VPN apps — Amnezia app handles client side
- Complex obfuscation layers (VLESS+Reality already DPI-resistant for this use case)
- Large-scale user management (this is personal/close-circle only)
- Payments or subscription system — private service

## Context

- Existing server: VLESS+Reality on `<server-ip>` with Xray (configs in `server-configs/` and `client-configs/`)
- Russia's censorship primarily blocks data center IP ranges — active probing can fingerprint and block a server within minutes. The rotation approach is the correct defense against this specific threat.
- VLESS+Reality is among the few protocols still functional in Russia in 2026 — it masquerades as ordinary TLS and passes active probing (server looks like a regular HTTPS site to unauthenticated probes).
- Telegram is still accessible in Russia (not blocked as of 2026), making it the ideal control plane channel.
- DNS TTL of 60s means rotation propagates in ~1-2 minutes to most clients. State DNS resolvers may cache longer — bot's vless:// link fallback covers this gap.

## Constraints

- **Users**: Close circle ~10-50 people — no need for self-service registration, scalability overhead, or complex auth
- **Cost**: Single server at a time; cloud API for provisioning; optimize for cheapest EU providers close to Russia (Hetzner Helsinki/Frankfurt primary)
- **Protocol**: VLESS+Reality on Xray — don't change what's working
- **Client**: Amnezia app — no need to build or distribute a custom client
- **Resilience**: Must survive IP blocks, not protocol-level DPI (Reality handles the DPI layer)

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Rotate server, not key | Key rotation requires redistributing configs; IP rotation just requires DNS update | — Pending |
| VLESS+Reality | DPI-resistant, proven to work in Russia 2026, existing working config | — Pending |
| Domain + low TTL as primary IP delivery | Automatic reconnect, zero user action needed | — Pending |
| Bot sends vless:// as fallback | Instant delivery, works even if DNS poisoned by Russian state resolver | — Pending |
| Single server at a time | Cost: one cheap VPS (~€4-6/month) instead of a pool | — Pending |
| Telegram bot as control plane | Telegram accessible in Russia, familiar UX, easy to build bots | — Pending |

---
*Last updated: 2026-03-02 after initialization*
