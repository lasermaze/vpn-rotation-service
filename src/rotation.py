from __future__ import annotations

import asyncio
import json
import logging
import random
import time
from datetime import datetime
from typing import Optional

import paramiko

from src.config import Config
from src.providers import get_adapter
from src.providers.base import ServerSpec
from src.state import RotationState

logger = logging.getLogger(__name__)


def _build_xray_config(vpn_config, sni: str) -> dict:
    """Build Xray VLESS+XHTTP+Reality config dict from VpnConfig fields.

    Returns a multi-inbound config when fallback transports (XDNS/XICMP) are enabled.
    The primary inbound is always XHTTP+Reality. Fallback inbounds use mKCP with
    finalmask for emergency tunneling when Reality-based transport is blocked.
    """
    sniffing = {
        "enabled": True,
        "destOverride": ["http", "tls"]
    }

    # Primary inbound: XHTTP+Reality
    primary_inbound = {
        "port": vpn_config.port,
        "protocol": "vless",
        "settings": {
            "clients": [
                {
                    "id": vpn_config.uuid
                }
            ],
            "decryption": "none",
            "mux": {
                "enabled": True,
                "padding": True
            }
        },
        "streamSettings": {
            "network": "xhttp",
            "security": "reality",
            "realitySettings": {
                "show": False,
                "dest": f"{sni}:443",
                "xver": 0,
                "serverNames": [sni],
                "privateKey": vpn_config.reality_private_key,
                "shortIds": [vpn_config.reality_short_id]
            },
            "xhttpSettings": {
                "mode": "auto"
            }
        },
        "sniffing": sniffing
    }

    inbounds = [primary_inbound]

    # XDNS fallback inbound: VLESS+mKCP over DNS tunneling (port 53)
    if vpn_config.xdns_enabled:
        xdns_udp = [
            {
                "type": "xdns",
                "settings": {
                    "domains": [vpn_config.xdns_domain]
                }
            }
        ]
        if vpn_config.mkcp_password:
            xdns_udp.append({
                "type": "mkcp-aes128gcm",
                "settings": {
                    "password": vpn_config.mkcp_password
                }
            })
        inbounds.append({
            "tag": "vless-xdns",
            "listen": "0.0.0.0",
            "port": 53,
            "protocol": "vless",
            "settings": {
                "clients": [{"id": vpn_config.uuid}],
                "decryption": "none"
            },
            "sniffing": sniffing,
            "streamSettings": {
                "network": "kcp",
                "kcpSettings": {
                    "mtu": 900,
                    "tti": 50,
                    "uplinkCapacity": 5,
                    "downlinkCapacity": 100,
                    "congestion": True
                },
                "finalmask": {
                    "udp": xdns_udp
                }
            }
        })

    # XICMP fallback inbound: VLESS+mKCP over ICMP tunneling
    if vpn_config.xicmp_enabled:
        xicmp_udp = [
            {
                "type": "xicmp",
                "settings": {
                    "id": vpn_config.xicmp_id
                }
            }
        ]
        if vpn_config.mkcp_password:
            xicmp_udp.append({
                "type": "mkcp-aes128gcm",
                "settings": {
                    "password": vpn_config.mkcp_password
                }
            })
        inbounds.append({
            "tag": "vless-xicmp",
            "listen": "0.0.0.0",
            "port": 1,
            "protocol": "vless",
            "settings": {
                "clients": [{"id": vpn_config.uuid}],
                "decryption": "none"
            },
            "sniffing": sniffing,
            "streamSettings": {
                "network": "kcp",
                "kcpSettings": {
                    "mtu": 1350,
                    "tti": 50,
                    "uplinkCapacity": 5,
                    "downlinkCapacity": 100,
                    "congestion": True
                },
                "finalmask": {
                    "udp": xicmp_udp
                }
            }
        })

    return {
        "log": {
            "loglevel": "info"
        },
        "inbounds": inbounds,
        "outbounds": [
            {
                "protocol": "freedom",
                "tag": "direct",
                "settings": {
                    "fragment": {
                        "packets": "tlshello",
                        "length": "100-200",
                        "interval": "10-20"
                    }
                }
            },
            {
                "protocol": "blackhole",
                "tag": "block"
            }
        ],
        "routing": {
            "rules": [
                {
                    "ip": ["geoip:private"],
                    "outboundTag": "block"
                }
            ]
        }
    }


