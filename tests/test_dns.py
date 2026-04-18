"""Unit tests for src/dns.py — update_dns() Cloudflare A record updater."""
from __future__ import annotations

import pytest
from unittest.mock import MagicMock, patch


def make_cf_config(record_name="your-domain.com", zone_id="zone123", api_key="apikey456"):
    """Build a minimal CloudflareConfig-like mock."""
    cf_config = MagicMock()
    cf_config.record_name = record_name
    cf_config.zone_id = zone_id
    cf_config.api_key = api_key
    return cf_config


def make_fake_record(name, rtype, record_id):
    """Build a mock DNS record object."""
    record = MagicMock()
    record.name = name
    record.type = rtype
    record.id = record_id
    return record


def test_update_dns_success():
    """update_dns calls records.update with correct args when the A record is found."""
    cf_config = make_cf_config()
    new_ip = "1.2.3.4"

    matching_record = make_fake_record("your-domain.com", "A", "rec123")
    other_record = make_fake_record("other.your-domain.com", "A", "rec456")

    with patch("src.dns.Cloudflare") as MockCloudflare:
        mock_client = MagicMock()
        MockCloudflare.return_value = mock_client
        mock_client.dns.records.list.return_value = [other_record, matching_record]

        from src.dns import update_dns
        update_dns(cf_config, new_ip)

        mock_client.dns.records.update.assert_called_once_with(
            zone_id="zone123",
            dns_record_id="rec123",
            type="A",
            name="your-domain.com",
            content="1.2.3.4",
            ttl=60,
        )


def test_update_dns_no_record_raises_runtime_error():
    """update_dns raises RuntimeError when no matching A record is found in the zone."""
    cf_config = make_cf_config(record_name="your-domain.com")
    new_ip = "5.6.7.8"

    # List contains records with different names and types — none match
    wrong_name_record = make_fake_record("other.example.com", "A", "rec789")
    cname_record = make_fake_record("your-domain.com", "CNAME", "rec999")

    with patch("src.dns.Cloudflare") as MockCloudflare:
        mock_client = MagicMock()
        MockCloudflare.return_value = mock_client
        mock_client.dns.records.list.return_value = [wrong_name_record, cname_record]

        from src.dns import update_dns
        with pytest.raises(RuntimeError, match="DNS A record not found"):
            update_dns(cf_config, new_ip)


def test_update_dns_empty_zone_raises_runtime_error():
    """update_dns raises RuntimeError when the zone has no records at all."""
    cf_config = make_cf_config()
    new_ip = "9.9.9.9"

    with patch("src.dns.Cloudflare") as MockCloudflare:
        mock_client = MagicMock()
        MockCloudflare.return_value = mock_client
        mock_client.dns.records.list.return_value = []

        from src.dns import update_dns
        with pytest.raises(RuntimeError):
            update_dns(cf_config, new_ip)


# ---------------------------------------------------------------------------
# Tests for update_xdns_records
# ---------------------------------------------------------------------------


def make_vpn_config_mock(xdns_domain="t.silverglass.live"):
    """Build a minimal VpnConfig-like mock for XDNS tests."""
    vpn = MagicMock()
    vpn.xdns_domain = xdns_domain
    return vpn


