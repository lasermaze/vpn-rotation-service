#!/usr/bin/env python3
"""VPN Rotation Service — interactive installer.

Stages 1-6:
  1. Prerequisites check (Python version, SSH key, pip deps)
  2. (Welcome is in main)
  3. Providers (API key, locations, SSH key auto-registration)
  4. VPN Secrets (Reality keypair generate or derive)
  5. Cloudflare DNS credentials
  6. Telegram bot credentials

Stage 7-8 (Plan 02):
  - Deploy control server
  - First VPN rotation / VLESS URI delivery
"""

from __future__ import annotations

import asyncio
import base64
import datetime
import os
import pathlib
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from itertools import zip_longest

import paramiko
import yaml
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey

from src.config import Config  # for validation before writing
from src.providers import get_adapter
from src.providers.base import ServerSpec


# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------

def section(title: str) -> None:
    """Print a bold section header."""
    print(f"\n\033[1m{'=' * 60}\033[0m")
    print(f"\033[1m  {title}\033[0m")
    print(f"\033[1m{'=' * 60}\033[0m\n")


def prompt(msg: str, default: str | None = None, secret: bool = False) -> str:
    """Prompt user for input.

    If secret=True still uses input() — no getpass dependency needed.
    If default is provided and user presses Enter, the default is returned.
    """
    suffix = f" [{default}]" if default is not None else ""
    value = input(f"  {msg}{suffix}: ").strip()
    if not value and default is not None:
        return default
    return value


def confirm(msg: str) -> bool:
    """Yes/no prompt. Returns True for y/yes (case-insensitive)."""
    ans = input(f"  {msg} [y/N]: ").strip().lower()
    return ans in ("y", "yes")


# ---------------------------------------------------------------------------
# Stage 1 — Prerequisites
# ---------------------------------------------------------------------------

def stage_prerequisites() -> dict:
    """Check Python version, SSH key, and pip deps.

    Returns:
        dict with keys:
            ssh_pub_key_path  (pathlib.Path)
            ssh_pub_key_text  (str)
    """
    section("Prerequisites")

    # 1. Python version
    if sys.version_info < (3, 9):
        print(
            f"\033[31m  ERROR: Python 3.9+ required, got {sys.version}.\033[0m"
        )
        sys.exit(1)
    print(f"  \033[32mPython {sys.version_info.major}.{sys.version_info.minor} OK\033[0m")

    # 2. SSH key
    candidates = [
        pathlib.Path.home() / ".ssh" / "id_ed25519",
        pathlib.Path.home() / ".ssh" / "id_rsa",
    ]
    ssh_priv_path = None
    ssh_pub_path = None
    for candidate in candidates:
        pub = candidate.with_suffix(".pub") if candidate.suffix != ".pub" else candidate
        # Also check the .pub directly
        pub_candidate = pathlib.Path(str(candidate) + ".pub")
        if candidate.exists() and pub_candidate.exists():
            ssh_priv_path = candidate
            ssh_pub_path = pub_candidate
            break
        elif pub_candidate.exists():
            ssh_pub_path = pub_candidate
            break

    if ssh_pub_path is None:
        print("  No SSH key found (~/.ssh/id_ed25519 or ~/.ssh/id_rsa).")
        if confirm("Generate a new ed25519 SSH key?"):
            ssh_priv_path = pathlib.Path.home() / ".ssh" / "id_ed25519"
            ssh_pub_path = pathlib.Path(str(ssh_priv_path) + ".pub")
            subprocess.run(
                ["ssh-keygen", "-t", "ed25519", "-f", str(ssh_priv_path), "-N", ""],
                check=True,
            )
            print(f"  \033[32mSSH key generated: {ssh_pub_path}\033[0m")
        else:
            print("  \033[31mSSH key required — aborting.\033[0m")
            sys.exit(1)
    else:
        print(f"  \033[32mSSH key found: {ssh_pub_path}\033[0m")

    ssh_pub_key_text = ssh_pub_path.read_text().strip()

    # 3. Python deps — check hcloud import
    try:
        import hcloud  # noqa: F401
        print("  \033[32mPython deps OK\033[0m")
    except ImportError:
        print("  Python deps missing — installing via pip install -e .")
        subprocess.run([sys.executable, "-m", "pip", "install", "-e", "."], check=True)
        print("  \033[32mDeps installed.\033[0m")

    return {
        "ssh_pub_key_path": ssh_pub_path,
        "ssh_pub_key_text": ssh_pub_key_text,
    }


