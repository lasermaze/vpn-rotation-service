# Phase 7: Interactive Installation Script with Guided Setup — Research

**Researched:** 2026-03-03
**Domain:** Python CLI installer, SSH key API registration, X25519 keypair generation, control-server deployment via paramiko, systemd service setup
**Confidence:** HIGH

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**Script runtime**
- Runs interactively in the user's terminal on their local machine
- Must work on a machine with nothing installed (handle missing deps gracefully)
- Single entry point: one command to start the whole process

**Provider model**
- Provider-agnostic: the script does not hardcode Hetzner or Vultr
- User selects how many providers they want, picks from a known list (hetzner, vultr) or enters custom
- For each provider: collect API key, add locations one by one (id, name, server_type), set image and ssh_key_name
- Script can validate API keys before proceeding (optional check call)

**What the script configures**
All sections of config.yaml:
- providers (one or more, each with locations)
- rotation_queue (auto-built from the locations the user added, interleaved if multiple providers)
- vpn secrets (uuid, reality keypair, sni, domain, port)
- cloudflare (api_key, zone_id, record_name)
- telegram (bot_token, admin_user_id, allowed_user_ids)

**VPN Reality keypair**
- Offer two paths:
  1. Generate new keypair automatically (using Python cryptography library or xray binary if available)
  2. Paste existing private key → derive public key automatically
- Never ask user to manually compute keys

**Output**
- Writes config.yaml directly to the project directory
- Shows a summary of what was written before finishing

**Control server deployment**
- The script deploys the bot (rotation service) to a server in the first provider/location the user configured
- This server runs the Telegram bot + rotation logic (src/main.py as a systemd service)
- Script provisions the server, SSHs in, installs Python deps, copies project files, sets up systemd unit, starts the service
- User should not need to manage this server manually after install

**First VPN instance**
- After the control server is running, the script triggers the first rotation (provisions the first VPN server, installs Xray, verifies port)
- Equivalent to running /rotate for the first time, but done inline during install
- Ends with the user receiving their VLESS connection string

**Step-by-step UX**
- Clear section headers for each stage (Providers, VPN Config, Cloudflare, Telegram, Deploy, Done)
- Show what's about to happen before doing it
- Confirm before destructive/paid actions (provisioning servers)
- On error: show what failed and offer retry or skip
- At the end: print the VLESS URI and next steps

**Prerequisites handling**
- Check for Python 3.11+, pip, SSH key (~/.ssh/id_ed25519 or similar)
- If SSH key missing: offer to generate one
- If Python deps missing: install them (pip install -e . or pip install -r requirements)
- Guide user to create Telegram bot via BotFather if they don't have a token yet

### Claude's Discretion
- Exact CLI framework (argparse, prompt_toolkit, simple input() — keep it simple, no heavy deps)
- Whether to use a single script file or a small scripts/ module
- Exact systemd unit file content for the control server
- Retry logic details
- Color/formatting in terminal output

### Deferred Ideas (OUT OF SCOPE)
- GUI / web-based installer
- Windows support (Linux/macOS only for now)
- Multi-user setup (single admin user for now)
- Automatic Cloudflare zone creation (user must already own the domain)
</user_constraints>

---

## Summary

The installer is a single `install.py` at project root that walks the user through eight sequential stages: prerequisites check, provider + location configuration, VPN secrets (UUID + Reality keypair), Cloudflare, Telegram, config.yaml review + write, control-server deployment, and first VPN rotation. Every stage is already individually implementable with tools already in the project's dependency tree (`hcloud`, `vultr-python`, `paramiko`, `cryptography`, `pyyaml`) — no new heavy dependencies are required.

The two most technically specific sub-problems are: (1) SSH key registration with provider APIs, which must be idempotent (check-by-fingerprint for Hetzner, check-by-name for Vultr, then create if missing); and (2) X25519 Reality keypair generation, which is four lines of pure Python using `cryptography.hazmat.primitives.asymmetric.x25519` — the private and public keys are 32-byte raw values encoded as base64url without padding, exactly matching what config.yaml and the existing `_build_xray_config()` function already consume.

