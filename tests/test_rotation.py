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

def make_config_mock(rotation_queue=None, **vpn_overrides):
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
    config.vpn.xray_min_version = "v26.3.27"
    # Fallback transport defaults
    config.vpn.xdns_enabled = False
    config.vpn.xdns_domain = ""
    config.vpn.xicmp_enabled = False
    config.vpn.xicmp_id = 0
    config.vpn.mkcp_password = ""
    # Apply overrides
    for key, value in vpn_overrides.items():
        setattr(config.vpn, key, value)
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


# --- Fallback transport / multi-inbound tests ---------------------------------


def test_build_xray_config_no_fallbacks_single_inbound():
    """With xdns_enabled=False and xicmp_enabled=False, config has exactly 1 inbound."""
    from src.rotation import _build_xray_config
    config = make_config_mock()
    xray = _build_xray_config(config.vpn, "www.example.com")
    assert len(xray["inbounds"]) == 1
    assert xray["inbounds"][0]["streamSettings"]["network"] == "xhttp"


def test_build_xray_config_xdns_inbound():
    """With xdns_enabled=True, config includes a XDNS inbound on port 53."""
    from src.rotation import _build_xray_config
    config = make_config_mock(xdns_enabled=True, xdns_domain="t.example.com")
    xray = _build_xray_config(config.vpn, "www.example.com")
    assert len(xray["inbounds"]) == 2
    xdns_ib = xray["inbounds"][1]
    assert xdns_ib["tag"] == "vless-xdns"
    assert xdns_ib["port"] == 53
    assert xdns_ib["protocol"] == "vless"
    assert xdns_ib["streamSettings"]["network"] == "kcp"
    assert xdns_ib["streamSettings"]["kcpSettings"]["mtu"] == 900
    fm = xdns_ib["streamSettings"]["finalmask"]["udp"]
    assert fm[0]["type"] == "xdns"
    assert fm[0]["settings"]["domains"] == ["t.example.com"]


def test_build_xray_config_xicmp_inbound():
    """With xicmp_enabled=True, config includes a XICMP inbound on port 1."""
    from src.rotation import _build_xray_config
    config = make_config_mock(xicmp_enabled=True, xicmp_id=1234)
    xray = _build_xray_config(config.vpn, "www.example.com")
    assert len(xray["inbounds"]) == 2
    xicmp_ib = xray["inbounds"][1]
    assert xicmp_ib["tag"] == "vless-xicmp"
    assert xicmp_ib["port"] == 1
    assert xicmp_ib["streamSettings"]["network"] == "kcp"
    assert xicmp_ib["streamSettings"]["kcpSettings"]["mtu"] == 1350
    fm = xicmp_ib["streamSettings"]["finalmask"]["udp"]
    assert fm[0]["type"] == "xicmp"
    assert fm[0]["settings"]["id"] == 1234


def test_build_xray_config_both_fallbacks():
    """With both xdns and xicmp enabled, config has 3 inbounds."""
    from src.rotation import _build_xray_config
    config = make_config_mock(
        xdns_enabled=True, xdns_domain="t.example.com",
        xicmp_enabled=True, xicmp_id=5678,
    )
    xray = _build_xray_config(config.vpn, "www.example.com")
    assert len(xray["inbounds"]) == 3
    tags = [ib.get("tag") for ib in xray["inbounds"] if "tag" in ib]
    assert "vless-xdns" in tags
    assert "vless-xicmp" in tags


def test_build_xray_config_mkcp_password_in_xdns():
    """With mkcp_password set, XDNS inbound includes mkcp-aes128gcm finalmask entry."""
    from src.rotation import _build_xray_config
    config = make_config_mock(
        xdns_enabled=True, xdns_domain="t.example.com",
        mkcp_password="secret",
    )
    xray = _build_xray_config(config.vpn, "www.example.com")
    xdns_ib = xray["inbounds"][1]
    fm_udp = xdns_ib["streamSettings"]["finalmask"]["udp"]
    assert len(fm_udp) == 2
    assert fm_udp[0]["type"] == "xdns"
    assert fm_udp[1]["type"] == "mkcp-aes128gcm"
    assert fm_udp[1]["settings"]["password"] == "secret"