def _install_xray_sync(ip: str, config: Config, chosen_sni: str) -> None:
    """
    SSH into the server and install + configure Xray.

    Retries SSH connection up to 12 times with 10s sleep (newly provisioned
    servers take 30-60s before SSH becomes available).

    This is a blocking function; call via asyncio.to_thread from async code.
    """
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    # Retry SSH connection — new servers need time for SSH daemon to start
    connected = False
    for attempt in range(1, 13):
        try:
            logger.info("SSH connect attempt %d/12 to %s ...", attempt, ip)
            ssh.connect(
                hostname=ip,
                username="root",
                timeout=10,
                auth_timeout=10,
                banner_timeout=10,
            )
            connected = True
            logger.info("SSH connected to %s on attempt %d", ip, attempt)
            break
        except Exception as exc:
            logger.warning("SSH attempt %d failed: %s", attempt, exc)
            if attempt < 12:
                time.sleep(10)

    if not connected:
        raise RuntimeError(f"Could not SSH into {ip} after 12 attempts")

    try:
        # Step 1: Install prerequisites
        logger.info("[%s] Installing curl and unzip ...", ip)
        _ssh_exec(ssh, "apt-get update -qq && apt-get install -y -qq curl unzip")

        # Step 2: Install Xray via official install script (pinned version)
        logger.info("[%s] Installing Xray %s ...", ip, config.vpn.xray_min_version)
        _ssh_exec(
            ssh,
            f'bash -c "$(curl -sL https://github.com/XTLS/Xray-install/raw/main/install-release.sh)" @ install --version {config.vpn.xray_min_version}'
        )

        # Step 3: Write Xray config via SFTP
        logger.info("[%s] Writing Xray config ...", ip)
        xray_config = _build_xray_config(config.vpn, chosen_sni)
        config_json = json.dumps(xray_config, indent=2)

        sftp = ssh.open_sftp()
        try:
            # Ensure directory exists
            try:
                sftp.mkdir("/usr/local/etc/xray")
            except IOError:
                pass  # Directory already exists
            with sftp.open("/usr/local/etc/xray/config.json", "w") as remote_file:
                remote_file.write(config_json)
        finally:
            sftp.close()

        # Step 4: Open VPN port in firewall and enable Xray
        logger.info("[%s] Opening port %d in firewall ...", ip, config.vpn.port)
        _ssh_exec(ssh, f"ufw allow {config.vpn.port}/tcp && ufw --force enable")

        # Step 4b: Fallback transport firewall/sysctl rules
        if config.vpn.xdns_enabled:
            logger.info("[%s] Opening UDP/53 for XDNS fallback ...", ip)
            _ssh_exec(ssh, "ufw allow 53/udp")

        if config.vpn.xicmp_enabled:
            logger.info("[%s] Configuring ICMP rules for XICMP fallback ...", ip)
            _ssh_exec(ssh, "iptables -A INPUT -p icmp -j ACCEPT")
            _ssh_exec(ssh, "sysctl -w net.ipv4.icmp_echo_ignore_all=1")
            _ssh_exec(
                ssh,
                'echo "net.ipv4.icmp_echo_ignore_all = 1" > /etc/sysctl.d/99-xicmp.conf'
            )

        # Step 5: Enable and restart Xray
        logger.info("[%s] Enabling and restarting Xray service ...", ip)
        _ssh_exec(ssh, "systemctl enable xray && systemctl restart xray")

        logger.info("[%s] Xray installation complete.", ip)
    finally:
        ssh.close()


def _ssh_exec(ssh: paramiko.SSHClient, command: str) -> str:
    """Execute a command via SSH, raise RuntimeError on non-zero exit."""
    _, stdout, stderr = ssh.exec_command(command, timeout=120)
    exit_status = stdout.channel.recv_exit_status()
    out = stdout.read().decode(errors="replace")
    err = stderr.read().decode(errors="replace")
    if exit_status != 0:
        raise RuntimeError(
            f"SSH command failed (exit {exit_status}): {command!r}\nstderr: {err}"
        )
    return out


async def _verify_vless(ip: str, port: int) -> None:
    """
    Verify VLESS port is accepting connections.

    Retries up to 6 times with 10s sleep (Xray may take a few seconds to start).
    Raises RuntimeError if port is still unreachable after all retries.
    """
    for attempt in range(1, 7):
        try:
            logger.info(
                "VLESS verify attempt %d/6: connecting to %s:%d ...", attempt, ip, port
            )
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(ip, port), timeout=10
            )
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass
            logger.info("VLESS port %d reachable on %s", port, ip)
            return
        except Exception as exc:
            logger.warning("VLESS verify attempt %d failed: %s", attempt, exc)
            if attempt < 6:
                await asyncio.sleep(10)

    raise RuntimeError(
        f"VLESS port {port} not reachable on {ip} after 60s"
    )