Control-server deployment reuses the existing paramiko pattern from `rotation.py` (`_install_xray_sync`). The installer SSHes into the provisioned server, copies project files via SFTP, installs Python deps in a venv, writes a systemd unit file, and starts the service. The first VPN rotation is triggered by calling `asyncio.run(rotate(config, None))` inline — the same function the bot calls — which returns the new `RotationState` containing the VLESS-ready IP.

**Primary recommendation:** Use stdlib `input()` for all prompts (no extra deps), the `cryptography` library (already in the project via transitive deps or add explicitly) for keypair generation, paramiko (already a dep) for all SSH/SFTP work, and the `hcloud` + `vultr-python` SDKs (already deps) for SSH key registration. Keep `install.py` as a single self-contained file.

---

## Standard Stack

### Core (all already in pyproject.toml)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `hcloud` | >=2.0 | Hetzner SSH key registration, server provisioning | Already a project dep; `SSHKeysClient.create()` and `get_all(fingerprint=...)` cover idempotent registration |
| `vultr-python` | >=1.0 | Vultr SSH key registration | Already a project dep; `vultr.post("/ssh-keys", ...)` and `vultr.get("/ssh-keys")` cover creation and listing |
| `paramiko` | >=3.0 | SSH connection + SFTP file copy to control server | Already a project dep; identical pattern to `_install_xray_sync` in rotation.py |
| `pyyaml` | >=6.0 | Write config.yaml | Already a project dep |
| `cryptography` | >=42.0 | X25519 keypair generation | `X25519PrivateKey.generate()` + `private_bytes_raw()` / `public_bytes_raw()` — 4 lines; `cryptography` is a transitive dep of `paramiko` so always present |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `uuid` (stdlib) | Python 3.11+ | Generate VLESS UUID v4 | `str(uuid.uuid4())` — no install needed |
| `secrets` (stdlib) | Python 3.11+ | Generate reality_short_id (8-16 hex chars) | `secrets.token_hex(8)` produces a 16-char hex string |
| `base64` (stdlib) | Python 3.11+ | Encode X25519 raw bytes to base64url-no-padding | `base64.urlsafe_b64encode(raw).rstrip(b'=').decode()` |
| `subprocess` | Python 3.11+ | Generate SSH key via `ssh-keygen` if missing | `subprocess.run(["ssh-keygen", "-t", "ed25519", ...])` |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| stdlib `input()` | `prompt_toolkit` | prompt_toolkit adds readline history/completion but is an extra dep; input() is sufficient for a one-shot installer |
| `cryptography` X25519 | call `xray x25519` subprocess | xray binary may not be present on local machine; cryptography is already available |
| paramiko SFTP | `scp` subprocess | subprocess SCP is fragile (path issues, no progress feedback); paramiko is already a dep |

**Installation:** No new packages needed. `cryptography` is a transitive dep of paramiko and will be present. If adding explicitly:
```bash
pip install cryptography>=42.0
```

---

## Architecture Patterns

### Recommended Script Structure

```
install.py               # Single file, project root — entry point
```

Keep it as a single file. The script is ~400-600 lines and is a one-time use tool. A `scripts/` submodule is unnecessary overhead and makes the entry point harder to discover.

Internal structure within `install.py`:

```
install.py
  main()                        # Orchestrates all stages in order
  stage_prerequisites()         # Checks Python version, SSH key, pip deps
  stage_providers()             # Collects provider config, registers SSH keys
  stage_vpn_secrets()           # UUID, Reality keypair, SNI, domain, port
  stage_cloudflare()            # API key, zone_id, record_name
  stage_telegram()              # bot_token, admin_user_id
  stage_review_and_write()      # Print summary, write config.yaml
  stage_deploy_control_server() # Provision server, SSH in, copy files, systemd
  stage_first_rotation()        # Call rotate(), get VLESS URI

  # Helper functions
  prompt(msg, default=None)     # Wrapper around input() with optional default
  confirm(msg)                  # Yes/no prompt, returns bool
  section(title)                # Print section header
  _register_ssh_key_hetzner()   # Idempotent key registration
  _register_ssh_key_vultr()     # Idempotent key registration
  _generate_reality_keypair()   # X25519 generation
  _derive_public_key()          # From existing private key
  _deploy_via_ssh()             # paramiko: copy files + setup systemd
  _build_rotation_queue()       # Interleave locations across providers
```

