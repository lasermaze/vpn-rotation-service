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
