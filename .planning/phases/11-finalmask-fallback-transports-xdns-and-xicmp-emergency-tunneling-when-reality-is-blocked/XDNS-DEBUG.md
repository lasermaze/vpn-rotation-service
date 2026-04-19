# XDNS Debug Session — 2026-04-18

## Status: Blocked on DNS delegation

## Root Cause
Cloudflare NS record delegation for `t.silverglass.live` → `ns.silverglass.live` does NOT propagate through recursive resolvers (8.8.8.8, 1.1.1.1). Cloudflare returns the NS record when queried directly at `sue.ns.cloudflare.com`, but recursive resolvers get NXDOMAIN.

This means XDNS DNS tunneling cannot work because the client's DNS queries to `8.8.8.8` for `*.t.silverglass.live` never reach the VPN server.

## Bugs Found & Fixed During Debugging

1. **`"domains"` vs `"domain"` field**: Xray v26.3.27 uses `"domain"` (singular) not `"domains"` (plural) for XDNS settings — both server and client
2. **`vnext.address` for XDNS**: Should NOT be `t.silverglass.live` (has no A record) — use `0.0.0.0` or server IP
3. **MTU + mkcp-aes128gcm overflow**: Client MTU=130 + 28 bytes AES overhead = 158 bytes, which exceeds 255-char DNS name limit after base32 encoding. Must use MTU ≤ 80 or skip encryption.
4. **Client/server finalmask mismatch**: If server has `mkcp-aes128gcm`, client MUST also have it (and vice versa)

## What Works
- Server XDNS inbound starts correctly on UDP 53
- Client XDNS with `"domain"` field format starts correctly
- DNS queries are generated and sent to 8.8.8.8
- No wireformat errors with MTU=80 and no encryption layer

## What Doesn't Work
- DNS delegation: 8.8.8.8 returns NXDOMAIN for `*.t.silverglass.live`
- Queries never reach the server

## Possible Fixes
1. **Configure NS delegation at Namecheap (registrar level)** instead of Cloudflare
2. **Use a separate domain** not managed by Cloudflare for XDNS
3. **Move DNS to a provider that properly supports NS delegation** (e.g., Route53, Gandi)
4. **Try CNAME-based delegation** instead of NS records
