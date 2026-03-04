# VPN Rotation Service

A self-hosted VPN that automatically rotates its server IP address on demand via a Telegram bot. When the current IP gets blocked, any registered user taps a button and gets a new working connection within 3–5 minutes — no manual intervention required.

Built on [Xray](https://github.com/XTLS/Xray-core) with VLESS+Reality protocol. Runs on Hetzner and/or Vultr cloud. Manages DNS automatically via Cloudflare.

---

## How it works

The core principle: **rotate the server, not the client config**. The client connects to a stable domain name. When the IP is blocked:

1. The bot provisions a new VPS at the next slot in the rotation queue
2. Installs and configures Xray with the same UUID and Reality keypair
3. Updates the Cloudflare DNS A record to the new IP (TTL 60s)
4. Broadcasts the vless:// URI to all registered users
5. Destroys the old server

Because the UUID and Reality keys never change, the client config remains constant. Only the underlying IP address rotates.

```
User taps "Yes, rotate"
        │
        ▼
rotation_queue = [hetzner:fsn1, vultr:ams, hetzner:nbg1, ...]
                         │
                   Try next slot
                         │
                   Provision VPS  ──fails──▶  try next slot
                         │
                   SSH: install Xray
                         │
                   Verify port 443
                         │
                   Update DNS A record
                         │
                   Broadcast vless:// to all users
                         │
                   Destroy old VPS
```

---

## Architecture

```
vpn_service/
├── install.py              # Interactive installer — run once to go from zero to deployed
├── config.yaml             # All configuration lives here (credentials, queue, VPN secrets)
├── state.json              # Runtime state: current server ID, IP, queue position
└── src/
    ├── main.py             # Entry point: load config → start bot
    ├── config.py           # Pydantic schema for config.yaml validation
    ├── bot.py              # Telegram handlers + asyncio rotation lock
    ├── rotation.py         # Core rotate() function: provision → install → verify → destroy
    ├── state.py            # RotationState dataclass + atomic file persistence
    ├── dns.py              # Cloudflare A record updater
    ├── vless.py            # vless:// URI builder
    └── providers/
        ├── base.py         # ProviderAdapter abstract class
        ├── hetzner.py      # Hetzner Cloud implementation
        ├── vultr.py        # Vultr implementation
        └── __init__.py     # Provider registry: get_adapter(name, api_key)
```

**Provider adapter pattern** — each cloud provider implements the same five-method interface (`create_server`, `destroy_server`, `get_server_ip`, `list_locations`, `register_ssh_key`). Adding a new provider means writing one file and registering it; no other code changes.

**Rotation queue** — an ordered list of `provider:location` slots in `config.yaml`. The bot cycles through them in order, skipping any slot that fails, so a single provider outage or API error does not stop the rotation.

**Concurrency guard** — a module-level `asyncio.Lock` prevents two rotation triggers (e.g. `/rotate` and a `/report` confirm fired close together) from spawning concurrent rotations that would orphan a server.

---

## Prerequisites

- Python 3.11+
- An SSH key pair on your local machine (`~/.ssh/id_ed25519` or similar)
- A domain with its DNS on Cloudflare
- At least one cloud provider account (Hetzner and/or Vultr)
- A Telegram bot token (from [@BotFather](https://t.me/BotFather))
- Your Telegram numeric user ID (from [@userinfobot](https://t.me/userinfobot))

---

## Installation

The interactive installer walks through every step and produces a running service.

```bash
git clone https://github.com/your-org/vpn-rotation.git
cd vpn-rotation
python3 install.py
```

The installer runs seven stages:

| Stage | What it does |
|-------|-------------|
| 1 | Checks Python version, SSH key, installs Python dependencies |
| 2 | Collects cloud provider API keys, fetches available locations, registers your SSH key with each provider |
| 3 | Generates Reality keypair (X25519) and VLESS UUID, or lets you enter existing values |
| 4 | Collects Cloudflare API token, zone ID, domain name |
| 5 | Collects Telegram bot token, admin user ID, additional allowed user IDs |
| 6 | Shows full config preview, writes `config.yaml` |
| 7 | Provisions a control server, deploys the bot as a systemd service, runs first rotation |

After stage 7, the bot is running on a cloud server and you will receive your vless:// URI in Telegram.

### Manual setup (alternative)

If you prefer to configure manually:

```bash
# 1. Install dependencies
pip install -e ".[dev]"

# 2. Copy and fill in the config template
cp config.yaml my-config.yaml
# edit my-config.yaml with your credentials

# 3. Run the bot locally
python -m src.main
```

---

## Configuration

All configuration is in `config.yaml`. See the file for inline comments on every field.

### `cloudflare`

| Field | Description |
|-------|-------------|
| `api_key` | Cloudflare API token with **Zone → DNS → Edit** permission |
| `zone_id` | Zone ID from Cloudflare dashboard → your domain → Overview (right sidebar) |
| `record_name` | The domain (e.g. `vpn.example.com`) whose A record gets updated on rotation |

### `providers`

Each provider block follows the same structure:

| Field | Description |
|-------|-------------|
| `api_key` | Provider API key with permission to create/delete servers and SSH keys |
| `enabled` | Set `false` to skip all slots for this provider without removing them |
| `image` | OS image name or ID. Use Ubuntu 24.04 LTS (Hetzner: `ubuntu-24.04`, Vultr: `1743`) |
| `ssh_key_name` | Name (Hetzner) or UUID (Vultr) of the SSH public key registered with the provider |
| `locations` | List of data center locations to use. Each entry has `id`, `name`, `server_type` |

**Hetzner server types** (cheapest first): `cx22` (2 vCPU, 4 GB RAM, ~€4/mo), `cx32`, `cx42`

**Vultr server types**: `vc2-1c-1gb` (1 vCPU, 1 GB RAM, ~$6/mo), `vc2-1c-2gb`

### `rotation_queue`

Ordered list of `provider:location_id` slots. The bot starts at the slot after the current one and tries each in sequence until one succeeds.

```yaml
rotation_queue:
  - hetzner:fsn1
  - vultr:ams
  - hetzner:nbg1
```

Every entry must reference a provider and location ID that exists in `providers`. Duplicate slots are allowed (e.g. using the same location twice with a delay between rotations).

### `telegram`

| Field | Description |
|-------|-------------|
| `bot_token` | Token from @BotFather |
| `admin_user_id` | Your Telegram numeric user ID. Admin has access to `/rotate` and `/status` |
| `allowed_user_ids` | List of user IDs who can use `/report`. The admin is always included |

### `vpn`

| Field | Description |
|-------|-------------|
| `domain` | Domain clients connect to. Must match the Cloudflare `record_name` |
| `port` | Xray listen port. Default `443` (required by Reality) |
| `uuid` | VLESS client UUID. Generated once; must be the same in every rotation |
| `reality_private_key` | X25519 private key for Reality. Generated once; never changes |
| `reality_public_key` | X25519 public key derived from `reality_private_key`. Goes into client config |
| `reality_short_id` | 8-byte hex string. Part of the Reality handshake |
| `reality_sni` | Domain the client presents as SNI. Must be a real HTTPS site on port 443 |

> **Key invariant**: `uuid`, `reality_private_key`, `reality_public_key`, `reality_short_id`, and `reality_sni` must be identical across all server rotations. The installer generates them once and writes them to `config.yaml`. Do not change them after initial setup.

---

## Bot commands

| Command | Who | Description |
|---------|-----|-------------|
| `/start` | All users | Confirm the bot is active |
| `/help` | All users | List available commands |
| `/report` | All users | Report that VPN is not working; prompts for confirmation before rotating |
| `/status` | Admin | Show current server IP, provider, location, and queue position |
| `/rotate` | Admin | Trigger immediate rotation without confirmation prompt |

On `/report`, users see an inline keyboard (Yes / Cancel). Tapping Yes:
1. Sends "Rotation in progress" to all registered users
2. Runs the rotation as a background task
3. Broadcasts the new vless:// URI to all registered users on completion

If a rotation is already running, any subsequent trigger is silently dropped and the admin receives a notice.

If any slot in the queue fails during rotation (e.g. API error, location unavailable), the admin receives a warning message listing each failure after rotation completes.

---

## Adding a cloud provider

1. **Create the adapter** in `src/providers/yourprovider.py`:

```python
from .base import CreatedServer, LocationInfo, ProviderAdapter, ServerSpec

class YourProviderAdapter(ProviderAdapter):
    def __init__(self, api_key: str) -> None:
        self._client = YourProviderSDK(api_key)

    def create_server(self, spec: ServerSpec) -> CreatedServer:
        # provision server, poll until running, return CreatedServer
        ...

    def destroy_server(self, server_id: str) -> None:
        # delete server, poll until gone (raise on non-404 errors)
        ...

    def get_server_ip(self, server_id: str) -> Optional[str]:
        ...

    def list_locations(self) -> list[LocationInfo]:
        ...

    def register_ssh_key(self, key_name: str, pub_key_text: str) -> str:
        ...
```

2. **Register it** in `src/providers/__init__.py`:

```python
from .yourprovider import YourProviderAdapter

_REGISTRY = {
    "hetzner": HetznerAdapter,
    "vultr":   VultrAdapter,
    "yourprovider": YourProviderAdapter,   # add this line
}
```

3. **Add to config.yaml**:

```yaml
providers:
  yourprovider:
    api_key: YOUR_API_KEY
    enabled: true
    image: ubuntu-24.04
    locations:
      - id: us-east
        name: New York
        server_type: small
    ssh_key_name: your-key-name
```

4. **Add slots to the rotation queue**:

```yaml
rotation_queue:
  - yourprovider:us-east
```

No other code changes are needed.

---

## Development

```bash
# Install with dev dependencies
pip install -e ".[dev]"

# Run all tests
python -m pytest tests/ -v

# Run a specific test module
python -m pytest tests/test_rotation.py -v
```

The test suite has 55 tests covering config validation, provider adapter contracts, bot handlers, rotation logic, DNS updates, VLESS URI construction, and installer pure functions. All tests use mocks and do not make real API calls.

### Project structure

```
tests/
├── test_config.py      # Config loading and Pydantic validation
├── test_providers.py   # ProviderAdapter interface contract
├── test_bot.py         # Telegram handler logic and concurrency guard
├── test_rotation.py    # rotate() slot fallback, state management, orphan cleanup
├── test_dns.py         # Cloudflare DNS update
├── test_vless.py       # vless:// URI builder
└── test_install.py     # install.py pure functions (keypair generation, queue builder)
```

---

## Security model

**Threat model**: an ISP or national firewall blocks the VPN server's IP address. The user needs a new working IP within minutes, without exchanging new credentials out-of-band.

**What it protects against**:
- IP-level blocking of the VPN server
- Passive traffic analysis (VLESS+Reality is designed to be indistinguishable from normal TLS traffic to the `reality_sni` domain)

**What it does not protect against**:
- Compromise of the Telegram bot token or your Telegram account
- Compromise of the cloud provider account
- Traffic analysis at the client endpoint
- Legal compulsion of the cloud provider

**Operational security notes**:
- The `config.yaml` contains all credentials. Keep it out of version control (it is gitignored by default).
- The Telegram bot is the only control plane. Access is restricted to `allowed_user_ids`.
- Rotation destroys the old server after the new one is confirmed working, minimising the window where two servers are running simultaneously.
- All VPN secrets (UUID, Reality keypair) are generated locally by the installer and never transmitted to any service other than the VPS being configured.

---

## Requirements

- Python 3.11+
- `python-telegram-bot >= 21.0`
- `pyyaml >= 6.0`
- `hcloud >= 2.0` (Hetzner SDK)
- `cloudflare >= 3.0`
- `paramiko >= 3.0` (SSH for server provisioning)
- `pydantic >= 2.0`
- `vultr-python >= 1.0`