### Pattern 1: Idempotent SSH Key Registration — Hetzner

**What:** Check if the local SSH public key is already registered by fingerprint. If found, return the name. If not, create it.
**When to use:** During provider configuration, before provisioning any server.

```python
# Source: hcloud-python docs https://hcloud-python.readthedocs.io/en/stable/api.clients.ssh_keys.html
import hashlib, base64
from hcloud import Client

def _register_ssh_key_hetzner(api_key: str, pub_key_text: str, desired_name: str) -> str:
    """Register SSH key with Hetzner if not already present. Returns the key name."""
    client = Client(token=api_key)
    # Compute fingerprint: MD5 of the decoded key material
    # hcloud get_all(fingerprint=...) matches Hetzner's fingerprint format
    key_parts = pub_key_text.strip().split()
    key_bytes = base64.b64decode(key_parts[1])
    digest = hashlib.md5(key_bytes).digest()
    fingerprint = ":".join(f"{b:02x}" for b in digest)

    existing = client.ssh_keys.get_all(fingerprint=fingerprint)
    if existing:
        return existing[0].name  # Already registered

    bound_key = client.ssh_keys.create(name=desired_name, public_key=pub_key_text)
    return bound_key.name
```

**CRITICAL NOTE:** The `ssh_key_name` field in `ProviderConfig` is the human-readable name (e.g., `"peter@mac"`), not an ID. Hetzner uses name references — the installer must ensure the registered name matches what is stored in config.yaml.

### Pattern 2: Idempotent SSH Key Registration — Vultr

**What:** List existing keys, match by name or public key content. If not found, create and return the UUID.
**When to use:** During provider configuration. Unlike Hetzner, Vultr uses a UUID (`sshkey_id`) not a name.

```python
# Source: Vultr API v2 POST /ssh-keys, vultr-python wrapper
import vultr as vultr_lib

def _register_ssh_key_vultr(api_key: str, pub_key_text: str, desired_name: str) -> str:
    """Register SSH key with Vultr if not already present. Returns the key UUID."""
    client = vultr_lib.Vultr(api_key)
    # List all keys, check by name (Vultr has no fingerprint filter in v2)
    existing_keys = client.get("/ssh-keys").get("ssh_keys", [])
    for key in existing_keys:
        if key.get("name") == desired_name:
            return key["id"]  # UUID

    result = client.post("/ssh-keys", name=desired_name, ssh_key=pub_key_text)
    return result["ssh_key"]["id"]  # Vultr wraps response under "ssh_key"
```

**CRITICAL NOTE:** Vultr's `sshkey_id` is a UUID (e.g., `"<your-vultr-ssh-key-uuid>"`). The existing `config.yaml` already stores this UUID in `ssh_key_name` for Vultr. The installer must store the UUID in `ssh_key_name` for Vultr providers, not a human-readable name.

### Pattern 3: X25519 Reality Keypair Generation

**What:** Generate a fresh X25519 keypair and encode in base64url-no-padding format that Xray/config.yaml expects.
**When to use:** In `stage_vpn_secrets()` when the user selects auto-generate.

```python
# Source: cryptography docs https://cryptography.io/en/latest/hazmat/primitives/asymmetric/x25519/
import base64
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey

def _generate_reality_keypair() -> tuple[str, str]:
    """Generate X25519 keypair. Returns (private_key_b64url, public_key_b64url)."""
    private_key = X25519PrivateKey.generate()
    raw_private = private_key.private_bytes_raw()  # 32 bytes
    raw_public = private_key.public_key().public_bytes_raw()  # 32 bytes

    priv_str = base64.urlsafe_b64encode(raw_private).rstrip(b"=").decode()
    pub_str = base64.urlsafe_b64encode(raw_public).rstrip(b"=").decode()
    return priv_str, pub_str

def _derive_public_key(private_key_b64url: str) -> str:
    """Derive public key from existing base64url private key."""
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    # Restore padding
    padded = private_key_b64url + "=" * (4 - len(private_key_b64url) % 4)
    raw_private = base64.urlsafe_b64decode(padded)
    private_key = X25519PrivateKey.from_private_bytes(raw_private)
    raw_public = private_key.public_key().public_bytes_raw()
    return base64.urlsafe_b64encode(raw_public).rstrip(b"=").decode()
```

