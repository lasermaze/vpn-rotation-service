"""Tests for state persistence and rotation engine logic."""
import json
import pytest
import asyncio
from pathlib import Path
from typing import Optional
from unittest.mock import AsyncMock, MagicMock, patch

from src.state import RotationState, load_state, save_state
from src.providers.base import CreatedServer, ServerSpec


# --- State tests ---------------------------------------------------------------

def make_state(index=0):
    return RotationState(
        queue_index=index,
        current_server_id="42",
        current_provider="hetzner",
        current_location="hel1",
        current_ip="1.2.3.4",
        current_sni="www.example.com",
    )


def test_save_load_roundtrip(tmp_path):
    state_file = str(tmp_path / "state.json")
    s = make_state()
    save_state(s, state_file)
    loaded = load_state(state_file)
    assert loaded == s


def test_load_missing_file(tmp_path):
    result = load_state(str(tmp_path / "nonexistent.json"))
    assert result is None


def test_load_malformed_json(tmp_path):
    f = tmp_path / "state.json"
    f.write_text("not json {{{")
    result = load_state(str(f))
    assert result is None


def test_save_atomic_write(tmp_path):
    """save_state must not leave a .tmp file behind."""
    state_file = str(tmp_path / "state.json")
    s = make_state()
    save_state(s, state_file)
    assert not (tmp_path / "state.tmp").exists()
    assert (tmp_path / "state.json").exists()


# --- Rotation engine tests -----------------------------------------------------

def make_config_mock(rotation_queue=None):
    """Build a minimal Config-like mock for rotation tests."""
    config = MagicMock()
    config.rotation_queue = rotation_queue or ["hetzner:hel1", "hetzner:fsn1"]
    config.state_file = "state.json"
    config.vpn.port = 8443
    config.vpn.uuid = "test-uuid"
    config.vpn.reality_private_key = "priv"
    config.vpn.reality_short_id = "shortid"
    config.vpn.reality_sni = ["www.example.com", "www.apple.com"]
    config.vpn.transport = "xhttp"
    config.vpn.xray_min_version = "v26.3"
    # Provider config
    loc1 = MagicMock()
    loc1.id = "hel1"
    loc1.server_type = "cx22"
    loc2 = MagicMock()
    loc2.id = "fsn1"
    loc2.server_type = "cx22"
    provider = MagicMock()
    provider.api_key = "test-key"
    provider.image = "ubuntu-24.04"
    provider.ssh_key_name = "vpn-rotation"
    provider.locations = [loc1, loc2]
    config.providers = {"hetzner": provider}
    return config


FAKE_SERVER = CreatedServer(
    server_id="99",
    public_ip="5.6.7.8",
    provider="hetzner",
    location_id="hel1",
)


@pytest.mark.asyncio
async def test_rotate_no_state_uses_first_slot():
    """With state=None, rotate uses queue index 0."""
    config = make_config_mock()
    with (
        patch("src.rotation.get_adapter") as mock_get_adapter,
        patch("src.rotation._install_xray_sync"),
        patch("src.rotation._verify_vless", new_callable=AsyncMock),
    ):
        instance = MagicMock()
        instance.create_server.return_value = FAKE_SERVER
        mock_get_adapter.return_value = instance
        from src.rotation import rotate
        new_state = await rotate(config, None)
    assert new_state.queue_index == 0
    assert new_state.current_ip == "5.6.7.8"


@pytest.mark.asyncio
async def test_rotate_advances_queue_index():
    """rotate() with state at index 0 advances to index 1."""
    config = make_config_mock()
    current_state = make_state(index=0)
    server_at_fsn1 = CreatedServer("100", "9.8.7.6", "hetzner", "fsn1")
    with (
        patch("src.rotation.get_adapter") as mock_get_adapter,
        patch("src.rotation._install_xray_sync"),
        patch("src.rotation._verify_vless", new_callable=AsyncMock),
    ):
        instance = MagicMock()
        instance.create_server.return_value = server_at_fsn1
        mock_get_adapter.return_value = instance
        from src.rotation import rotate
        new_state = await rotate(config, current_state)
    assert new_state.queue_index == 1
    assert new_state.current_location == "fsn1"


