"""Tests for src/config.py — config loader and Pydantic validation.

Covers CONF-01 through CONF-05:
  CONF-01: config.yaml is single source of truth
  CONF-02: config loads into a validated Config object
  CONF-03: missing required fields raise descriptive errors
  CONF-04: rotation_queue entries reference known providers and locations
  CONF-05: new location = config edit only, no code change
"""
import pytest
import yaml
from pathlib import Path
from src.config import load_config, Config


@pytest.fixture
def valid_config_dict():
    return {
        "providers": {
            "hetzner": {
                "enabled": True,
                "api_key": "test-hetzner-key-abc123",
                "locations": [
                    {"id": "hel1", "name": "Helsinki", "server_type": "cx22"},
                    {"id": "fsn1", "name": "Falkenstein", "server_type": "cx22"},
                ],
                "image": "ubuntu-24.04",
                "ssh_key_name": "vpn-rotation",
            }
        },
        "rotation_queue": ["hetzner:hel1", "hetzner:fsn1"],
        "vpn": {
            "uuid": "<your-vless-uuid>",
            "reality_private_key": "<your-reality-private-key>",
            "reality_short_id": "<your-reality-short-id>",
            "reality_sni": ["www.microsoft.com", "www.apple.com"],
            "domain": "your-domain.com",
            "port": 8443,
            "transport": "xhttp",
            "xray_min_version": "v26.3.27",
        },
        "cloudflare": {
            "api_key": "test-cf-key-xyz789",
            "zone_id": "test-zone-id-abc",
            "record_name": "your-domain.com",
        },
        "telegram": {
            "bot_token": "123456:test-telegram-token",
            "admin_user_id": 12345678,
            "allowed_user_ids": [12345678, 87654321],
        },
        "state_file": "state.json",
    }


@pytest.fixture
def config_file(tmp_path, valid_config_dict):
    """Write fixture dict to a temporary YAML file, return path."""
    p = tmp_path / "config.yaml"
    p.write_text(yaml.dump(valid_config_dict))
    return p


def test_load_valid_config(config_file):
    """Fixture config with all sections loads to a Config object without error."""
    config = load_config(str(config_file))
    assert isinstance(config, Config)


def test_vpn_fields(config_file):
    """Config.vpn.uuid, .domain, .reality_private_key are populated from fixture."""
    config = load_config(str(config_file))
    assert config.vpn.uuid == "<your-vless-uuid>"
    assert config.vpn.domain == "your-domain.com"
    assert config.vpn.reality_private_key == "<your-reality-private-key>"


def test_rotation_queue(config_file):
    """Config.rotation_queue is a list of 'provider:location' strings."""
    config = load_config(str(config_file))
    assert isinstance(config.rotation_queue, list)
    assert config.rotation_queue == ["hetzner:hel1", "hetzner:fsn1"]
    assert all(":" in entry for entry in config.rotation_queue)


def test_providers_section(config_file):
    """Config.providers['hetzner'] has api_key and locations."""
    config = load_config(str(config_file))
    assert "hetzner" in config.providers
    hetzner = config.providers["hetzner"]
    assert hetzner.api_key == "test-hetzner-key-abc123"
    assert len(hetzner.locations) == 2


def test_missing_vpn_section(tmp_path, valid_config_dict):
    """Missing vpn section raises ValueError mentioning 'vpn'."""
    del valid_config_dict["vpn"]
    p = tmp_path / "config.yaml"
    p.write_text(yaml.dump(valid_config_dict))
    with pytest.raises(ValueError, match="vpn"):
        load_config(str(p))


def test_missing_providers_section(tmp_path, valid_config_dict):
    """Missing providers section raises ValueError."""
    del valid_config_dict["providers"]
    p = tmp_path / "config.yaml"
    p.write_text(yaml.dump(valid_config_dict))
    with pytest.raises(ValueError):
        load_config(str(p))


def test_invalid_slot_unknown_location(tmp_path, valid_config_dict):
    """rotation_queue entry 'hetzner:nonexistent' raises ValueError."""
    valid_config_dict["rotation_queue"] = ["hetzner:nonexistent"]
    p = tmp_path / "config.yaml"
    p.write_text(yaml.dump(valid_config_dict))
    with pytest.raises(ValueError, match="nonexistent"):
        load_config(str(p))


def test_invalid_slot_unknown_provider(tmp_path, valid_config_dict):
    """rotation_queue entry 'vultr:ams' (vultr not in providers) raises ValueError."""
    valid_config_dict["rotation_queue"] = ["vultr:ams"]
    p = tmp_path / "config.yaml"
    p.write_text(yaml.dump(valid_config_dict))
    with pytest.raises(ValueError, match="vultr"):
        load_config(str(p))


def test_invalid_slot_format(tmp_path, valid_config_dict):
    """rotation_queue entry without ':' raises ValueError."""
    valid_config_dict["rotation_queue"] = ["hetzner-hel1"]
    p = tmp_path / "config.yaml"
    p.write_text(yaml.dump(valid_config_dict))
    with pytest.raises(ValueError):
        load_config(str(p))