The `reality_short_id` is a hex string of 8-16 hex chars (4-8 bytes). Use `secrets.token_hex(8)` for 16-char hex.

### Pattern 4: Control Server Deployment via paramiko

**What:** SSH into the provisioned control server, copy project files via SFTP, install Python venv, write systemd unit, start service.
**When to use:** `stage_deploy_control_server()` after server is provisioned.

```python
# Source: paramiko docs + rotation.py _install_xray_sync pattern already in project
import os, pathlib
import paramiko

SYSTEMD_UNIT = """\
[Unit]
Description=VPN Rotation Bot
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/vpn-rotation
ExecStart=/opt/vpn-rotation/venv/bin/python /opt/vpn-rotation/main.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
"""

def _deploy_control_server(ip: str, project_root: pathlib.Path) -> None:
    """SSH into control server, copy project, create venv, install systemd service."""
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    # Retry loop (same pattern as rotation.py)
    for attempt in range(1, 13):
        try:
            ssh.connect(hostname=ip, username="root", timeout=10)
            break
        except Exception:
            if attempt < 12:
                time.sleep(10)
    else:
        raise RuntimeError(f"Cannot SSH to control server at {ip}")

    try:
        _ssh_exec(ssh, "apt-get update -qq && apt-get install -y -qq python3 python3-pip python3-venv")
        _ssh_exec(ssh, "mkdir -p /opt/vpn-rotation")

        # SFTP: copy src/, config.yaml, pyproject.toml, main.py
        sftp = ssh.open_sftp()
        _sftp_put_dir(sftp, project_root / "src", "/opt/vpn-rotation/src")
        sftp.put(str(project_root / "config.yaml"), "/opt/vpn-rotation/config.yaml")
        sftp.put(str(project_root / "pyproject.toml"), "/opt/vpn-rotation/pyproject.toml")
        sftp.put(str(project_root / "main.py"), "/opt/vpn-rotation/main.py")
        sftp.close()

        # Create venv and install deps
        _ssh_exec(ssh, "python3 -m venv /opt/vpn-rotation/venv")
        _ssh_exec(ssh, "/opt/vpn-rotation/venv/bin/pip install -q -e /opt/vpn-rotation")

        # Write systemd unit
        sftp = ssh.open_sftp()
        with sftp.open("/etc/systemd/system/vpn-rotation.service", "w") as f:
            f.write(SYSTEMD_UNIT)
        sftp.close()

        # Enable and start
        _ssh_exec(ssh, "systemctl daemon-reload && systemctl enable vpn-rotation && systemctl start vpn-rotation")
    finally:
        ssh.close()
```

SFTP recursive directory upload helper:

```python
def _sftp_put_dir(sftp, local_dir: pathlib.Path, remote_dir: str) -> None:
    """Recursively upload a local directory to remote via SFTP."""
    try:
        sftp.mkdir(remote_dir)
    except IOError:
        pass  # Already exists
    for item in local_dir.iterdir():
        remote_path = remote_dir + "/" + item.name
        if item.is_dir():
            _sftp_put_dir(sftp, item, remote_path)
        else:
            sftp.put(str(item), remote_path)
```

### Pattern 5: Rotation Queue Auto-Build

**What:** Interleave provider locations across providers to distribute rotation.
**When to use:** After all providers are configured, before writing config.yaml.

