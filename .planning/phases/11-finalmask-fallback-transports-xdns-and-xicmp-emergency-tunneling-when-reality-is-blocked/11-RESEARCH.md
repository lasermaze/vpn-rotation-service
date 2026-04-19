# Phase 11 Research: Finalmask Fallback Transports (XDNS & XICMP)

**Date:** 2026-04-18
**Xray versions researched:** v26.2.6, v26.3.27, v26.4.17
**Sources:** Xray-core GitHub PRs, official docs, source code analysis

---

## 1. Architecture Overview

Finalmask is Xray's outermost obfuscation layer. It sits **below** the transport (mKCP, QUIC, Hysteria, XHTTP/3) and **below** any TLS/REALITY encryption. It operates as an "unreliable transport layer" that only handles per-packet obfuscation without guaranteeing delivery -- reliability is delegated to upper layers like mKCP or QUIC.

The config hierarchy is:

```
Protocol (VLESS/VMess/Trojan)
  -> Transport (kcp / quic / hysteria / xhttp)
    -> Security (tls / reality / none)
      -> Finalmask (xdns / xicmp / header-* / salamander / etc.)
        -> Raw network (UDP/TCP/ICMP)
```

Finalmask is configured inside `streamSettings` as a `finalmask` object with `tcp`, `udp`, and `quicParams` arrays. XDNS and XICMP are UDP finalmask types.

---

## 2. XDNS Transport

### 2.1 How It Works

