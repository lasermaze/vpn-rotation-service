"""
Build vless:// URIs for the current VPN config.

Primary URI uses XHTTP+Reality. Fallback URIs use mKCP with finalmask
for XDNS (DNS tunneling) and XICMP (ICMP tunneling) emergency transports.

All functions are pure with no I/O — only the domain endpoint changes
between rotations; all crypto parameters are constant (CFG-02).
"""
from __future__ import annotations

import json
import urllib.parse

from src.config import VpnConfig


def build_vless_uri(vpn_config: VpnConfig, current_sni: str = "") -> str:
    """
    Build a vless:// URI from the given VPN config.

    The domain is used as the host (not the raw IP) because after a DNS update
    the domain resolves to the new server — clients always connect via the domain.

    Args:
        vpn_config: VPN configuration containing UUID, Reality keypair, and domain.
        current_sni: The SNI chosen at the last rotation. If empty, falls back to
            the first entry in vpn_config.reality_sni.

    Returns:
        A vless:// URI string suitable for import into Xray/sing-box clients.
    """
    sni = current_sni if current_sni else vpn_config.reality_sni[0]
    query = urllib.parse.urlencode(
        {
            "security": "reality",
            "pbk": vpn_config.reality_public_key,
            "sid": vpn_config.reality_short_id,
            "sni": sni,
            "type": "xhttp",
            "fp": "chrome",
        }
    )
    tag = urllib.parse.quote(vpn_config.domain, safe="")
    return (
        f"vless://{vpn_config.uuid}@{vpn_config.domain}:{vpn_config.port}"
        f"?{query}#{tag}"
    )


def build_vless_xdns_uri(vpn_config: VpnConfig, server_ip: str) -> str:
    """
    Build a vless:// URI for the XDNS fallback transport (DNS tunneling via mKCP).

    The client-side finalmask JSON wraps traffic in DNS queries to the specified
    resolver. Uses mKCP with small MTU/TTI for DNS-safe packet sizes.

    Args:
        vpn_config: VPN configuration with xdns_domain and optional mkcp_password.
        server_ip: Current server IP (used for resolver, not directly as host).

    Returns:
        A vless:// URI string for XDNS fallback transport.
    """
    # Build finalmask UDP array
    udp_entries = [
        {
            "type": "xdns",
            "settings": {
                "resolvers": [f"{vpn_config.xdns_domain}+udp://8.8.8.8:53"]
            },
        }
    ]
    if vpn_config.mkcp_password:
        udp_entries.append({
            "type": "mkcp-aes128gcm",
            "settings": {"password": vpn_config.mkcp_password},
        })

    fm_json = json.dumps({"udp": udp_entries}, separators=(",", ":"))

    query = urllib.parse.urlencode({
        "type": "kcp",
        "mtu": "130",
        "tti": "50",
        "fm": fm_json,
    })
    tag = urllib.parse.quote(vpn_config.domain, safe="") + "-xdns"
    return (
        f"vless://{vpn_config.uuid}@{vpn_config.xdns_domain}:53"
        f"?{query}#{tag}"
    )


def build_vless_xicmp_uri(vpn_config: VpnConfig, server_ip: str) -> str:
    """
    Build a vless:// URI for the XICMP fallback transport (ICMP tunneling via mKCP).

    The client-side finalmask JSON wraps traffic in ICMP Echo packets with a
    specific identifier. Uses mKCP with standard MTU for ICMP payload capacity.

    Args:
        vpn_config: VPN configuration with xicmp_id and optional mkcp_password.
        server_ip: Current server IP (used as host since XICMP connects directly).

    Returns:
        A vless:// URI string for XICMP fallback transport.
    """
    # Build finalmask UDP array
    udp_entries = [
        {
            "type": "xicmp",
            "settings": {"id": vpn_config.xicmp_id},
        }
    ]
    if vpn_config.mkcp_password:
        udp_entries.append({
            "type": "mkcp-aes128gcm",
            "settings": {"password": vpn_config.mkcp_password},
        })

    fm_json = json.dumps({"udp": udp_entries}, separators=(",", ":"))

    query = urllib.parse.urlencode({
        "type": "kcp",
        "mtu": "1350",
        "tti": "50",
        "fm": fm_json,
    })
    tag = urllib.parse.quote(vpn_config.domain, safe="") + "-xicmp"
    return (
        f"vless://{vpn_config.uuid}@{server_ip}:443"
        f"?{query}#{tag}"
    )