```python
def _build_rotation_queue(providers: dict) -> list[str]:
    """Interleave locations across providers.

    e.g. hetzner:[hel1, nbg1], vultr:[ams, fra]
    → ["hetzner:hel1", "vultr:ams", "hetzner:nbg1", "vultr:fra"]
    """
    from itertools import zip_longest
    columns = [
        [f"{pname}:{loc['id']}" for loc in pcfg["locations"]]
        for pname, pcfg in providers.items()
    ]
    result = []
    for row in zip_longest(*columns):
        result.extend(slot for slot in row if slot is not None)
    return result
```

### Pattern 6: First VPN Rotation Inline

**What:** Call the existing `rotate()` coroutine directly from the installer, without starting the Telegram bot.
**When to use:** `stage_first_rotation()` — the config.yaml is already written, so `load_config()` can be called.

```python
import asyncio
from src.config import load_config
from src.rotation import rotate
from src.state import save_state
from src.vless import build_vless_uri
from src.dns import update_dns

async def _run_first_rotation(config_path: str) -> str:
    """Provision first VPN server. Returns VLESS URI."""
    config = load_config(config_path)
    state = await rotate(config, None)  # state=None → first slot in queue
    save_state(state, config.state_file)
    update_dns(config.cloudflare, state.current_ip)
    uri = build_vless_uri(config.vpn)
    return uri

# In main():
vless_uri = asyncio.run(_run_first_rotation("config.yaml"))
```

### Anti-Patterns to Avoid

- **Asking user to manually type keypairs:** The entire point of the installer is to eliminate manual cryptographic steps. Always generate or derive automatically.
- **Hardcoding provider-specific logic in the main flow:** Use a dispatch dict `{"hetzner": _register_hetzner, "vultr": _register_vultr}` so adding a new provider is a one-line addition.
- **Blocking the terminal during long operations:** Print "Provisioning server... (this takes ~60s)" before blocking calls. Use simple `print()` progress lines — not a spinner that requires a separate thread.
- **Overwriting an existing config.yaml silently:** Always show a diff-style summary and require explicit confirmation before writing.
- **Copying `.git/` to the control server:** The SFTP upload must whitelist `src/`, `config.yaml`, `pyproject.toml`, `main.py` — not a glob copy of the whole project.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| SSH key fingerprint computation for Hetzner | Custom MD5 + hex formatter | `client.ssh_keys.get_all(fingerprint=fp)` with standard fingerprint | The API does the match; computing fingerprint in Python is ~5 lines of hashlib but the pattern is already documented |
| X25519 keypair generation | Call `xray x25519` subprocess | `cryptography.hazmat.primitives.asymmetric.x25519.X25519PrivateKey.generate()` | xray binary may not be installed locally; cryptography is always present (paramiko dep) |
| VLESS URI construction | Build it in install.py | Call `from src.vless import build_vless_uri` | Function already exists and is tested |
| DNS update after first rotation | Re-implement Cloudflare call | Call `from src.dns import update_dns` | Function already exists and is tested |
| SSH retry with backoff | Custom retry loop | Copy the pattern from `rotation.py::_install_xray_sync` | Proven pattern: 12 attempts × 10s sleep |
| YAML serialization | String interpolation / f-strings | `yaml.dump(data, default_flow_style=False, allow_unicode=True)` | Handles quoting, special characters, multiline strings correctly |

**Key insight:** Most of the hard work is already done. The installer is primarily an orchestrator of existing project functions — `rotate()`, `build_vless_uri()`, `update_dns()`, `load_config()`, plus the SDK SSH key registration calls. Avoid reimplementing anything already in `src/`.

---

## Common Pitfalls

### Pitfall 1: Vultr ssh_key_name is a UUID, not a name

**What goes wrong:** If install.py stores `ssh_key_name = "peter@mac"` (a human-readable name) for a Vultr provider, VultrAdapter's `create_instance()` will pass it as `sshkey_id=["peter@mac"]` — which will either fail or silently be ignored, leaving the server without the SSH key.
**Why it happens:** Hetzner uses a name string; Vultr uses a UUID. Both are stored in the same `ssh_key_name` config field.
**How to avoid:** After `_register_ssh_key_vultr()` returns the UUID, store that UUID (not the name) in the `ssh_key_name` field for that Vultr provider.
**Warning signs:** VultrAdapter call succeeds but SSH into the new server fails with "Permission denied (publickey)".