# ---------------------------------------------------------------------------
# Stage 2 — Providers
# ---------------------------------------------------------------------------

def stage_providers(prereqs: dict) -> dict:
    """Collect provider configurations with SSH key auto-registration.

    Returns:
        {"providers": {name: cfg_dict, ...}}
    """
    section("Providers")
    print("  Known providers: hetzner, vultr.")
    print("  You can also enter a custom name (SSH key auto-registration will be skipped).\n")

    num_providers_str = prompt("How many providers do you want to configure?", default="1")
    num_providers = int(num_providers_str)

    providers: dict = {}

    for i in range(num_providers):
        print(f"\n  --- Provider {i + 1} of {num_providers} ---")
        provider_name = prompt("Provider name (e.g. hetzner, vultr)").lower().strip()

        api_key = prompt(f"API key for {provider_name}", secret=True)

        # Default image per provider
        if provider_name == "hetzner":
            default_image = "ubuntu-24.04"
        elif provider_name == "vultr":
            default_image = "2284"
        else:
            default_image = None

        if default_image is not None:
            image = prompt("Server image", default=default_image)
        else:
            image = prompt("Server image (e.g. ubuntu-24.04)")

        # Fetch locations via adapter
        locations = None
        try:
            adapter = get_adapter(provider_name, api_key)
            locs = adapter.list_locations()
            if locs:
                locations = [{"id": l.id, "name": l.name, "server_type": l.server_type} for l in locs]
                print(f"  Found {len(locations)} available locations: {[l['id'] for l in locations]}")
        except ValueError:
            pass  # Unknown provider — fall through to manual entry
        except Exception as exc:
            print(f"  WARNING: Could not fetch locations from {provider_name}: {exc}")

        if not locations:
            print("  Could not auto-fetch locations — entering manually.")
            num_locs_str = prompt("How many locations?", default="1")
            num_locs = int(num_locs_str)
            locations = []
            for j in range(num_locs):
                print(f"\n    --- Location {j + 1} of {num_locs} ---")
                loc_id = prompt("    Location ID (e.g. hel1, ams)")
                loc_name = prompt("    Location name (e.g. Helsinki)")
                loc_server_type = prompt("    Server type (e.g. cx23, vc2-1c-1gb)")
                locations.append({"id": loc_id, "name": loc_name, "server_type": loc_server_type})

        # Register SSH key via adapter
        print(f"\n  Registering SSH key with {provider_name}...")
        try:
            adapter = get_adapter(provider_name, api_key)
            default_name = os.environ.get("USER", "installer") + "@local"
            key_name = prompt(f"Name for this SSH key in {provider_name}", default=default_name)
            ssh_key_ref = adapter.register_ssh_key(key_name, prereqs["ssh_pub_key_text"])
            print(f"  \033[32mSSH key registered: {ssh_key_ref}\033[0m")
        except ValueError:
            print(f"  Unknown provider {provider_name!r} — cannot auto-register SSH key.")
            ssh_key_ref = prompt("Enter ssh_key_name manually")
        except Exception as exc:
            print(f"  SSH key registration failed: {exc}")
            ssh_key_ref = prompt("Enter ssh_key_name manually")

        providers[provider_name] = {
            "enabled": True,
            "api_key": api_key,
            "locations": locations,
            "image": image,
            "ssh_key_name": ssh_key_ref,
        }

    return {"providers": providers}