@pytest.mark.asyncio
async def test_rotate_calls_destroy_when_state_provided():
    """rotate() must destroy the current server when state is not None."""
    config = make_config_mock()
    current_state = make_state(index=0)
    with (
        patch("src.rotation.get_adapter") as mock_get_adapter,
        patch("src.rotation._install_xray_sync"),
        patch("src.rotation._verify_vless", new_callable=AsyncMock),
    ):
        instance = MagicMock()
        instance.create_server.return_value = FAKE_SERVER
        mock_get_adapter.return_value = instance
        from src.rotation import rotate
        await rotate(config, current_state)
    instance.destroy_server.assert_called_once_with(current_state.current_server_id)


@pytest.mark.asyncio
async def test_rotate_no_destroy_when_no_state():
    """rotate() must NOT call destroy when state is None."""
    config = make_config_mock()
    with (
        patch("src.rotation.get_adapter") as mock_get_adapter,
        patch("src.rotation._install_xray_sync"),
        patch("src.rotation._verify_vless", new_callable=AsyncMock),
    ):
        instance = MagicMock()
        instance.create_server.return_value = FAKE_SERVER
        mock_get_adapter.return_value = instance
        from src.rotation import rotate
        await rotate(config, None)
    instance.destroy_server.assert_not_called()


@pytest.mark.asyncio
async def test_rotate_returns_new_state_with_server_id():
    """rotate() returns RotationState with new server_id, IP, and location."""
    config = make_config_mock()
    with (
        patch("src.rotation.get_adapter") as mock_get_adapter,
        patch("src.rotation._install_xray_sync"),
        patch("src.rotation._verify_vless", new_callable=AsyncMock),
    ):
        instance = MagicMock()
        instance.create_server.return_value = FAKE_SERVER
        mock_get_adapter.return_value = instance
        from src.rotation import rotate
        new_state = await rotate(config, None)
    assert new_state.current_server_id == "99"
    assert new_state.current_ip == "5.6.7.8"
    assert new_state.current_provider == "hetzner"


# --- SNI pool tests -----------------------------------------------------------


@pytest.mark.asyncio
async def test_rotate_state_has_current_sni():
    """After rotate(), new_state.current_sni is set to a value from the SNI pool."""
    config = make_config_mock()
    with (
        patch("src.rotation.get_adapter") as mock_get_adapter,
        patch("src.rotation._install_xray_sync"),
        patch("src.rotation._verify_vless", new_callable=AsyncMock),
    ):
        instance = MagicMock()
        instance.create_server.return_value = FAKE_SERVER
        mock_get_adapter.return_value = instance
        from src.rotation import rotate
        new_state = await rotate(config, None)
    assert new_state.current_sni != ""
    assert new_state.current_sni in config.vpn.reality_sni


@pytest.mark.asyncio
async def test_build_xray_config_uses_provided_sni():
    """_build_xray_config uses the explicit sni parameter in dest and serverNames."""
    from src.rotation import _build_xray_config
    vpn_config = make_config_mock().vpn
    xray = _build_xray_config(vpn_config, "www.apple.com")
    reality = xray["inbounds"][0]["streamSettings"]["realitySettings"]
    assert reality["dest"] == "www.apple.com:443"
    assert reality["serverNames"] == ["www.apple.com"]


def test_state_current_sni_roundtrip(tmp_path):
    """RotationState with current_sni survives save_state/load_state."""
    state_file = str(tmp_path / "state.json")
    s = RotationState(
        queue_index=0,
        current_server_id="42",
        current_provider="hetzner",
        current_location="hel1",
        current_ip="1.2.3.4",
        current_sni="www.apple.com",
    )
    save_state(s, state_file)
    loaded = load_state(state_file)
    assert loaded.current_sni == "www.apple.com"


def test_load_state_missing_current_sni_defaults(tmp_path):
    """State JSON without current_sni field loads with current_sni == '' (backward compat)."""
    state_file = tmp_path / "state.json"
    state_file.write_text(json.dumps({
        "queue_index": 0,
        "current_server_id": "42",
        "current_provider": "hetzner",
        "current_location": "hel1",
        "current_ip": "1.2.3.4",
    }))
    loaded = load_state(str(state_file))
    assert loaded.current_sni == ""
