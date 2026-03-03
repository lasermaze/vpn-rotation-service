"""Tests for src/config.py — config loader and Pydantic validation."""
import os
import tempfile
from pathlib import Path

import pytest
import yaml


# Minimal valid config dict for use across tests (non-placeholder values)
VALID_CONFIG = {
    "providers": {
        "hetzner": {
            "enabled": True,
            "api_key": "test-api-key-abc123",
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
        "reality_sni": "www.microsoft.com",
        "domain": "your-domain.com",
        "port": 443,
    },
    "cloudflare": {
        "api_key": "cf-api-key-test123",
        "zone_id": "zone-id-test456",
        "record_name": "your-domain.com",
    },
    "telegram": {
        "bot_token": "1234567890:ABCdef-testtoken",
        "admin_user_id": 42,
        "allowed_user_ids": [42, 99],
    },
    "state_file": "state.json",
}


def write_yaml_fixture(data: dict, path: Path) -> None:
    """Write a dict as YAML to a temp file."""
    with path.open("w") as f:
        yaml.dump(data, f)


# --- load_config: file path handling ---

def test_load_config_raises_file_not_found():
    """load_config raises FileNotFoundError for a non-existent path."""
    from src.config import load_config
    with pytest.raises(FileNotFoundError):
        load_config("/nonexistent/path/config.yaml")


def test_load_config_raises_file_not_found_relative():
    """load_config raises FileNotFoundError (not AttributeError or ImportError)."""
    from src.config import load_config
    with pytest.raises(FileNotFoundError):
        load_config("this_file_does_not_exist.yaml")


def test_load_config_returns_config_object():
    """load_config returns a Config object when given valid YAML."""
    from src.config import load_config, Config
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(VALID_CONFIG, f)
        tmp_path = f.name
    try:
        config = load_config(tmp_path)
        assert isinstance(config, Config)
    finally:
        os.unlink(tmp_path)


# --- Provider section ---

def test_config_providers_hetzner_accessible():
    """Config.providers['hetzner'] returns a ProviderConfig."""
    from src.config import load_config, ProviderConfig
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(VALID_CONFIG, f)
        tmp_path = f.name
    try:
        config = load_config(tmp_path)
        assert "hetzner" in config.providers
        hetzner = config.providers["hetzner"]
        assert isinstance(hetzner, ProviderConfig)
        assert hetzner.api_key == "test-api-key-abc123"
        assert hetzner.image == "ubuntu-24.04"
        assert hetzner.ssh_key_name == "vpn-rotation"
        assert len(hetzner.locations) == 2
    finally:
        os.unlink(tmp_path)


def test_config_provider_location_ids():
    """ProviderConfig.location_ids returns a set of location ID strings."""
    from src.config import load_config
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(VALID_CONFIG, f)
        tmp_path = f.name
    try:
        config = load_config(tmp_path)
        hetzner = config.providers["hetzner"]
        assert hetzner.location_ids == {"hel1", "fsn1"}
    finally:
        os.unlink(tmp_path)


# --- rotation_queue ---

def test_config_rotation_queue_is_list_of_strings():
    """Config.rotation_queue is a list of 'provider:location' strings."""
    from src.config import load_config
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(VALID_CONFIG, f)
        tmp_path = f.name
    try:
        config = load_config(tmp_path)
        assert config.rotation_queue == ["hetzner:hel1", "hetzner:fsn1"]
        assert all(isinstance(s, str) for s in config.rotation_queue)
    finally:
        os.unlink(tmp_path)


# --- VPN section ---

def test_config_vpn_fields_accessible():
    """Config.vpn has uuid, domain, reality_private_key as strings."""
    from src.config import load_config
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(VALID_CONFIG, f)
        tmp_path = f.name
    try:
        config = load_config(tmp_path)
        assert config.vpn.uuid == "<your-vless-uuid>"
        assert config.vpn.domain == "your-domain.com"
        assert config.vpn.reality_private_key == "<your-reality-private-key>"
        assert config.vpn.port == 443
    finally:
        os.unlink(tmp_path)


# --- Cloudflare section ---

def test_config_cloudflare_fields_accessible():
    """Config.cloudflare has api_key, zone_id, record_name as strings."""
    from src.config import load_config
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(VALID_CONFIG, f)
        tmp_path = f.name
    try:
        config = load_config(tmp_path)
        assert config.cloudflare.api_key == "cf-api-key-test123"
        assert config.cloudflare.zone_id == "zone-id-test456"
        assert config.cloudflare.record_name == "your-domain.com"
    finally:
        os.unlink(tmp_path)


# --- Telegram section ---

def test_config_telegram_fields_accessible():
    """Config.telegram has bot_token, admin_user_id, allowed_user_ids."""
    from src.config import load_config
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(VALID_CONFIG, f)
        tmp_path = f.name
    try:
        config = load_config(tmp_path)
        assert config.telegram.bot_token == "1234567890:ABCdef-testtoken"
        assert config.telegram.admin_user_id == 42
        assert config.telegram.allowed_user_ids == [42, 99]
    finally:
        os.unlink(tmp_path)


# --- Validation: rotation_queue referencing unknown provider ---

def test_rotation_queue_unknown_provider_raises_value_error():
    """rotation_queue entry with unknown provider raises ValueError."""
    from src.config import load_config
    bad_config = {**VALID_CONFIG, "rotation_queue": ["digitalocean:nyc1"]}
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(bad_config, f)
        tmp_path = f.name
    try:
        with pytest.raises(ValueError, match="digitalocean"):
            load_config(tmp_path)
    finally:
        os.unlink(tmp_path)


def test_rotation_queue_unknown_location_raises_value_error():
    """rotation_queue entry with unknown location raises ValueError."""
    from src.config import load_config
    bad_config = {**VALID_CONFIG, "rotation_queue": ["hetzner:ams1"]}
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(bad_config, f)
        tmp_path = f.name
    try:
        with pytest.raises(ValueError, match="ams1"):
            load_config(tmp_path)
    finally:
        os.unlink(tmp_path)


def test_rotation_queue_bad_format_raises_value_error():
    """rotation_queue entry without ':' separator raises ValueError."""
    from src.config import load_config
    bad_config = {**VALID_CONFIG, "rotation_queue": ["hetzner"]}
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(bad_config, f)
        tmp_path = f.name
    try:
        with pytest.raises(ValueError):
            load_config(tmp_path)
    finally:
        os.unlink(tmp_path)


# --- Validation: missing required fields ---

def test_missing_vpn_uuid_raises_value_error():
    """Missing vpn.uuid raises ValueError."""
    from src.config import load_config
    import copy
    bad_config = copy.deepcopy(VALID_CONFIG)
    del bad_config["vpn"]["uuid"]
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(bad_config, f)
        tmp_path = f.name
    try:
        with pytest.raises(ValueError):
            load_config(tmp_path)
    finally:
        os.unlink(tmp_path)


def test_placeholder_uuid_raises_value_error():
    """vpn.uuid set to YOUR_... placeholder raises ValueError."""
    from src.config import load_config
    import copy
    bad_config = copy.deepcopy(VALID_CONFIG)
    bad_config["vpn"]["uuid"] = "YOUR_UUID_HERE"
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(bad_config, f)
        tmp_path = f.name
    try:
        with pytest.raises(ValueError):
            load_config(tmp_path)
    finally:
        os.unlink(tmp_path)