def test_build_xray_config_mkcp_password_in_xicmp():
    """With mkcp_password set, XICMP inbound includes mkcp-aes128gcm finalmask entry."""
    from src.rotation import _build_xray_config
    config = make_config_mock(
        xicmp_enabled=True, xicmp_id=42,
        mkcp_password="secret",
    )
    xray = _build_xray_config(config.vpn, "www.example.com")
    xicmp_ib = xray["inbounds"][1]
    fm_udp = xicmp_ib["streamSettings"]["finalmask"]["udp"]
    assert len(fm_udp) == 2
    assert fm_udp[0]["type"] == "xicmp"
    assert fm_udp[1]["type"] == "mkcp-aes128gcm"
    assert fm_udp[1]["settings"]["password"] == "secret"


def test_build_xray_config_fallback_shares_uuid():
    """Fallback inbounds share the same UUID as the primary inbound."""
    from src.rotation import _build_xray_config
    config = make_config_mock(
        xdns_enabled=True, xdns_domain="t.example.com",
        xicmp_enabled=True, xicmp_id=99,
    )
    xray = _build_xray_config(config.vpn, "www.example.com")
    primary_uuid = xray["inbounds"][0]["settings"]["clients"][0]["id"]
    for ib in xray["inbounds"][1:]:
        assert ib["settings"]["clients"][0]["id"] == primary_uuid


def test_build_xray_config_fallback_has_sniffing():
    """Fallback inbounds include sniffing settings (same as primary)."""
    from src.rotation import _build_xray_config
    config = make_config_mock(xdns_enabled=True, xdns_domain="t.example.com")
    xray = _build_xray_config(config.vpn, "www.example.com")
    xdns_ib = xray["inbounds"][1]
    assert xdns_ib["sniffing"]["enabled"] is True
    assert "http" in xdns_ib["sniffing"]["destOverride"]
    assert "tls" in xdns_ib["sniffing"]["destOverride"]


def test_build_xray_config_no_mkcp_password():
    """With empty mkcp_password, fallback finalmask has only the transport entry."""
    from src.rotation import _build_xray_config
    config = make_config_mock(
        xdns_enabled=True, xdns_domain="t.example.com",
        mkcp_password="",
    )
    xray = _build_xray_config(config.vpn, "www.example.com")
    xdns_ib = xray["inbounds"][1]
    fm_udp = xdns_ib["streamSettings"]["finalmask"]["udp"]
    assert len(fm_udp) == 1
    assert fm_udp[0]["type"] == "xdns"


@pytest.mark.asyncio
async def test_install_xray_sync_xdns_firewall():
    """_install_xray_sync with xdns_enabled runs 'ufw allow 53/udp'."""
    config = make_config_mock(xdns_enabled=True, xdns_domain="t.example.com")
    with patch("src.rotation.paramiko") as mock_paramiko:
        mock_ssh = MagicMock()
        mock_paramiko.SSHClient.return_value = mock_ssh
        mock_paramiko.AutoAddPolicy.return_value = MagicMock()
        # Make all SSH exec calls succeed
        mock_stdout = MagicMock()
        mock_stdout.channel.recv_exit_status.return_value = 0
        mock_stdout.read.return_value = b""
        mock_stderr = MagicMock()
        mock_stderr.read.return_value = b""
        mock_ssh.exec_command.return_value = (None, mock_stdout, mock_stderr)
        mock_sftp = MagicMock()
        mock_ssh.open_sftp.return_value = mock_sftp
        mock_sftp.open.return_value.__enter__ = MagicMock()
        mock_sftp.open.return_value.__exit__ = MagicMock()

        from src.rotation import _install_xray_sync
        _install_xray_sync("1.2.3.4", config, "www.example.com")

        # Check that "ufw allow 53/udp" was among the SSH commands
        ssh_commands = [call[0][0] for call in mock_ssh.exec_command.call_args_list]
        assert any("ufw allow 53/udp" in cmd for cmd in ssh_commands), \
            f"Expected 'ufw allow 53/udp' in commands: {ssh_commands}"


