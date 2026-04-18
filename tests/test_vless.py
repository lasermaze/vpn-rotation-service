"""Unit tests for src/vless.py — build_vless_uri() URI builder."""
from __future__ import annotations

import urllib.parse
from unittest.mock import MagicMock

from src.vless import build_vless_uri


def make_vpn_config():
    """Build a minimal VpnConfig-like mock with realistic test values."""
    vpn_config = MagicMock()
    vpn_config.uuid = "test-uuid"
    vpn_config.domain = "your-domain.com"
    vpn_config.port = 8443
    vpn_config.reality_public_key = "pubkey123"
    vpn_config.reality_short_id = "abcd1234"
    vpn_config.reality_sni = ["www.microsoft.com", "www.apple.com"]
    return vpn_config


def test_build_vless_uri_starts_with_correct_prefix():
    """build_vless_uri returns a string starting with 'vless://{uuid}@{domain}:{port}'."""
    vpn_config = make_vpn_config()
    uri = build_vless_uri(vpn_config)
    assert uri.startswith("vless://test-uuid@your-domain.com:8443?")


def test_build_vless_uri_contains_required_query_params():
    """build_vless_uri includes security=reality, pbk=, sid=, sni=, type=xhttp, no flow."""
    vpn_config = make_vpn_config()
    uri = build_vless_uri(vpn_config, current_sni="www.microsoft.com")

    # Split off the fragment (#tag) before parsing query
    base_and_query = uri.split("#")[0]
    query_string = base_and_query.split("?", 1)[1]
    params = dict(urllib.parse.parse_qsl(query_string))

    assert params.get("security") == "reality"
    assert "flow" not in params
    assert params.get("type") == "xhttp"
    assert params.get("pbk") == "pubkey123"
    assert params.get("sid") == "abcd1234"
    assert params.get("sni") == "www.microsoft.com"


def test_build_vless_uri_no_flow_param():
    """build_vless_uri must NOT include the flow key in the URI query string."""
    vpn_config = make_vpn_config()
    uri = build_vless_uri(vpn_config)

    base_and_query = uri.split("#")[0]
    query_string = base_and_query.split("?", 1)[1]
    params = dict(urllib.parse.parse_qsl(query_string))

    assert "flow" not in params
    # Also verify the raw query string does not contain 'flow='
    assert "flow=" not in query_string


def test_build_vless_uri_uses_domain_not_ip():
    """build_vless_uri uses vpn_config.domain as host, not a raw IP address."""
    vpn_config = make_vpn_config()
    uri = build_vless_uri(vpn_config)

    # Domain should appear as the host
    assert "your-domain.com" in uri

    # The host portion should be the domain, not look like an IP (4 dot-separated octets)
    # Extract host from vless://uuid@HOST:port
    after_at = uri.split("@", 1)[1]
    host_port = after_at.split("?")[0]
    host = host_port.rsplit(":", 1)[0]
    assert host == "your-domain.com"


def test_build_vless_uri_returns_string():
    """build_vless_uri returns a str instance."""
    vpn_config = make_vpn_config()
    uri = build_vless_uri(vpn_config)
    assert isinstance(uri, str)


# --- SNI pool tests -----------------------------------------------------------


def test_build_vless_uri_uses_current_sni_param():
    """When current_sni is provided, URI sni= uses that value, not the first pool entry."""
    vpn_config = make_vpn_config()
    uri = build_vless_uri(vpn_config, current_sni="www.apple.com")

    base_and_query = uri.split("#")[0]
    query_string = base_and_query.split("?", 1)[1]
    params = dict(urllib.parse.parse_qsl(query_string))

    assert params.get("sni") == "www.apple.com"


def test_build_vless_uri_fallback_to_first_sni():
    """When current_sni is empty or not provided, URI sni= falls back to reality_sni[0]."""
    vpn_config = make_vpn_config()

    # No current_sni argument (defaults to empty string)
    uri = build_vless_uri(vpn_config)
    base_and_query = uri.split("#")[0]
    query_string = base_and_query.split("?", 1)[1]
    params = dict(urllib.parse.parse_qsl(query_string))
    assert params.get("sni") == "www.microsoft.com"

    # Explicitly empty string
    uri2 = build_vless_uri(vpn_config, current_sni="")
    base_and_query2 = uri2.split("#")[0]
    query_string2 = base_and_query2.split("?", 1)[1]
    params2 = dict(urllib.parse.parse_qsl(query_string2))
    assert params2.get("sni") == "www.microsoft.com"
