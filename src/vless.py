"""
Build a vless:// URI for the current VPN config.

Only the domain endpoint changes between rotations — all crypto parameters
are constant (CFG-02). This is a pure function with no I/O.
"""
from __future__ import annotations

import urllib.parse

from src.config import VpnConfig


def build_vless_uri(vpn_config: VpnConfig) -> str:
    """
    Build a vless:// URI from the given VPN config.

    The domain is used as the host (not the raw IP) because after a DNS update
    the domain resolves to the new server — clients always connect via the domain.

    Args:
        vpn_config: VPN configuration containing UUID, Reality keypair, and domain.

    Returns:
        A vless:// URI string suitable for import into Xray/sing-box clients.
    """
    query = urllib.parse.urlencode(
        {
            "security": "reality",
            "flow": "xtls-rprx-vision",
            "pbk": vpn_config.reality_public_key,
            "sid": vpn_config.reality_short_id,
            "sni": vpn_config.reality_sni,
            "type": "tcp",
            "fp": "chrome",
        }
    )
    tag = urllib.parse.quote(vpn_config.domain, safe="")
    return (
        f"vless://{vpn_config.uuid}@{vpn_config.domain}:{vpn_config.port}"
        f"?{query}#{tag}"
    )