# ---------------------------------------------------------------------------
# Reality keypair helpers
# ---------------------------------------------------------------------------

def _generate_reality_keypair() -> tuple[str, str]:
    """Generate a new X25519 keypair for Reality.

    Returns:
        (private_key_b64url, public_key_b64url) — base64url, no padding, 32 bytes each (43 chars).
    """
    private_key = X25519PrivateKey.generate()
    raw_priv = private_key.private_bytes_raw()
    raw_pub = private_key.public_key().public_bytes_raw()
    priv_str = base64.urlsafe_b64encode(raw_priv).rstrip(b"=").decode()
    pub_str = base64.urlsafe_b64encode(raw_pub).rstrip(b"=").decode()
    return priv_str, pub_str


def _derive_public_key(private_key_b64url: str) -> str:
    """Derive X25519 public key from a base64url private key (no-padding).

    Returns:
        public_key_b64url (no padding, 43 chars for 32-byte key)
    """
    padded = private_key_b64url + "=" * (4 - len(private_key_b64url) % 4 % 4)
    raw_private = base64.urlsafe_b64decode(padded)
    private_key = X25519PrivateKey.from_private_bytes(raw_private)
    raw_public = private_key.public_key().public_bytes_raw()
    return base64.urlsafe_b64encode(raw_public).rstrip(b"=").decode()


# ---------------------------------------------------------------------------
# Stage 3 — VPN Secrets
# ---------------------------------------------------------------------------

def stage_vpn_secrets() -> dict:
    """Collect or generate VPN secrets (Reality keypair, UUID, etc).

    Returns:
        {"vpn": {uuid, reality_private_key, reality_public_key,
                 reality_short_id, reality_sni, domain, port}}
    """
    section("VPN Secrets")
    print("  The Reality protocol requires an X25519 keypair. The private key stays on")
    print("  your server; the public key goes into client connection strings.")
    print("  You can generate a fresh keypair or paste an existing private key.\n")

    if confirm("Generate new keypair automatically? (recommended)"):
        priv, pub = _generate_reality_keypair()
        print(f"  \033[32mGenerated new keypair.\033[0m")
        print(f"    private: {priv}")
        print(f"    public:  {pub}")
    else:
        priv = prompt("Paste existing Reality private key (base64url, no padding)")
        pub = _derive_public_key(priv)
        print(f"  \033[32mDerived public key: {pub}\033[0m")

    # UUID
    generated_uuid = str(uuid.uuid4())
    print(f"\n  Generated UUID: {generated_uuid}")
    vpn_uuid = prompt("VLESS UUID (press Enter to use generated)", default=generated_uuid)

    # Short ID
    generated_short_id = secrets.token_hex(8)
    print(f"  Generated short_id: {generated_short_id}")
    short_id = prompt("Reality short_id (hex, 16 chars)", default=generated_short_id)

    # SNI
    sni = prompt("Reality SNI (domain for TLS handshake)", default="www.microsoft.com")

    # Domain
    domain = prompt("Your domain (e.g. your-domain.com)")

    # Port
    port_str = prompt("Port", default="443")

    return {
        "vpn": {
            "uuid": vpn_uuid,
            "reality_private_key": priv,
            "reality_public_key": pub,
            "reality_short_id": short_id,
            "reality_sni": sni,
            "domain": domain,
            "port": int(port_str),
        }
    }


# ---------------------------------------------------------------------------
# Stage 4 — Cloudflare
# ---------------------------------------------------------------------------

def stage_cloudflare() -> dict:
    """Collect Cloudflare DNS credentials.

    Returns:
        {"cloudflare": {api_key, zone_id, record_name}}
    """
    section("Cloudflare DNS")
    print("  You must already own the domain and have a Cloudflare account managing it.")
    print("  Create an API token at: https://dash.cloudflare.com/profile/api-tokens")
    print("  Required permission: Zone > DNS > Edit\n")

    api_key = prompt("Cloudflare API token", secret=True)
    zone_id = prompt("Cloudflare Zone ID (from the domain overview page)")
    record_name = prompt("DNS record name (usually your domain, e.g. your-domain.com)")

    return {
        "cloudflare": {
            "api_key": api_key,
            "zone_id": zone_id,
            "record_name": record_name,
        }
    }