### Pitfall 2: Reality key format mismatch

**What goes wrong:** Xray expects base64url **without** padding (no trailing `=`). If the installer writes keys with padding, Xray will reject the config and fail to start.
**Why it happens:** Python's `base64.urlsafe_b64encode()` always adds `=` padding by default.
**How to avoid:** Always `.rstrip(b"=")` before storing. Verify against existing `config.yaml` values — they have no `=` characters.
**Warning signs:** Xray service starts but immediately exits with a crypto config parse error.

### Pitfall 3: SSH not ready immediately after server provisioned

**What goes wrong:** Calling `ssh.connect()` immediately after the cloud API reports the server as "running" fails with connection refused. SSH daemon takes 10-60 additional seconds to start.
**Why it happens:** Cloud API "running" means kernel is up, not that sshd has bound port 22.
**How to avoid:** Reuse the exact retry loop from `rotation.py::_install_xray_sync`: 12 attempts × 10s sleep = 120s max wait. This pattern is already proven in the project.
**Warning signs:** First SSH attempt succeeds on attempt 2-5 in production but fails at attempt 1.

### Pitfall 4: SFTP directory creation order

**What goes wrong:** `sftp.put()` fails with "No such file" if the parent directory doesn't exist on the remote.
**Why it happens:** SFTP does not auto-create parent directories.
**How to avoid:** Always `sftp.mkdir(remote_dir)` before putting files. Wrap in try/except IOError to handle "already exists". Walk directories depth-first.
**Warning signs:** `IOError: [Errno 2] No such file` during file upload phase.

### Pitfall 5: Truncated public key on paste

**What goes wrong:** User pastes an SSH public key or VPN key that contains a trailing newline or space. Hetzner's API accepts it; Vultr's may return a validation error or register a broken key.
**Why it happens:** Terminal paste often includes newlines.
**How to avoid:** Always `.strip()` all user-pasted key inputs before using them.
**Warning signs:** Vultr API returns 400 or Hetzner registers the key but it doesn't match the local fingerprint.

### Pitfall 6: config.yaml written before validation

**What goes wrong:** Writing config.yaml mid-way (e.g., after providers but before VPN secrets) and then the installer fails, leaving a broken config.yaml that causes `load_config()` to fail on subsequent bot starts.
**Why it happens:** Impatient partial writes during interactive sessions.
**How to avoid:** Build the full config dict in memory, validate it with `Config.model_validate(data)`, then write to disk in a single atomic step (write to temp file, rename).
**Warning signs:** Bot fails to start after a cancelled or errored install run.

### Pitfall 7: asyncio.run() inside an already-running event loop

**What goes wrong:** If install.py is accidentally invoked from an async context, `asyncio.run(rotate(...))` will raise "RuntimeError: This event loop is already running."
**Why it happens:** Some terminals (Jupyter, certain Python shells) have running event loops.
**How to avoid:** install.py is a plain `if __name__ == "__main__": main()` synchronous script. Document that it must be run directly, not imported. For `stage_first_rotation()`, use `asyncio.run()` directly inside the sync function.
**Warning signs:** RuntimeError on the first rotation step.

---

## Code Examples

### Complete X25519 Keypair Generation

```python
# Source: cryptography docs https://cryptography.io/en/latest/hazmat/primitives/asymmetric/x25519/
import base64
import secrets
import uuid
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey

def generate_vpn_secrets() -> dict:
    """Generate all VPN secrets needed for a fresh install."""
    private_key = X25519PrivateKey.generate()
    raw_priv = private_key.private_bytes_raw()
    raw_pub = private_key.public_key().public_bytes_raw()

    return {
        "uuid": str(uuid.uuid4()),
        "reality_private_key": base64.urlsafe_b64encode(raw_priv).rstrip(b"=").decode(),
        "reality_public_key": base64.urlsafe_b64encode(raw_pub).rstrip(b"=").decode(),
        "reality_short_id": secrets.token_hex(8),  # 16-char hex string
    }
```