XDNS tunnels VPN data inside DNS TXT queries, similar to [dnstt](https://www.bamsoftware.com/software/dnstt/). The architecture:

1. **Client** encodes outgoing data as base32-encoded DNS subdomain labels, sends TXT queries to a recursive DNS resolver (e.g., 8.8.8.8)
2. **Recursive resolver** forwards the query to the authoritative NS for the configured domain
3. **Server** (running as the authoritative DNS server for that domain) decodes the query, extracts data, and sends response data back encoded in TXT records
4. **Client** receives TXT responses through the resolver

This means the client never connects directly to the server IP -- traffic flows through public DNS resolvers, making it extremely hard to block.

### 2.2 Prerequisites

1. **Domain ownership required** -- you must own a domain (e.g., `example.com`)
2. **NS record setup** -- create DNS records:
   - A record: `ns.example.com` -> `<your-server-IP>` (e.g., `89.167.9.45`)
   - NS record: `t.example.com` -> `ns.example.com`
   - The A record hostname must NOT be a subdomain of the NS record hostname
3. **Server must listen on port 53** (standard DNS port)
4. **No other DNS server** can be running on port 53 on the VPS
5. **Firewall** must allow UDP port 53 inbound

### 2.3 Config Fields

The XDNS config struct (from Xray source `infra/conf/transport_internet.go`):

```go
type Xdns struct {
    Domain    json.RawMessage `json:"domain"`     // DEPRECATED - use domains/resolvers
    Domains   []string        `json:"domains"`    // Server-side: domains to serve
    Resolvers []string        `json:"resolvers"`  // Client-side: resolver addresses
}
```

- **`domains`** (server-side): List of domain names the server is authoritative for. The server matches incoming DNS queries against these domains.
- **`resolvers`** (client-side): List of DNS resolvers in format `domain+udp://ip:port`. The domain part specifies which domain to encode queries for; the `udp://ip:port` specifies which DNS resolver to send queries through.
- **`domain`** (deprecated): Old single-domain field. Using it now produces an error directing you to use `domains` and `resolvers` instead.

Resolver format: `<domain>+udp://<resolver-ip>:<resolver-port>`

Example: `t.example.com+udp://8.8.8.8:53`

### 2.4 Server-Side Config (Complete Working Example)

```json
{
  "log": { "loglevel": "warning" },
  "inbounds": [
    {
      "tag": "vless-xdns",
      "listen": "0.0.0.0",
      "port": 53,
      "protocol": "vless",
      "settings": {
        "clients": [
          {
            "id": "YOUR-UUID-HERE"
          }
        ],
        "decryption": "none"
      },
      "sniffing": {
        "enabled": true,
        "destOverride": ["http", "tls", "quic"]
      },
      "streamSettings": {
        "network": "kcp",
        "kcpSettings": {
          "mtu": 900,
          "tti": 50,
          "uplinkCapacity": 5,
          "downlinkCapacity": 100,
          "congestion": true
        },
        "finalmask": {
          "udp": [
            {
              "type": "xdns",
              "settings": {
                "domains": ["t.example.com"]
              }
            }
          ]
        }
      }
    }
  ],
  "outbounds": [
    {
      "protocol": "freedom",
      "tag": "direct"
    }
  ]
}
```

Key points:
- Server listens on **port 53** (mandatory for DNS)
- Network is **kcp** (mKCP provides reliability over the unreliable DNS channel)
- Server MTU is **900** (the maximum practical for DNS responses)
- `domains` lists the domain(s) this server is authoritative for
- No `resolvers` on the server side

### 2.5 Client-Side Config (Complete Working Example)

```json
{
  "log": { "loglevel": "warning" },
  "inbounds": [
    {
      "listen": "127.0.0.1",
      "port": 1080,
      "protocol": "socks",
      "settings": {
        "auth": "noauth",
        "udp": true
      }
    }
  ],
  "outbounds": [
    {
      "protocol": "vless",
      "settings": {
        "vnext": [
          {
            "address": "t.example.com",
            "port": 53,
            "users": [
              {
                "id": "YOUR-UUID-HERE",
                "encryption": "none"
              }
            ]
          }
        ]
      },
      "streamSettings": {
        "network": "kcp",
        "kcpSettings": {
          "mtu": 130,
          "tti": 50,
          "uplinkCapacity": 5,
          "downlinkCapacity": 100,
          "congestion": true
        },
        "finalmask": {
          "udp": [
            {
              "type": "xdns",
              "settings": {
                "resolvers": [
                  "t.example.com+udp://8.8.8.8:53"
                ]
              }
            }
          ]
        }
      }
    }
  ]
}
```

Key points:
- Client MTU is **130** (very small due to DNS label encoding overhead)
- `resolvers` specifies both the domain and the DNS resolver to use
- Multiple resolvers can be specified for load balancing
- The `address` field in `vnext` should match the domain (though the actual connection goes through the resolver)
- Client can use any public DNS resolver: `8.8.8.8:53`, `1.1.1.1:53`, `9.9.9.9:53`, etc.

### 2.6 MTU Constraints and Extra Mask Overhead

The tiny MTU is the main limitation. Each additional finalmask layer reduces available MTU:

| Mask Type | Bytes Consumed |
|-----------|---------------|
| mkcp-aes128gcm | 28 |
| mkcp-original | 6 |
| header-dns | depends on domain length |
| header-dtls | 13 |
| header-srtp | 4 |
| header-utp | 4 |
| header-wechat | 13 |
| header-wireguard | 4 |
| salamander | 8 |

If stacking additional masks on top of XDNS, client MTU must be reduced accordingly. Longer domains also reduce available MTU.

### 2.7 XDNS Advantages Over dnstt/Slipstream

Per the v26.3.27 release notes:
- XDNS can pass through **more DNS resolvers** than dnstt/Slipstream
- XDNS **supports proxying UDP** traffic (not just TCP)
- Integrated with Xray's full protocol stack (VLESS, routing, mux, etc.)

---

## 3. XICMP Transport

### 3.1 How It Works

XICMP tunnels VPN data inside ICMP Echo Request/Reply packets (ping packets). The client sends ICMP Echo Requests with data encoded in the payload, and the server responds with ICMP Echo Replies containing response data.

Unlike XDNS, XICMP is a **direct connection** -- the client sends ICMP packets directly to the server IP. There is no intermediary.

### 3.2 Prerequisites

1. **Root access or CAP_NET_RAW** -- ICMP raw sockets require elevated privileges
2. **Disable kernel ICMP echo replies** on the server (recommended):
   ```bash
   sysctl -w net.ipv4.icmp_echo_ignore_all=1
   sysctl -w net.ipv6.icmp.echo_ignore_all=1
   ```
   Without this, the kernel sends its own ICMP reply alongside Xray's reply. Xray still works but the client sees duplicate responses.
3. **Firewall must allow ICMP** -- many VPS providers allow ICMP by default
4. **No port needed** -- ICMP does not use ports

### 3.3 Config Fields

The XICMP config struct (from Xray source):

```go
type Xicmp struct {
    ListenIp string `json:"listenIp"`  // IP to listen on, default "0.0.0.0"
    Id       uint16 `json:"id"`        // ICMP Echo ID, 0-65535
}
```

- **`listenIp`**: IP address to bind the ICMP listener. Defaults to `"0.0.0.0"` (IPv4). For IPv6, use `"::"`. Note: ICMP and ICMPv6 are separate protocols -- you cannot use `"0.0.0.0"` to listen for IPv6 ICMP.
- **`id`**: ICMP Echo Identifier (uint16, 0-65535). Used to distinguish Xray ICMP traffic from other ICMP traffic. If set to `0` on client, a random ID is generated. For servers with multiple clients behind NAT, keep server `id` at `0`.

### 3.4 Server-Side Config (Complete Working Example)

```json
{
  "log": { "loglevel": "warning" },
  "inbounds": [
    {
      "tag": "vless-xicmp",
      "listen": "0.0.0.0",
      "port": 443,
      "protocol": "vless",
      "settings": {
        "clients": [
          {
            "id": "YOUR-UUID-HERE"
          }
        ],
        "decryption": "none"
      },
      "sniffing": {
        "enabled": true,
        "destOverride": ["http", "tls", "quic"]
      },
      "streamSettings": {
        "network": "kcp",
        "kcpSettings": {
          "mtu": 1350,
          "tti": 50,
          "uplinkCapacity": 5,
          "downlinkCapacity": 100,
          "congestion": true
        },
        "finalmask": {
          "udp": [
            {
              "type": "xicmp",
              "settings": {
                "id": 1234
              }
            }
          ]
        }
      }
    }
  ],
  "outbounds": [
    {
      "protocol": "freedom",
      "tag": "direct"
    }
  ]
}
```

Key points:
- The `port` in the inbound is still specified (for internal routing) but XICMP does not actually use UDP ports
- XICMP **must be the first (outermost) element** in the `udp` array
- Server can use full MTU (1350) since ICMP has no encoding overhead like DNS
- The `id` field should match between client and server (or server uses 0 to accept any)

### 3.5 Client-Side Config (Complete Working Example)

```json
{
  "log": { "loglevel": "warning" },
  "inbounds": [
    {
      "listen": "127.0.0.1",
      "port": 1080,
      "protocol": "socks",
      "settings": {
        "auth": "noauth",
        "udp": true
      }
    }
  ],
  "outbounds": [
    {
      "protocol": "vless",
      "settings": {
        "vnext": [
          {
            "address": "89.167.9.45",
            "port": 443,
            "users": [
              {
                "id": "YOUR-UUID-HERE",
                "encryption": "none"
              }
            ]
          }
        ]
      },
      "streamSettings": {
        "network": "kcp",
        "kcpSettings": {
          "mtu": 1350,
          "tti": 50,
          "uplinkCapacity": 5,
          "downlinkCapacity": 100,
          "congestion": true
        },
        "finalmask": {
          "udp": [
            {
              "type": "xicmp",
              "settings": {
                "id": 1234
              }
            }
          ]
        }
      }
    }
  ]
}
```

Key points:
- `address` points directly to the server IP
- Client also needs root/CAP_NET_RAW to send raw ICMP packets
- Cannot be used with `udpHop` or `dialerProxy`

### 3.6 IPv6 XICMP Configuration

For IPv6, set `listenIp` to `"::"`:

```json
{
  "type": "xicmp",
  "settings": {
    "listenIp": "::",
    "id": 1234
  }
}
```

IPv4 and IPv6 ICMP are different protocols. You cannot mix them -- both client and server must use the same IP version.

### 3.7 Performance Characteristics

Based on user reports (GitHub Discussion #5879):
- **mKCP baseline**: ~40 Mbps bidirectional
- **mKCP + XICMP**: ~0.1 Mbps (400x degradation reported)
- This is a known issue; XICMP is described as a "toy" by developers
- The polling mechanism (exponential backoff from 500ms to 10s) adds significant latency
- Packet loss is reportedly severe with larger payloads
- The developers acknowledge: "just looking at the length can kill the game" (trivially fingerprintable)

XICMP should be considered an **emergency-only fallback** for when all other transports are blocked.

---

## 4. Finalmask and REALITY Integration

### 4.1 REALITY Cannot Be Combined with XDNS/XICMP

This is a critical finding from the source code (`infra/conf/transport_internet.go`):

```go
case "reality":
    if config.ProtocolName != "tcp" && config.ProtocolName != "splithttp" && config.ProtocolName != "grpc" {
        return nil, errors.New("REALITY only supports RAW, XHTTP and gRPC for now.")
    }
```

**REALITY security only supports these transport protocols:**
- RAW (TCP)
- XHTTP (splithttp)
- gRPC

**REALITY does NOT support:**
- mKCP (which XDNS and XICMP require)
- WebSocket
- HTTPUpgrade
- Hysteria

Since XDNS and XICMP both operate as finalmask layers on top of **mKCP** (or QUIC/Hysteria for XICMP), they **cannot be combined with REALITY**. They are standalone transports that rely on mKCP's built-in encryption (via `mkcp-aes128gcm` finalmask or VLESS protocol-level encryption) rather than TLS/REALITY.

### 4.2 Security Without REALITY

When using XDNS or XICMP, security comes from:
1. **VLESS protocol encryption** (optional, via VLESS seed/PQ encryption)
2. **mKCP seed encryption** (now configured as `mkcp-aes128gcm` in finalmask)
3. The UUID acts as authentication

To add mKCP encryption alongside XDNS/XICMP:

```json
"finalmask": {
  "udp": [
    {
      "type": "xdns",
      "settings": {
        "domains": ["t.example.com"]
      }
    },
    {
      "type": "mkcp-aes128gcm",
      "settings": {
        "password": "your-secret-password"
      }
    }
  ]
}
```

Note: XDNS and XICMP must be the **first (outermost)** element. Additional masks like `mkcp-aes128gcm` go after them.

### 4.3 Mux Support

XDNS and XICMP work with mKCP, which inherently multiplexes connections. Xray's mux (XMUX) can also be configured on top of the VLESS protocol layer independently of the transport, so mux is supported.

---

## 5. Practical Deployment Considerations

### 5.1 Multi-Inbound Configuration

XDNS (port 53), XICMP (portless/ICMP), and XHTTP+REALITY (port 443) can all run on the same server as separate inbounds:

```json
{
  "inbounds": [
    {
      "tag": "vless-reality",
      "listen": "0.0.0.0",
      "port": 443,
      "protocol": "vless",
      "streamSettings": {
        "network": "xhttp",
        "security": "reality",
        "realitySettings": { "..." : "..." }
      }
    },
    {
      "tag": "vless-xdns",
      "listen": "0.0.0.0",
      "port": 53,
      "protocol": "vless",
      "streamSettings": {
        "network": "kcp",
        "kcpSettings": { "mtu": 900 },
        "finalmask": {
          "udp": [{ "type": "xdns", "settings": { "domains": ["t.example.com"] } }]
        }
      }
    },
    {
      "tag": "vless-xicmp",
      "listen": "0.0.0.0",
      "port": 1,
      "protocol": "vless",
      "streamSettings": {
        "network": "kcp",
        "finalmask": {
          "udp": [{ "type": "xicmp", "settings": { "id": 1234 } }]
        }
      }
    }
  ]
}
```

All three transports use different network layers (TCP/443, UDP/53, ICMP) and do not conflict.

### 5.2 Firewall Requirements

| Transport | Protocol | Port | Firewall Rule |
|-----------|----------|------|---------------|
| XHTTP+Reality | TCP | 443 | `iptables -A INPUT -p tcp --dport 443 -j ACCEPT` |
| XDNS | UDP | 53 | `iptables -A INPUT -p udp --dport 53 -j ACCEPT` |
| XICMP | ICMP | N/A | `iptables -A INPUT -p icmp -j ACCEPT` |

For XICMP, also disable kernel ICMP replies:
```bash
echo 1 > /proc/sys/net/ipv4/icmp_echo_ignore_all
echo 1 > /proc/sys/net/ipv6/icmp/echo_ignore_all
```

Make persistent via `/etc/sysctl.conf`:
```
net.ipv4.icmp_echo_ignore_all = 1
net.ipv6.icmp.echo_ignore_all = 1
```

### 5.3 XDNS Domain Setup (Step by Step)

Assuming domain `example.com` and server IP `89.167.9.45`:

1. In your DNS registrar, create:
   - **A record**: `ns-tunnel.example.com` -> `89.167.9.45`
   - **NS record**: `tunnel.example.com` -> `ns-tunnel.example.com`

2. The A record name (`ns-tunnel`) must NOT be a subdomain of the NS record name (`tunnel`).

3. Verify with: `dig TXT test.tunnel.example.com @8.8.8.8`
   - If your server is running, you should see a response (or SERVFAIL if not yet configured)

4. Ensure no other service runs on UDP port 53 (stop systemd-resolved, dnsmasq, etc.)

5. In the Xray server config, use `"domains": ["tunnel.example.com"]`

6. In the Xray client config, use `"resolvers": ["tunnel.example.com+udp://8.8.8.8:53"]`

### 5.4 Performance Comparison

| Transport | Typical Throughput | Latency | Use Case |
|-----------|--------------------|---------|----------|
| XHTTP + REALITY | 50-200+ Mbps | Low (TCP) | Primary, daily use |
| mKCP (plain) | 20-60 Mbps | Medium (UDP) | When TCP is throttled |
| XDNS | <1 Mbps | High (DNS round-trip) | Emergency: when UDP is blocked |
| XICMP | ~0.1 Mbps (reported) | Very high | Emergency: when TCP+UDP are blocked |

XDNS and XICMP are explicitly designed as **emergency fallbacks**, not primary transports. They sacrifice speed for survivability.

### 5.5 mKCP Header/Seed Migration to Finalmask

As of v26.2.6+, the mKCP `header` and `seed` fields have been **removed** from `kcpSettings`. They are now configured through Finalmask:

| Old mKCP Config | New Finalmask Config |
|-----------------|---------------------|
| `"header": {"type": "dtls"}` | `"finalmask": {"udp": [{"type": "header-dtls"}]}` |
| `"seed": "password"` | `"finalmask": {"udp": [{"type": "mkcp-aes128gcm", "settings": {"password": "password"}}]}` |
| No seed/header | `"finalmask": {"udp": [{"type": "mkcp-original"}]}` (for connecting to old servers) |

---

## 6. Share Link Format

XDNS/XICMP configs are shared via the `fm` parameter in VLESS share links. Due to the complex nested JSON structure, the entire finalmask JSON is encoded with `encodeURIComponent`:

```
vless://uuid@server:port?type=kcp&fm=<encodeURIComponent(finalmask JSON)>&mtu=130&tti=50
```

The `mtu` and `tti` parameters were added to the share link standard specifically for XDNS use cases.

---

## 7. Key Limitations and Warnings

1. **XDNS/XICMP are NOT stealthy** -- they are fingerprintable. The developers explicitly say they "lack robustness against detection but may have surprising effects."
2. **XDNS requires a domain** -- cannot be used without domain ownership and NS record setup
3. **XICMP requires root** -- both client and server need elevated privileges
4. **XICMP performance is very poor** -- ~0.1 Mbps in real-world tests
5. **XDNS MTU is tiny** -- 130 bytes client-side, limits throughput
6. **No REALITY support** -- these transports cannot use REALITY encryption
7. **XDNS/XICMP must be outermost** -- they must be the first element in the finalmask `udp` array
8. **Cannot use `udpHop` or `dialerProxy` with XICMP**
9. **IPv4 and IPv6 XICMP are separate** -- must explicitly configure `listenIp: "::"` for IPv6

---

## 8. Sources

- [PR #5560: Finalmask: Add XDNS](https://github.com/XTLS/Xray-core/pull/5560)
- [PR #5633: Finalmask: Add XICMP](https://github.com/XTLS/Xray-core/pull/5633)
- [PR #5657: Finalmask: Add header-custom, fragment, noise](https://github.com/XTLS/Xray-core/pull/5657)
- [Release v26.2.6](https://github.com/XTLS/Xray-core/releases/tag/v26.2.6)
- [Release v26.3.27](https://github.com/XTLS/Xray-core/releases/tag/v26.3.27)
- [Official transport docs](https://xtls.github.io/en/config/transport.html)
- [mKCP docs](https://xtls.github.io/en/config/transports/mkcp.html)
- [Share link standard (Discussion #716)](https://github.com/XTLS/Xray-core/discussions/716)
- [Issue #5763: XICMP IPv6](https://github.com/XTLS/Xray-core/issues/5763)
- [Discussion #5879: XICMP performance](https://github.com/XTLS/Xray-core/discussions/5879)
- [Remnawave panel Issue #334: XDNS config](https://github.com/remnawave/panel/issues/334)
- [Xray-core source: infra/conf/transport_internet.go](https://github.com/XTLS/Xray-core/blob/main/infra/conf/transport_internet.go)
- [Xray-core source: transport/internet/finalmask/xdns/](https://github.com/XTLS/Xray-core/tree/main/transport/internet/finalmask/xdns)
- [Xray-core source: transport/internet/finalmask/xicmp/](https://github.com/XTLS/Xray-core/tree/main/transport/internet/finalmask/xicmp)