async def rotate(
    config: Config, state: Optional[RotationState], warnings: Optional[list] = None
) -> RotationState:
    """
    Full destroy-provision-install-verify rotation cycle.

    Steps:
      1. Determine next rotation queue slot (PRV-06)
      2. Build the provider adapter for that slot
      3. Destroy the current server (PRV-01)
      4. Provision a new server at the next slot (PRV-02)
      5. Install Xray via SSH using config VPN secrets (PRV-03)
      6. Verify VLESS port is reachable (PRV-04)
      7. Return new RotationState (caller saves it via save_state)

    State is NOT saved inside rotate() — the caller saves it. This keeps
    rotate() pure and testable.

    Args:
        config: Loaded and validated Config object.
        state: Current rotation state, or None on first rotation.

    Returns:
        New RotationState reflecting the freshly provisioned server.

    Raises:
        ValueError: Unknown provider in rotation queue.
        RuntimeError: SSH failure or VLESS port unreachable.
        TimeoutError: Server provisioning or deletion timed out.
    """
    # Step 1 — Try each slot in the queue starting from the next one
    queue = config.rotation_queue
    start_index = 0 if state is None else (state.queue_index + 1) % len(queue)

    new_server = None
    chosen_index = None
    chosen_provider = None
    last_exc = None

    for offset in range(len(queue)):
        try_index = (start_index + offset) % len(queue)
        slot = queue[try_index]
        provider_name, location_id = slot.split(":", 1)

        provider_config = config.providers.get(provider_name)
        if provider_config is None:
            logger.warning("Slot [%d] %s: unknown provider, skipping.", try_index, slot)
            continue

        matching_locations = [loc for loc in provider_config.locations if loc.id == location_id]
        if not matching_locations:
            logger.warning("Slot [%d] %s: location not in config, skipping.", try_index, slot)
            continue

        location_config = matching_locations[0]
        server_name = f"vpn-{location_id}-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        spec = ServerSpec(
            location_id=location_id,
            server_type=location_config.server_type,
            image=provider_config.image,
            ssh_key_name=provider_config.ssh_key_name,
            name=server_name,
        )

        adapter = get_adapter(provider_name, config.providers[provider_name].api_key)
        logger.info("Trying slot [%d] = %s ...", try_index, slot)
        try:
            new_server = await asyncio.to_thread(adapter.create_server, spec)
            chosen_index = try_index
            chosen_provider = provider_name
            logger.info("Server provisioned: id=%s ip=%s", new_server.server_id, new_server.public_ip)
            break
        except Exception as exc:
            msg = f"Slot [{try_index}] {slot} failed: {exc}"
            logger.warning("%s — trying next.", msg)
            if warnings is not None:
                warnings.append(msg)
            last_exc = exc

    if new_server is None:
        raise RuntimeError(f"All {len(queue)} slots in rotation_queue failed. Last error: {last_exc}")

    try:
        # Pick a random SNI from the pool for this rotation
        chosen_sni = random.choice(config.vpn.reality_sni)
        logger.info("Selected SNI: %s (from pool of %d)", chosen_sni, len(config.vpn.reality_sni))

        # Step 4 — Install Xray via SSH (PRV-03)
        logger.info("Installing Xray on %s ...", new_server.public_ip)
        await asyncio.to_thread(_install_xray_sync, new_server.public_ip, config, chosen_sni)
        logger.info("Xray installed on %s.", new_server.public_ip)

        # Step 5 — Verify VLESS reachable (PRV-04)
        logger.info(
            "Verifying VLESS port %d on %s ...", config.vpn.port, new_server.public_ip
        )
        await _verify_vless(ip=new_server.public_ip, port=config.vpn.port)
        logger.info("VLESS verified on %s:%d", new_server.public_ip, config.vpn.port)
    except Exception:
        logger.warning(
            "Setup failed on %s (id=%s) — destroying it to avoid orphan.",
            new_server.public_ip, new_server.server_id,
        )
        try:
            await asyncio.to_thread(adapter.destroy_server, new_server.server_id)
            logger.info("Orphan server %s destroyed.", new_server.server_id)
        except Exception as destroy_exc:
            logger.warning("Could not destroy orphan server %s: %s", new_server.server_id, destroy_exc)
        raise

    # Step 6 — Destroy old server (PRV-01) — only after new one is confirmed working
    if state is not None and state.current_server_id:
        logger.info(
            "Destroying old server %s on %s ...",
            state.current_server_id, state.current_provider,
        )
        try:
            old_provider_cfg = config.providers.get(state.current_provider)
            if old_provider_cfg is None:
                raise ValueError(f"Provider {state.current_provider!r} not in config — cannot destroy old server")
            destroy_adapter = get_adapter(state.current_provider, old_provider_cfg.api_key)
            await asyncio.to_thread(destroy_adapter.destroy_server, state.current_server_id)
            logger.info("Old server %s destroyed.", state.current_server_id)
        except Exception as exc:
            msg = f"Could not destroy old server {state.current_server_id} ({state.current_provider}): {exc}"
            logger.warning(msg)
            if warnings is not None:
                warnings.append(msg)

    # Step 7 — Build and return new RotationState
    new_state = RotationState(
        queue_index=chosen_index,
        current_server_id=new_server.server_id,
        current_provider=chosen_provider,
        current_location=location_id,
        current_ip=new_server.public_ip,
        current_sni=chosen_sni,
    )
    return new_state