### Hetzner SSH Key Registration (Idempotent)

```python
# Source: hcloud-python docs https://hcloud-python.readthedocs.io/en/stable/api.clients.ssh_keys.html
import base64, hashlib
from hcloud import Client

def register_ssh_key_hetzner(api_key: str, pub_key_text: str, key_name: str) -> str:
    """Returns the key name as registered in Hetzner (for ssh_key_name in config)."""
    client = Client(token=api_key)
    pub_key_text = pub_key_text.strip()

    # Compute MD5 fingerprint
    key_b64 = pub_key_text.split()[1]
    key_bytes = base64.b64decode(key_b64)
    digest = hashlib.md5(key_bytes).digest()
    fingerprint = ":".join(f"{b:02x}" for b in digest)

    existing = client.ssh_keys.get_all(fingerprint=fingerprint)
    if existing:
        print(f"  SSH key already registered in Hetzner as '{existing[0].name}'")
        return existing[0].name

    bound_key = client.ssh_keys.create(name=key_name, public_key=pub_key_text)
    print(f"  SSH key registered in Hetzner as '{bound_key.name}'")
    return bound_key.name
```

### Vultr SSH Key Registration (Idempotent)

```python
# Source: Vultr API v2, vultr-python wrapper
import vultr as vultr_lib

def register_ssh_key_vultr(api_key: str, pub_key_text: str, key_name: str) -> str:
    """Returns the Vultr SSH key UUID (for ssh_key_name in config)."""
    client = vultr_lib.Vultr(api_key)
    pub_key_text = pub_key_text.strip()

    resp = client.get("/ssh-keys")
    for key in resp.get("ssh_keys", []):
        if key.get("name") == key_name:
            print(f"  SSH key already registered in Vultr (id: {key['id']})")
            return key["id"]

    result = client.post("/ssh-keys", name=key_name, ssh_key=pub_key_text)
    key_id = result["ssh_key"]["id"]
    print(f"  SSH key registered in Vultr (id: {key_id})")
    return key_id
```

### Systemd Unit File for Control Server

```ini
# /etc/systemd/system/vpn-rotation.service
# Source: standard systemd service pattern
[Unit]
Description=VPN Rotation Bot
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/vpn-rotation
ExecStart=/opt/vpn-rotation/venv/bin/python /opt/vpn-rotation/main.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

Key points:
- `WorkingDirectory=/opt/vpn-rotation` — required because `main.py` calls `load_config("config.yaml")` with a relative path
- `ExecStart` uses the venv python binary, not system python
- `Restart=always` with `RestartSec=5` — restarts on crash after 5s delay

### Writing config.yaml Atomically

```python
# Source: stdlib pathlib + yaml
import pathlib, tempfile, shutil, yaml

def write_config_yaml(config_data: dict, path: str = "config.yaml") -> None:
    """Write config.yaml atomically to avoid partial writes on failure."""
    target = pathlib.Path(path)
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".yaml", dir=target.parent, delete=False
    ) as tmp:
        yaml.dump(config_data, tmp, default_flow_style=False, allow_unicode=True)
        tmp_path = tmp.name
    shutil.move(tmp_path, target)
    print(f"  config.yaml written to {target.resolve()}")
```

### SSH Exec Helper (Reuse from rotation.py)

`install.py` should import `_ssh_exec` from `src.rotation` or copy the function verbatim. It is already tested and handles exit-status checking correctly:

```python
def _ssh_exec(ssh, command: str) -> str:
    _, stdout, stderr = ssh.exec_command(command, timeout=120)
    exit_status = stdout.channel.recv_exit_status()
    out = stdout.read().decode(errors="replace")
    err = stderr.read().decode(errors="replace")
    if exit_status != 0:
        raise RuntimeError(
            f"SSH command failed (exit {exit_status}): {command!r}\nstderr: {err}"
        )
    return out
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `xray x25519` CLI for keypair generation | Pure Python `cryptography` library | Always a viable alternative | No xray binary required on local machine |
| Storing keys in environment variables | config.yaml (what this project uses) | Project decision | Installer writes directly to config.yaml |
| `setup.py` / `requirements.txt` | `pyproject.toml` + PEP 517 (this project) | Project decision Phase 1 | `pip install -e /opt/vpn-rotation` works correctly on control server |