# ---------------------------------------------------------------------------
# Stage 5 — Telegram
# ---------------------------------------------------------------------------

def stage_telegram() -> dict:
    """Collect Telegram bot credentials.

    Returns:
        {"telegram": {bot_token, admin_user_id, allowed_user_ids}}
    """
    section("Telegram Bot")
    print("  Create a bot via @BotFather on Telegram if you haven't already.")
    print("  Send /newbot to @BotFather and copy the token it gives you.\n")

    bot_token = prompt("Bot token (from @BotFather)", secret=True)

    print("\n  Your Telegram user ID — message @userinfobot to find it.")
    admin_user_id_str = prompt("Admin user ID")
    admin_user_id = int(admin_user_id_str)

    print("  admin_user_id is automatically added to the allowed list.")
    extra_ids_str = prompt(
        "Additional allowed user IDs (comma-separated, or leave blank)", default=""
    )

    allowed_user_ids: list[int] = [admin_user_id]
    if extra_ids_str.strip():
        for raw in extra_ids_str.split(","):
            raw = raw.strip()
            if raw:
                allowed_user_ids.append(int(raw))

    return {
        "telegram": {
            "bot_token": bot_token,
            "admin_user_id": admin_user_id,
            "allowed_user_ids": allowed_user_ids,
        }
    }


# ---------------------------------------------------------------------------
# Rotation queue builder
# ---------------------------------------------------------------------------

def _build_rotation_queue(providers: dict) -> list[str]:
    """Build an interleaved rotation queue from all providers/locations.

    Example: hetzner:[h1, h2], vultr:[v1] → [h1, v1, h2]
    """
    columns = [
        [f"{pname}:{loc['id']}" for loc in pcfg["locations"]]
        for pname, pcfg in providers.items()
    ]
    result = []
    for row in zip_longest(*columns):
        result.extend(slot for slot in row if slot is not None)
    return result


# ---------------------------------------------------------------------------
# Stage 6 — Review and write config.yaml
# ---------------------------------------------------------------------------

def _redacted_config(config_data: dict) -> dict:
    """Return a copy of config_data with sensitive fields replaced by '***'."""
    import copy

    redacted = copy.deepcopy(config_data)

    # Providers: redact api_key
    for _pname, pcfg in redacted.get("providers", {}).items():
        if "api_key" in pcfg:
            pcfg["api_key"] = "***"

    # VPN: redact private key only (public key is safe to show)
    if "vpn" in redacted:
        if "reality_private_key" in redacted["vpn"]:
            redacted["vpn"]["reality_private_key"] = "***"

    # Cloudflare: redact api_key
    if "cloudflare" in redacted:
        if "api_key" in redacted["cloudflare"]:
            redacted["cloudflare"]["api_key"] = "***"

    # Telegram: redact bot_token
    if "telegram" in redacted:
        if "bot_token" in redacted["telegram"]:
            redacted["telegram"]["bot_token"] = "***"

    return redacted


def write_config_yaml(config_data: dict, path: str = "config.yaml") -> None:
    """Write config.yaml atomically using a temp file + rename."""
    target = pathlib.Path(path)
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", dir=target.parent, delete=False
    ) as tmp:
        yaml.dump(config_data, tmp, default_flow_style=False, allow_unicode=True)
        tmp_path = tmp.name
    shutil.move(tmp_path, str(target))
    print(f"  \033[32mconfig.yaml written to {target.resolve()}\033[0m")


