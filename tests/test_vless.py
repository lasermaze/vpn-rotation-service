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


# --- XDNS fallback URI tests -------------------------------------------------

import json


def make_vpn_config_xdns(**overrides):
    """Build a VpnConfig-like mock with XDNS fields."""
    vpn = MagicMock()
    vpn.uuid = overrides.get("uuid", "test-uuid")
    vpn.domain = overrides.get("domain", "your-domain.com")
    vpn.xdns_domain = overrides.get("xdns_domain", "t.silverglass.live")
    vpn.xicmp_id = overrides.get("xicmp_id", 1234)
    vpn.mkcp_password = overrides.get("mkcp_password", "")
    return vpn


def test_build_vless_xdns_uri_basic():
    """build_vless_xdns_uri produces vless:// with type=kcp, mtu=130, tti=50, fm= param."""
    from src.vless import build_vless_xdns_uri

    vpn = make_vpn_config_xdns()
    uri = build_vless_xdns_uri(vpn, "1.2.3.4")

    assert uri.startswith("vless://")
    assert "type=kcp" in uri
    assert "mtu=130" in uri
    assert "tti=50" in uri
    assert "fm=" in uri


def test_build_vless_xdns_uri_host_and_port():
    """XDNS URI uses xdns_domain as host and port 53."""
    from src.vless import build_vless_xdns_uri

    vpn = make_vpn_config_xdns(xdns_domain="t.silverglass.live")
    uri = build_vless_xdns_uri(vpn, "1.2.3.4")

    # Extract host:port from vless://uuid@HOST:PORT?
    after_at = uri.split("@", 1)[1]
    host_port = after_at.split("?")[0]
    host, port = host_port.rsplit(":", 1)
    assert host == "t.silverglass.live"
    assert port == "53"


def test_build_vless_xdns_uri_finalmask_content():
    """fm= param decodes to valid JSON with xdns resolver format."""
    from src.vless import build_vless_xdns_uri

    vpn = make_vpn_config_xdns(xdns_domain="t.silverglass.live")
    uri = build_vless_xdns_uri(vpn, "1.2.3.4")

    # Extract fm= value
    base_and_query = uri.split("#")[0]
    query_string = base_and_query.split("?", 1)[1]
    params = dict(urllib.parse.parse_qsl(query_string))
    fm_json = json.loads(params["fm"])

    assert "udp" in fm_json
    assert fm_json["udp"][0]["type"] == "xdns"
    resolvers = fm_json["udp"][0]["settings"]["resolvers"]
    assert len(resolvers) == 1
    assert "t.silverglass.live" in resolvers[0]
    assert "udp://8.8.8.8:53" in resolvers[0]


def test_build_vless_xdns_uri_fragment():
    """XDNS URI fragment is domain + '-xdns'."""
    from src.vless import build_vless_xdns_uri

    vpn = make_vpn_config_xdns(domain="my.domain.com")
    uri = build_vless_xdns_uri(vpn, "1.2.3.4")

    fragment = uri.split("#", 1)[1]
    assert fragment == "my.domain.com-xdns"


def test_build_vless_xdns_uri_with_mkcp_password():
    """When mkcp_password is set, fm= JSON includes mkcp-aes128gcm entry."""
    from src.vless import build_vless_xdns_uri

    vpn = make_vpn_config_xdns(mkcp_password="secret123")
    uri = build_vless_xdns_uri(vpn, "1.2.3.4")

    base_and_query = uri.split("#")[0]
    query_string = base_and_query.split("?", 1)[1]
    params = dict(urllib.parse.parse_qsl(query_string))
    fm_json = json.loads(params["fm"])

    assert len(fm_json["udp"]) == 2
    assert fm_json["udp"][0]["type"] == "xdns"
    assert fm_json["udp"][1]["type"] == "mkcp-aes128gcm"
    assert fm_json["udp"][1]["settings"]["password"] == "secret123"


def test_build_vless_xdns_uri_no_mkcp_when_empty():
    """When mkcp_password is empty, fm= JSON has only xdns entry."""
    from src.vless import build_vless_xdns_uri

    vpn = make_vpn_config_xdns(mkcp_password="")
    uri = build_vless_xdns_uri(vpn, "1.2.3.4")

    base_and_query = uri.split("#")[0]
    query_string = base_and_query.split("?", 1)[1]
    params = dict(urllib.parse.parse_qsl(query_string))
    fm_json = json.loads(params["fm"])

    assert len(fm_json["udp"]) == 1
    assert fm_json["udp"][0]["type"] == "xdns"


# --- XICMP fallback URI tests ------------------------------------------------


def test_build_vless_xicmp_uri_basic():
    """build_vless_xicmp_uri produces vless:// with type=kcp, mtu=1350, tti=50, fm= param."""
    from src.vless import build_vless_xicmp_uri

    vpn = make_vpn_config_xdns(xicmp_id=5678)
    uri = build_vless_xicmp_uri(vpn, "5.6.7.8")

    assert uri.startswith("vless://")
    assert "type=kcp" in uri
    assert "mtu=1350" in uri
    assert "tti=50" in uri
    assert "fm=" in uri


def test_build_vless_xicmp_uri_host_and_port():
    """XICMP URI uses server_ip as host and port 443."""
    from src.vless import build_vless_xicmp_uri

    vpn = make_vpn_config_xdns()
    uri = build_vless_xicmp_uri(vpn, "5.6.7.8")

    after_at = uri.split("@", 1)[1]
    host_port = after_at.split("?")[0]
    host, port = host_port.rsplit(":", 1)
    assert host == "5.6.7.8"
    assert port == "443"


def test_build_vless_xicmp_uri_finalmask_content():
    """fm= param decodes to valid JSON with xicmp id."""
    from src.vless import build_vless_xicmp_uri

    vpn = make_vpn_config_xdns(xicmp_id=1234)
    uri = build_vless_xicmp_uri(vpn, "5.6.7.8")

    base_and_query = uri.split("#")[0]
    query_string = base_and_query.split("?", 1)[1]
    params = dict(urllib.parse.parse_qsl(query_string))
    fm_json = json.loads(params["fm"])

    assert "udp" in fm_json
    assert fm_json["udp"][0]["type"] == "xicmp"
    assert fm_json["udp"][0]["settings"]["id"] == 1234


def test_build_vless_xicmp_uri_fragment():
    """XICMP URI fragment is domain + '-xicmp'."""
    from src.vless import build_vless_xicmp_uri

    vpn = make_vpn_config_xdns(domain="my.domain.com")
    uri = build_vless_xicmp_uri(vpn, "5.6.7.8")

    fragment = uri.split("#", 1)[1]
    assert fragment == "my.domain.com-xicmp"


def test_build_vless_xicmp_uri_with_mkcp_password():
    """When mkcp_password is set, XICMP fm= JSON includes mkcp-aes128gcm entry."""
    from src.vless import build_vless_xicmp_uri

    vpn = make_vpn_config_xdns(mkcp_password="mypass", xicmp_id=42)
    uri = build_vless_xicmp_uri(vpn, "5.6.7.8")

    base_and_query = uri.split("#")[0]
    query_string = base_and_query.split("?", 1)[1]
    params = dict(urllib.parse.parse_qsl(query_string))
    fm_json = json.loads(params["fm"])

    assert len(fm_json["udp"]) == 2
    assert fm_json["udp"][0]["type"] == "xicmp"
    assert fm_json["udp"][1]["type"] == "mkcp-aes128gcm"
    assert fm_json["udp"][1]["settings"]["password"] == "mypass"
