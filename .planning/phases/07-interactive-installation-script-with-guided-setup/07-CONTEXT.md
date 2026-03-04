# Phase 7: Interactive Installation Script — Context

**Gathered:** 2026-03-04
**Status:** Ready for planning
**Source:** User conversation

<domain>
## Phase Boundary

A single interactive terminal script (`install.py` or `install.sh`) that takes a user from zero to a fully operational VPN rotation service. It handles every step: collecting credentials, writing config, deploying the bot control server, and provisioning + verifying the first VPN instance.

</domain>

<decisions>
## Implementation Decisions

### Script runtime
- Runs interactively in the user's terminal on their local machine
- Must work on a machine with nothing installed (handle missing deps gracefully)
- Single entry point: one command to start the whole process

### Provider model
- Provider-agnostic: the script does not hardcode Hetzner or Vultr
- User selects how many providers they want, picks from a known list (hetzner, vultr) or enters custom
- For each provider: collect API key, add locations one by one (id, name, server_type), set image and ssh_key_name
- Script can validate API keys before proceeding (optional check call)

### What the script configures
All sections of config.yaml:
- providers (one or more, each with locations)
- rotation_queue (auto-built from the locations the user added, interleaved if multiple providers)
- vpn secrets (uuid, reality keypair, sni, domain, port)
- cloudflare (api_key, zone_id, record_name)
- telegram (bot_token, admin_user_id, allowed_user_ids)

### VPN Reality keypair
- Offer two paths:
  1. Generate new keypair automatically (using Python cryptography library or xray binary if available)
  2. Paste existing private key → derive public key automatically
- Never ask user to manually compute keys

### Output
- Writes config.yaml directly to the project directory
- Shows a summary of what was written before finishing

### Control server deployment
- The script deploys the bot (rotation service) to a server in the first provider/location the user configured
- This server runs the Telegram bot + rotation logic (src/main.py as a systemd service)
- Script provisions the server, SSHs in, installs Python deps, copies project files, sets up systemd unit, starts the service
- User should not need to manage this server manually after install

### First VPN instance
- After the control server is running, the script triggers the first rotation (provisions the first VPN server, installs Xray, verifies port)
- Equivalent to running /rotate for the first time, but done inline during install
- Ends with the user receiving their VLESS connection string

### Step-by-step UX
- Clear section headers for each stage (Providers, VPN Config, Cloudflare, Telegram, Deploy, Done)
- Show what's about to happen before doing it
- Confirm before destructive/paid actions (provisioning servers)
- On error: show what failed and offer retry or skip
- At the end: print the VLESS URI and next steps

### Prerequisites handling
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

</decisions>

<specifics>
## Specific Ideas

- Script lives at `install.py` in project root
- Section flow: Welcome → Prerequisites → Providers → VPN Secrets → Cloudflare → Telegram → Review → Deploy Control Server → First VPN Rotation → Done
- The VLESS URI is the final output — success is measured by whether the user gets a working connection string
- SSH key for providers: detect existing ~/.ssh/id_ed25519.pub and offer to register it automatically with each provider's API
- For Hetzner: use hcloud API to register SSH key if not already present
- For Vultr: use Vultr API to register SSH key and return the UUID automatically (so user never has to touch the portal)

</specifics>

<deferred>
## Deferred

- GUI / web-based installer
- Windows support (Linux/macOS only for now)
- Multi-user setup (single admin user for now)
- Automatic Cloudflare zone creation (user must already own the domain)

</deferred>

---

*Phase: 07-interactive-installation-script-with-guided-setup*
*Context gathered: 2026-03-04*