def stage_review_and_write(config_data: dict) -> None:
    """Show a redacted summary, validate, and write config.yaml after user confirms."""
    section("Review Configuration")

    # Show redacted summary
    redacted = _redacted_config(config_data)
    print("  Configuration preview (sensitive values hidden):\n")
    print(yaml.dump(redacted, default_flow_style=False, allow_unicode=True))

    # Human-readable summary
    providers = config_data.get("providers", {})
    total_locations = sum(len(pcfg.get("locations", [])) for pcfg in providers.values())
    rotation_queue = config_data.get("rotation_queue", [])

    print(f"  Providers    : {len(providers)} ({', '.join(providers.keys())})")
    print(f"  Locations    : {total_locations} total")
    print(f"  Rotation queue: {rotation_queue}\n")

    # Validate
    try:
        Config.model_validate(config_data)
        print("  \033[32mConfig validation passed.\033[0m\n")
    except Exception as exc:
        print(f"  \033[31mConfig validation FAILED: {exc}\033[0m\n")
        if not confirm("Write anyway?"):
            sys.exit(1)

    # Confirm write
    if not confirm("Write config.yaml?"):
        print("  Aborting — config.yaml not written.")
        sys.exit(0)

    # Warn if overwriting
    target = pathlib.Path("config.yaml")
    if target.exists():
        if not confirm("config.yaml already exists. Overwrite?"):
            print("  Aborting — config.yaml not overwritten.")
            sys.exit(0)

    write_config_yaml(config_data)


# ---------------------------------------------------------------------------
# Stage 7 — Deploy Control Server
# ---------------------------------------------------------------------------

_SYSTEMD_UNIT = """\
[Unit]
Description=VPN Rotation Bot
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/vpn-rotation
ExecStart=/opt/vpn-rotation/venv/bin/python -m src.main
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
"""


def _sftp_put_dir(sftp, local_dir: pathlib.Path, remote_dir: str) -> None:
    """Recursively copy a local directory to a remote path via SFTP."""
    try:
        sftp.mkdir(remote_dir)
    except IOError:
        pass  # Already exists
    for item in sorted(local_dir.iterdir()):
        remote_path = remote_dir + "/" + item.name
        if item.is_dir():
            _sftp_put_dir(sftp, item, remote_path)
        else:
            sftp.put(str(item), remote_path)


def _ssh_exec(ssh: paramiko.SSHClient, command: str) -> str:
    """Execute SSH command, raise RuntimeError on non-zero exit."""
    _, stdout, stderr = ssh.exec_command(command, timeout=120)
    exit_status = stdout.channel.recv_exit_status()
    out = stdout.read().decode(errors="replace")
    err = stderr.read().decode(errors="replace")
    if exit_status != 0:
        raise RuntimeError(
            f"SSH command failed (exit {exit_status}): {command!r}\nstderr: {err}"
        )
    return out