def test_new_location_no_code_change(tmp_path, valid_config_dict):
    """
    Adding a new location to providers.hetzner.locations + rotation_queue
    validates cleanly — proves CONF-05: new location = config edit only, zero code changes.
    """
    # Add a new location to the fixture (code-only change to the dict)
    valid_config_dict["providers"]["hetzner"]["locations"].append(
        {"id": "nbg1", "name": "Nuremberg", "server_type": "cx22"}
    )
    valid_config_dict["rotation_queue"].append("hetzner:nbg1")
    p = tmp_path / "config.yaml"
    p.write_text(yaml.dump(valid_config_dict))
    config = load_config(str(p))
    assert "hetzner:nbg1" in config.rotation_queue
    assert any(loc.id == "nbg1" for loc in config.providers["hetzner"].locations)


def test_file_not_found():
    """FileNotFoundError raised for a nonexistent path."""
    with pytest.raises(FileNotFoundError):
        load_config("/nonexistent/path/to/config.yaml")


# --- SNI pool tests -----------------------------------------------------------


def test_reality_sni_list_config(tmp_path, valid_config_dict):
    """Config with reality_sni as a list of 3 strings loads correctly."""
    valid_config_dict["vpn"]["reality_sni"] = [
        "www.microsoft.com",
        "www.apple.com",
        "www.google.com",
    ]
    p = tmp_path / "config.yaml"
    p.write_text(yaml.dump(valid_config_dict))
    config = load_config(str(p))
    assert isinstance(config.vpn.reality_sni, list)
    assert len(config.vpn.reality_sni) == 3


def test_reality_sni_single_string_backward_compat(tmp_path, valid_config_dict):
    """Config with reality_sni as a single string normalizes to a one-element list."""
    valid_config_dict["vpn"]["reality_sni"] = "www.microsoft.com"
    p = tmp_path / "config.yaml"
    p.write_text(yaml.dump(valid_config_dict))
    config = load_config(str(p))
    assert config.vpn.reality_sni == ["www.microsoft.com"]


# --- Fallback transport field tests -------------------------------------------


def test_fallback_fields_default_disabled(config_file):
    """VpnConfig without fallback fields loads with all fallbacks disabled."""
    config = load_config(str(config_file))
    assert config.vpn.xdns_enabled is False
    assert config.vpn.xdns_domain == ""
    assert config.vpn.xicmp_enabled is False
    assert config.vpn.xicmp_id == 0
    assert config.vpn.mkcp_password == ""


def test_xdns_enabled_with_domain(tmp_path, valid_config_dict):
    """VpnConfig with xdns_enabled=True and xdns_domain set loads without error."""
    valid_config_dict["vpn"]["xdns_enabled"] = True
    valid_config_dict["vpn"]["xdns_domain"] = "t.silverglass.live"
    p = tmp_path / "config.yaml"
    p.write_text(yaml.dump(valid_config_dict))
    config = load_config(str(p))
    assert config.vpn.xdns_enabled is True
    assert config.vpn.xdns_domain == "t.silverglass.live"


def test_xdns_enabled_without_domain_raises(tmp_path, valid_config_dict):
    """VpnConfig with xdns_enabled=True but xdns_domain empty raises ValueError."""
    valid_config_dict["vpn"]["xdns_enabled"] = True
    valid_config_dict["vpn"]["xdns_domain"] = ""
    p = tmp_path / "config.yaml"
    p.write_text(yaml.dump(valid_config_dict))
    with pytest.raises(ValueError, match="xdns_domain"):
        load_config(str(p))


def test_xdns_disabled_without_domain_ok(tmp_path, valid_config_dict):
    """VpnConfig with xdns_enabled=False and xdns_domain empty loads fine."""
    valid_config_dict["vpn"]["xdns_enabled"] = False
    valid_config_dict["vpn"]["xdns_domain"] = ""
    p = tmp_path / "config.yaml"
    p.write_text(yaml.dump(valid_config_dict))
    config = load_config(str(p))
    assert config.vpn.xdns_enabled is False


def test_xicmp_enabled_no_extra_validation(tmp_path, valid_config_dict):
    """VpnConfig with xicmp_enabled=True loads without needing xicmp_id."""
    valid_config_dict["vpn"]["xicmp_enabled"] = True
    p = tmp_path / "config.yaml"
    p.write_text(yaml.dump(valid_config_dict))
    config = load_config(str(p))
    assert config.vpn.xicmp_enabled is True
    assert config.vpn.xicmp_id == 0  # default


def test_mkcp_password_optional(tmp_path, valid_config_dict):
    """VpnConfig with mkcp_password set loads correctly."""
    valid_config_dict["vpn"]["mkcp_password"] = "my-secret"
    p = tmp_path / "config.yaml"
    p.write_text(yaml.dump(valid_config_dict))
    config = load_config(str(p))
    assert config.vpn.mkcp_password == "my-secret"


def test_all_fallback_fields_set(tmp_path, valid_config_dict):
    """VpnConfig with all fallback fields set loads correctly."""
    valid_config_dict["vpn"]["xdns_enabled"] = True
    valid_config_dict["vpn"]["xdns_domain"] = "t.example.com"
    valid_config_dict["vpn"]["xicmp_enabled"] = True
    valid_config_dict["vpn"]["xicmp_id"] = 1234
    valid_config_dict["vpn"]["mkcp_password"] = "secret"
    p = tmp_path / "config.yaml"
    p.write_text(yaml.dump(valid_config_dict))
    config = load_config(str(p))
    assert config.vpn.xdns_enabled is True
    assert config.vpn.xdns_domain == "t.example.com"
    assert config.vpn.xicmp_enabled is True
    assert config.vpn.xicmp_id == 1234
    assert config.vpn.mkcp_password == "secret"