@pytest.mark.asyncio
async def test_install_xray_sync_xicmp_firewall_and_sysctl():
    """_install_xray_sync with xicmp_enabled runs iptables and sysctl commands."""
    config = make_config_mock(xicmp_enabled=True, xicmp_id=42)
    with patch("src.rotation.paramiko") as mock_paramiko:
        mock_ssh = MagicMock()
        mock_paramiko.SSHClient.return_value = mock_ssh
        mock_paramiko.AutoAddPolicy.return_value = MagicMock()
        mock_stdout = MagicMock()
        mock_stdout.channel.recv_exit_status.return_value = 0
        mock_stdout.read.return_value = b""
        mock_stderr = MagicMock()
        mock_stderr.read.return_value = b""
        mock_ssh.exec_command.return_value = (None, mock_stdout, mock_stderr)
        mock_sftp = MagicMock()
        mock_ssh.open_sftp.return_value = mock_sftp
        mock_sftp.open.return_value.__enter__ = MagicMock()
        mock_sftp.open.return_value.__exit__ = MagicMock()

        from src.rotation import _install_xray_sync
        _install_xray_sync("1.2.3.4", config, "www.example.com")

        ssh_commands = [call[0][0] for call in mock_ssh.exec_command.call_args_list]
        assert any("iptables -A INPUT -p icmp -j ACCEPT" in cmd for cmd in ssh_commands), \
            f"Expected iptables ICMP rule in commands: {ssh_commands}"
        assert any("sysctl -w net.ipv4.icmp_echo_ignore_all=1" in cmd for cmd in ssh_commands), \
            f"Expected sysctl command in commands: {ssh_commands}"
        assert any("99-xicmp.conf" in cmd for cmd in ssh_commands), \
            f"Expected sysctl persist in commands: {ssh_commands}"


@pytest.mark.asyncio
async def test_install_xray_sync_no_fallbacks_no_extra_commands():
    """With both fallbacks disabled, no 'ufw allow 53/udp' or iptables icmp commands are issued."""
    config = make_config_mock(xdns_enabled=False, xicmp_enabled=False)
    with patch("src.rotation.paramiko") as mock_paramiko:
        mock_ssh = MagicMock()
        mock_paramiko.SSHClient.return_value = mock_ssh
        mock_paramiko.AutoAddPolicy.return_value = MagicMock()
        mock_stdout = MagicMock()
        mock_stdout.channel.recv_exit_status.return_value = 0
        mock_stdout.read.return_value = b""
        mock_stderr = MagicMock()
        mock_stderr.read.return_value = b""
        mock_ssh.exec_command.return_value = (None, mock_stdout, mock_stderr)
        mock_sftp = MagicMock()
        mock_ssh.open_sftp.return_value = mock_sftp
        mock_sftp.open.return_value.__enter__ = MagicMock()
        mock_sftp.open.return_value.__exit__ = MagicMock()

        from src.rotation import _install_xray_sync
        _install_xray_sync("1.2.3.4", config, "www.example.com")

        ssh_commands = [call[0][0] for call in mock_ssh.exec_command.call_args_list]
        assert not any("ufw allow 53/udp" in cmd for cmd in ssh_commands), \
            f"Unexpected 'ufw allow 53/udp' in commands: {ssh_commands}"
        assert not any("iptables" in cmd and "icmp" in cmd for cmd in ssh_commands), \
            f"Unexpected iptables icmp rule in commands: {ssh_commands}"
        assert not any("99-xicmp.conf" in cmd for cmd in ssh_commands), \
            f"Unexpected sysctl persist in commands: {ssh_commands}"