def _deploy_via_ssh(ip: str, project_root: pathlib.Path) -> None:
    """Deploy project files to control server via SSH/SFTP and start the systemd service."""
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    print(f"  Waiting for SSH on {ip} (up to 120s)...")
    connected = False
    for attempt in range(1, 13):
        try:
            ssh.connect(hostname=ip, username="root", timeout=10,
                        auth_timeout=10, banner_timeout=10)
            connected = True
            break
        except Exception as exc:
            print(f"  SSH attempt {attempt}/12 failed: {exc}")
            if attempt < 12:
                time.sleep(10)

    if not connected:
        raise RuntimeError(f"Cannot SSH to control server at {ip} after 12 attempts")

    try:
        print("  Installing Python and venv...")
        _ssh_exec(ssh, "apt-get update -qq && apt-get install -y -qq python3 python3-pip python3-venv")
        _ssh_exec(ssh, "mkdir -p /opt/vpn-rotation")

        # SFTP: copy whitelisted files only (NOT .git or whole project)
        print("  Uploading project files via SFTP...")
        sftp = ssh.open_sftp()
        _sftp_put_dir(sftp, project_root / "src", "/opt/vpn-rotation/src")
        sftp.put(str(project_root / "config.yaml"), "/opt/vpn-rotation/config.yaml")
        sftp.put(str(project_root / "pyproject.toml"), "/opt/vpn-rotation/pyproject.toml")
        # Upload SSH private key so the bot can SSH into provisioned VPN servers
        ssh_priv = pathlib.Path.home() / ".ssh" / "id_ed25519"
        if ssh_priv.exists():
            _ssh_exec(ssh, "mkdir -p /root/.ssh && chmod 700 /root/.ssh")
            sftp.put(str(ssh_priv), "/root/.ssh/id_ed25519")
            _ssh_exec(ssh, "chmod 600 /root/.ssh/id_ed25519")
        sftp.close()

        # Create venv and install project
        print("  Creating venv and installing dependencies...")
        _ssh_exec(ssh, "python3 -m venv /opt/vpn-rotation/venv")
        _ssh_exec(ssh, "/opt/vpn-rotation/venv/bin/pip install -q --upgrade pip setuptools")
        _ssh_exec(ssh, "/opt/vpn-rotation/venv/bin/pip install -q python-telegram-bot pyyaml hcloud cloudflare paramiko pydantic vultr-python")

        # Write systemd unit via SFTP
        print("  Writing systemd service unit...")
        sftp = ssh.open_sftp()
        with sftp.open("/etc/systemd/system/vpn-rotation.service", "w") as f:
            f.write(_SYSTEMD_UNIT)
        sftp.close()

        # Enable and start service
        print("  Enabling and starting vpn-rotation service...")
        _ssh_exec(ssh, "systemctl daemon-reload && systemctl enable vpn-rotation && systemctl start vpn-rotation")
        print(f"  Control server deployed at {ip}. Service running.")
    finally:
        ssh.close()


def stage_deploy_control_server(config_data: dict) -> str:
    """Provision control server at first provider/location. Returns control server IP."""
    section("Deploy Control Server")

    providers = config_data["providers"]
    first_provider_name = next(iter(providers))
    first_provider_cfg = providers[first_provider_name]
    ssh_key_name = first_provider_cfg["ssh_key_name"]

    print(f"  Provisioning control server at {first_provider_name}:{first_provider_cfg['locations'][0]['id']}")
    print(f"  This will incur cloud costs. The control server runs the Telegram bot continuously.")
    if not confirm("Provision control server now?"):
        print("  Skipping control server deployment.")
        return ""

    try:
        adapter = get_adapter(first_provider_name, first_provider_cfg["api_key"])
        name = f"vpn-control-{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        ip = None
        for loc in first_provider_cfg["locations"]:
            spec = ServerSpec(
                location_id=loc["id"],
                server_type=loc["server_type"],
                image=first_provider_cfg["image"],
                ssh_key_name=ssh_key_name,
                name=name,
            )
            try:
                print(f"  Trying location {loc['id']}...")
                server = adapter.create_server(spec)
                ip = server.public_ip
                print(f"  Control server provisioned: {ip}")
                break
            except Exception as exc:
                print(f"  Location {loc['id']} unavailable: {exc}")
        if ip is None:
            raise RuntimeError("All locations failed for control server provisioning")
    except Exception as exc:
        print(f"  ERROR provisioning control server: {exc}")
        if not confirm("Continue anyway (skip control server)?"):
            sys.exit(1)
        return ""

    project_root = pathlib.Path(__file__).parent
    try:
        _deploy_via_ssh(ip, project_root)
    except Exception as exc:
        print(f"  ERROR deploying to control server: {exc}")
        print("  You can retry manually: see DEPLOY.md for instructions.")
        if not confirm("Continue to first VPN rotation anyway?"):
            sys.exit(1)

    return ip


# ---------------------------------------------------------------------------
# Stage 8 — First VPN Rotation
# ---------------------------------------------------------------------------