def test_update_xdns_records_creates_a_and_ns_when_missing():
    """When no existing A or NS records match, creates both."""
    cf_config = make_cf_config()
    vpn = make_vpn_config_mock(xdns_domain="t.silverglass.live")
    new_ip = "10.20.30.40"

    with patch("src.dns.Cloudflare") as MockCloudflare:
        mock_client = MagicMock()
        MockCloudflare.return_value = mock_client
        mock_client.dns.records.list.return_value = []  # No existing records

        from src.dns import update_xdns_records
        update_xdns_records(cf_config, vpn, new_ip)

        # Should create A record for ns.silverglass.live -> new_ip
        create_calls = mock_client.dns.records.create.call_args_list
        assert len(create_calls) == 2, f"Expected 2 create calls, got {len(create_calls)}"

        # Check A record creation
        a_call = [c for c in create_calls if c.kwargs.get("type") == "A"]
        assert len(a_call) == 1, "Expected one A record create call"
        assert a_call[0].kwargs["name"] == "ns.silverglass.live"
        assert a_call[0].kwargs["content"] == "10.20.30.40"
        assert a_call[0].kwargs["ttl"] == 60

        # Check NS record creation
        ns_call = [c for c in create_calls if c.kwargs.get("type") == "NS"]
        assert len(ns_call) == 1, "Expected one NS record create call"
        assert ns_call[0].kwargs["name"] == "t.silverglass.live"
        assert ns_call[0].kwargs["content"] == "ns.silverglass.live"
        assert ns_call[0].kwargs["ttl"] == 60


def test_update_xdns_records_updates_existing_a_record():
    """When A record for ns hostname already exists, updates it instead of creating."""
    cf_config = make_cf_config()
    vpn = make_vpn_config_mock(xdns_domain="t.silverglass.live")
    new_ip = "10.20.30.40"

    existing_a = make_fake_record("ns.silverglass.live", "A", "rec_a_123")

    with patch("src.dns.Cloudflare") as MockCloudflare:
        mock_client = MagicMock()
        MockCloudflare.return_value = mock_client
        mock_client.dns.records.list.return_value = [existing_a]

        from src.dns import update_xdns_records
        update_xdns_records(cf_config, vpn, new_ip)

        # Should update the existing A record
        mock_client.dns.records.update.assert_called_once_with(
            zone_id="zone123",
            dns_record_id="rec_a_123",
            type="A",
            name="ns.silverglass.live",
            content="10.20.30.40",
            ttl=60,
        )

        # Should create NS record (not existing)
        create_calls = mock_client.dns.records.create.call_args_list
        ns_calls = [c for c in create_calls if c.kwargs.get("type") == "NS"]
        assert len(ns_calls) == 1


def test_update_xdns_records_skips_ns_if_already_exists():
    """When NS record for xdns_domain already points to ns hostname, no NS create/update."""
    cf_config = make_cf_config()
    vpn = make_vpn_config_mock(xdns_domain="t.silverglass.live")
    new_ip = "10.20.30.40"

    existing_ns = make_fake_record("t.silverglass.live", "NS", "rec_ns_456")
    existing_ns.content = "ns.silverglass.live"

    with patch("src.dns.Cloudflare") as MockCloudflare:
        mock_client = MagicMock()
        MockCloudflare.return_value = mock_client
        mock_client.dns.records.list.return_value = [existing_ns]

        from src.dns import update_xdns_records
        update_xdns_records(cf_config, vpn, new_ip)

        # Should create A record (not existing) but NOT create NS record
        create_calls = mock_client.dns.records.create.call_args_list
        ns_creates = [c for c in create_calls if c.kwargs.get("type") == "NS"]
        assert len(ns_creates) == 0, "Should not create NS when it already exists"


def test_update_xdns_records_ns_hostname_derivation():
    """NS hostname is derived by replacing first label with 'ns'."""
    cf_config = make_cf_config()
    vpn = make_vpn_config_mock(xdns_domain="tunnel.example.org")
    new_ip = "5.5.5.5"

    with patch("src.dns.Cloudflare") as MockCloudflare:
        mock_client = MagicMock()
        MockCloudflare.return_value = mock_client
        mock_client.dns.records.list.return_value = []

        from src.dns import update_xdns_records
        update_xdns_records(cf_config, vpn, new_ip)

        create_calls = mock_client.dns.records.create.call_args_list
        a_call = [c for c in create_calls if c.kwargs.get("type") == "A"]
        assert a_call[0].kwargs["name"] == "ns.example.org"

        ns_call = [c for c in create_calls if c.kwargs.get("type") == "NS"]
        assert ns_call[0].kwargs["content"] == "ns.example.org"