---

## Open Questions

1. **What happens if the user re-runs install.py after a partial install?**
   - What we know: The script will re-provision servers and overwrite config.yaml
   - What's unclear: Should there be a check for existing config.yaml and offer to resume?
   - Recommendation: Print a warning if config.yaml exists and ask "overwrite?". Keep it simple — this is a one-time install script, not a migration tool.

2. **What SSH key path to detect/offer on macOS vs Linux?**
   - What we know: CONTEXT.md specifies `~/.ssh/id_ed25519` as the primary candidate
   - What's unclear: Some users may have `~/.ssh/id_rsa` or a custom path
   - Recommendation: Check `~/.ssh/id_ed25519` first, then `~/.ssh/id_rsa`, then offer to generate or enter custom path. Offer `ssh-keygen -t ed25519` for new key generation.

3. **What server type/image should the control server use?**
   - What we know: The control server needs Python 3.11+, minimal RAM is fine (the bot is lightweight)
   - What's unclear: Should it use the same server_type as the user configured for VPN rotation, or a fixed small type?
   - Recommendation: Use the smallest available type for the first configured provider: `cx22` for Hetzner (2 vCPU, 4GB, €3.29/mo), `vc2-1c-1gb` for Vultr. Hard-code these as "control server defaults" separate from the VPN rotation server types.

4. **Does `vultr-python` `get("/ssh-keys")` paginate?**
   - What we know: Vultr API v2 uses cursor-based pagination for lists
   - What's unclear: Whether the `vultr-python` SDK auto-paginates or stops at the first page
   - Recommendation: Flag as LOW confidence — assume first-page is sufficient (most users have <25 SSH keys) but add a TODO comment in the code. If a user has many keys, the name-based check may miss matches.

---

## Sources

### Primary (HIGH confidence)
- [hcloud-python docs](https://hcloud-python.readthedocs.io/en/stable/api.clients.ssh_keys.html) — `SSHKeysClient.create()`, `get_all(fingerprint=...)`, `BoundSSHKey` return type
- [cryptography docs](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/x25519/) — `X25519PrivateKey.generate()`, `private_bytes_raw()`, `public_bytes_raw()` API
- Project codebase — `src/rotation.py::_install_xray_sync` (paramiko pattern), `src/vless.py::build_vless_uri` (key format), `config.yaml` (actual key format reference), `src/config.py` (schema to produce), `pyproject.toml` (deps already available)

### Secondary (MEDIUM confidence)
- [Vultr API v2 SSH Keys docs](https://docs.vultr.com/platform/other/ssh-keys) — POST /ssh-keys response format (confirmed UUID `id` field)
- [vultr-python GitHub](https://github.com/cssnr/vultr-python) — `create_key()` returns dict with `id`, `post()` / `get()` pattern
- Systemd service pattern — multiple sources agree on `WorkingDirectory` + venv `ExecStart` + `Restart=always` pattern (verified across 5+ sources)

### Tertiary (LOW confidence)
- Vultr `get("/ssh-keys")` pagination behavior — not confirmed from official docs; assumed first-page sufficient

---

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — all deps already in pyproject.toml; cryptography is a transitive dep of paramiko
- SSH key registration patterns: HIGH (Hetzner), MEDIUM (Vultr — return format confirmed but pagination not verified)
- X25519 keypair generation: HIGH — confirmed from official cryptography docs, matches existing config.yaml key format
- Control server deployment: HIGH — reuses proven paramiko pattern from rotation.py
- Systemd unit file: HIGH — standard well-documented pattern
- Architecture (single file vs module): HIGH — one-shot installer is unambiguously better as a single file

**Research date:** 2026-03-03
**Valid until:** 2026-06-03 (stable domain — hcloud API, cryptography lib, paramiko, systemd all very stable)