async def _run_first_rotation(config_path: str) -> tuple:
    """Provision first VPN server. Returns (vless_uri, new_ip)."""
    from src.config import load_config
    from src.rotation import rotate
    from src.state import save_state
    from src.vless import build_vless_uri
    from src.dns import update_dns

    config = load_config(config_path)
    print("  Provisioning first VPN server (this takes 2-5 minutes)...")
    new_state = await rotate(config, None)  # state=None → first slot in queue
    save_state(new_state, config.state_file)
    print(f"  VPN server provisioned: {new_state.current_ip}")

    print("  Updating DNS...")
    update_dns(config.cloudflare, new_state.current_ip)
    print(f"  DNS updated: {config.cloudflare.record_name} → {new_state.current_ip}")

    uri = build_vless_uri(config.vpn)
    return uri, new_state.current_ip


def stage_first_rotation(config_path: str) -> tuple:
    """Run first VPN rotation inline. Returns (vless_uri, vpn_ip)."""
    section("First VPN Rotation")

    # Guard: asyncio.run() must not be called inside a running event loop
    try:
        asyncio.get_running_loop()
        print("  WARNING: Running inside an existing event loop. Use 'python install.py' directly.")
        return "", ""
    except RuntimeError:
        pass  # No running loop — safe to call asyncio.run()

    print("  This will provision your first VPN server and generate your VLESS connection.")
    print("  Estimated time: 3-6 minutes.")
    if not confirm("Provision first VPN server now?"):
        print("  Skipping. You can trigger rotation later via the Telegram bot (/rotate).")
        return "", ""

    try:
        vless_uri, vpn_ip = asyncio.run(_run_first_rotation(config_path))
        return vless_uri, vpn_ip
    except Exception as exc:
        print(f"  ERROR during first rotation: {exc}")
        print("  You can trigger rotation later via the Telegram bot: send /rotate as admin.")
        return "", ""


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="VPN Rotation Service — Installer")
    parser.add_argument(
        "--skip-config",
        action="store_true",
        help="Skip credential collection and config.yaml writing; use existing config.yaml",
    )
    args = parser.parse_args()

    config_path = str(pathlib.Path(__file__).parent / "config.yaml")

    section("VPN Rotation Service — Installation")

    if args.skip_config:
        if not pathlib.Path(config_path).exists():
            print("\033[31m  ERROR: --skip-config requires an existing config.yaml\033[0m")
            sys.exit(1)
        print("  Skipping configuration — using existing config.yaml")
        print()
        stage_prerequisites()
        import yaml as _yaml
        with open(config_path) as _f:
            config_data = _yaml.safe_load(_f)
    else:
        print("This script will guide you through setting up your VPN rotation service.")
        print("It will: check prerequisites, collect credentials, write config.yaml,")
        print("deploy the control server, and provision your first VPN instance.")
        print()

        prereqs = stage_prerequisites()
        provider_data = stage_providers(prereqs)
        vpn_data = stage_vpn_secrets()
        cf_data = stage_cloudflare()
        tg_data = stage_telegram()

        rotation_queue = _build_rotation_queue(provider_data["providers"])

        config_data = {
            **provider_data,
            "rotation_queue": rotation_queue,
            **vpn_data,
            **cf_data,
            **tg_data,
            "state_file": "state.json",
        }

        stage_review_and_write(config_data)

    control_ip = stage_deploy_control_server(config_data)

    vless_uri, vpn_ip = stage_first_rotation(config_path)

    # Done
    section("Installation Complete")
    if control_ip:
        print(f"  Control server: {control_ip}")
        print(f"  The Telegram bot is running at {control_ip} as 'vpn-rotation' systemd service.")
    if vless_uri:
        print()
        print("  Your VPN connection string (import into AmneziaVPN / v2rayNG / any Xray client):")
        print()
        print(f"  {vless_uri}")
        print()
    if not vless_uri:
        print("  No VLESS URI generated — trigger first rotation via Telegram bot: /rotate")
    print("  Setup complete. See README for next steps.")


if __name__ == "__main__":
    main()
