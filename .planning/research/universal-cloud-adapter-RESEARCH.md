# Feasibility Research: Universal Cloud Adapter for Python VPN Rotation

**Researched:** 2026-03-03
**Domain:** Multi-cloud Python abstraction libraries vs. per-provider adapter pattern
**Confidence:** HIGH

---

## Summary

The question is whether the current per-provider `ProviderAdapter` pattern (one file per cloud vendor) can or should be replaced by a single universal adapter powered by a library like Apache Libcloud, Pulumi, or CloudBridge. The answer is: **the current per-provider pattern is already the right architecture for this use case**, and no viable universal library replaces it.

The fatal blocker is Hetzner. Apache Libcloud — the only multi-cloud Python library with real provider breadth — does not support Hetzner Cloud. A Hetzner PR (#1154) was opened in 2017 and closed without merging. As of Libcloud 3.9.0 (released February 9, 2026), Hetzner Cloud is still absent from the supported providers list. Since Hetzner is a current production provider in this project, any "universal" library would still require a custom per-provider adapter for Hetzner, defeating the purpose.

Beyond the Hetzner gap, the research revealed that universal abstraction libraries introduce unavoidable provider-specific configuration leakage (size names, image IDs, location identifiers all remain provider-specific strings), add `wait_until_running()` boilerplate that the current adapters already encapsulate, and carry their own maintenance risks (Libcloud issued a March 2025 call-for-maintainers post raising sustainability concerns). The current `ProviderAdapter` ABC with one file per vendor already implements the standard "Provider Adapter" design pattern used by CloudBridge itself. It is open/closed — new providers require no changes to existing code.

**Primary recommendation:** Keep the current per-provider adapter pattern. Do not replace it with Libcloud or any other universal library. The pattern is already the industry standard for this use case.

---

## Candidate Libraries Evaluated

### 1. Apache Libcloud

| Property | Finding | Confidence |
|----------|---------|-----------|
| Latest version | 3.9.0 (released February 9, 2026) | HIGH — PyPI |
| Python support | >=3.10 | HIGH — PyPI |
| Hetzner Cloud support | NOT SUPPORTED | HIGH — official supported providers list |
| Vultr support | Supported (v2 API default) | HIGH — official docs |
| DigitalOcean support | Supported | HIGH — official docs |
| Linode support | Supported | HIGH — official docs |
| Maintenance status | WARNING: March 2025 call-for-maintainers post, sustainability concerns | HIGH — official blog |

**Hetzner status detail:** A PR to add Hetzner Cloud was opened December 2017 and closed without merging (January 2018). No subsequent PR has been merged. The old Hetzner driver in Libcloud targets Hetzner Robot (bare metal/dedicated), not Hetzner Cloud. This is confirmed by the official supported providers page at https://libcloud.readthedocs.io/en/latest/supported_providers.html which lists no Hetzner Cloud entry.

**Abstraction quality issues discovered:**
- `create_node()` returns immediately — does NOT wait for running state. Caller must call `wait_until_running()` separately. The current adapters already handle this internally (polling loop built into `create_server()`).
- Vultr driver accepts SSH keys by **ID only** (`ex_ssh_key_ids` parameter). The current `VultrAdapter.register_ssh_key()` already returns a UUID — this would be compatible — but it's provider-specific behavior that leaks through.
- `create_node()` requires `NodeSize`, `NodeImage`, `NodeLocation` objects (not strings). Users must call `list_sizes()`, `list_images()`, `list_locations()` to get objects, then filter — adding 3 API calls per provisioning.
- Different drivers handle image/size parameters inconsistently: some accept string IDs, others require objects. EC2 driver issue #1419 documents this explicitly.
- Provider-specific parameters use `ex_` prefix and remain fully provider-specific. Moving to Libcloud does not eliminate provider-specific configuration.

### 2. CloudBridge

| Property | Finding | Confidence |
|----------|---------|-----------|
| Latest version | v3.2.0 (approximately September 2023) | MEDIUM — GitHub releases |
| Supported providers | AWS, Azure, GCP, OpenStack only | HIGH — official docs |
| Hetzner support | Not supported | HIGH — provider list |
| Vultr support | Not supported | HIGH — provider list |
| Maintenance status | Limited recent activity, 37 open issues, 3 open PRs | MEDIUM — GitHub |

CloudBridge does not support any of the providers used in this project. It targets AWS/Azure/GCP/OpenStack — the hyperscaler tier. It is not relevant to VPS-tier providers.

### 3. Pulumi Automation API

| Property | Finding | Confidence |
|----------|---------|-----------|
| Hetzner support | Yes (via hcloud Pulumi provider) | HIGH — Pulumi Registry |
| Vultr support | Yes (via Pulumi provider) | HIGH — Pulumi Registry |
| State management | Requires state backend (local file or remote) | HIGH — official docs |
| Overhead | Full IaC stack: state, stacks, workspaces, serialized infrastructure graph | HIGH — official docs |
| Appropriate for bot? | No — heavyweight for create/destroy operations | HIGH — architectural mismatch |

Pulumi's Automation API requires maintaining a state backend, stack management, and the full Pulumi execution model. A Telegram bot that creates one server, waits for it to boot, SSHs in to install Xray, and destroys the old server does not benefit from declarative infrastructure-as-code semantics. The IaC model assumes desired-state convergence; the VPN rotation workflow is imperative (provision-now, destroy-now). Pulumi's state management would add complexity without corresponding value.

### 4. Terraform via subprocess

Not evaluated in depth. Terraform is a CLI tool, not a Python library. Calling it via subprocess introduces: binary dependency management, HCL template rendering, state file management, plan/apply overhead, and no benefit over direct API calls for a simple create/destroy pattern. HashiCorp also sunset CDKTF (CDK for Terraform) on December 10, 2025 — it is now read-only. Not appropriate for this use case.

---

## Current Architecture Assessment

The existing architecture:

```python
class ProviderAdapter(ABC):
    def create_server(self, spec: ServerSpec) -> CreatedServer: ...
    def destroy_server(self, server_id: str) -> None: ...
    def get_server_ip(self, server_id: str) -> Optional[str]: ...
    def list_locations(self) -> list[LocationInfo]: ...
    def register_ssh_key(self, key_name: str, pub_key_text: str) -> str: ...

_REGISTRY = {"hetzner": HetznerAdapter, "vultr": VultrAdapter}
```

This IS the Provider Adapter design pattern as documented in Cloud Computing Patterns literature and implemented by CloudBridge itself. Key quality indicators:

| Criterion | Current Implementation | Assessment |
|-----------|----------------------|------------|
| Open/Closed | New provider = 1 file, 1 registry line | PASS |
| Provider isolation | Each adapter handles its own polling, error codes, SSH key format | PASS |
| Interface stability | `ServerSpec` / `CreatedServer` are provider-agnostic | PASS |
| Testability | Each adapter tested independently | PASS |
| Dependencies | Only vendor SDKs needed (`hcloud`, `vultr-python`) | PASS |

---

## Provider-Specific Quirks That Cannot Be Abstracted

These are the real-world differences that explain why universal abstraction layers remain leaky:

### Status Polling Differences
| Provider | Running Condition | Typical Boot Time | Polling |
|----------|-----------------|-------------------|---------|
| Hetzner | `server.status == "running"` | 20-60 seconds | Every 5s, max 30 attempts |
| Vultr | `status == "active" AND power_status == "running"` | 60-120 seconds | Every 10s, max 36 attempts |

Vultr requires TWO fields for running state. A universal library would need provider-specific state mapping anyway.

### SSH Key Identity
| Provider | Key Identified By | Idempotency Check | Return Value |
|----------|-----------------|------------------|-------------|
| Hetzner | Name OR fingerprint | Fingerprint (MD5 hex) | Key name |
| Vultr | Name OR UUID | Name match | Key UUID |

The return values differ in type (name string vs UUID). The current `register_ssh_key()` normalizes this at the adapter level.

### Server ID Types
| Provider | server_id Type | Notes |
|----------|---------------|-------|
| Hetzner | Integer | Must be cast to `int` for `get_by_id()` |
| Vultr | UUID string | Direct string pass-through |

### Image Specification
| Provider | Image Format | Example |
|----------|-------------|---------|
| Hetzner | Named string | `"ubuntu-24.04"` |
| Vultr | Numeric OS ID | `1743` (Ubuntu 24.04) |

### Server Type Naming
| Provider | Size Format | Smallest VPS |
|----------|------------|-------------|
| Hetzner | Named (cx22, cpx11) | cx22 (~4 EUR/mo) |
| Vultr | Named plan (vc2-1c-1gb) | vc2-1c-1gb (~6 USD/mo) |

All of these differences must be expressed in provider-specific configuration (`config.yaml`) regardless of the adapter pattern used. A universal library does not eliminate provider-specific configuration.

---

## Standard Stack (Current — Already Correct)

### Core Dependencies (Already in pyproject.toml)
| Library | Version | Purpose | Why Keep |
|---------|---------|---------|---------|
| `hcloud` | >=2.0 (latest: 2.16.0, March 2026) | Hetzner Cloud SDK | Official Hetzner SDK, actively maintained |
| `vultr-python` | >=1.0 | Vultr SDK | Provider-specific SDK |
| `paramiko` | >=3.0 | SSH execution | Required for Xray install, not cloud-specific |

### What NOT to Add
| Library | Verdict | Reason |
|---------|---------|--------|
| `apache-libcloud` | Do not add | Hetzner not supported; adds boilerplate without eliminating provider-specific code |
| `pulumi` | Do not add | IaC overhead inappropriate for imperative bot use case |
| `cloudbridge` | Do not add | Supports only AWS/Azure/GCP/OpenStack, not Hetzner or Vultr |

---

## Architecture Patterns

### Recommended: Current Per-Provider Adapter Pattern (Already Implemented)

```
src/providers/
├── base.py          # ProviderAdapter ABC, ServerSpec, CreatedServer, LocationInfo
├── __init__.py      # _REGISTRY, get_adapter()
├── hetzner.py       # HetznerAdapter — 100 lines, handles Hetzner quirks
├── vultr.py         # VultrAdapter — 71 lines, handles Vultr quirks
└── {new_provider}.py # Pattern: add here, add 1 line to _REGISTRY
```

**Adding a new provider correctly:**
1. Create `src/providers/{provider_name}.py`
2. Implement `ProviderAdapter` ABC (5 methods)
3. Add `"{provider_name}": ProviderClass` to `_REGISTRY` in `__init__.py`
4. No other files change

### Anti-Patterns to Avoid

- **Wrapping a universal library around an adapter:** Using Libcloud's Vultr driver inside `VultrAdapter` adds a translation layer with no benefit — it still requires the same provider-specific configuration and adds dependency on a library with sustainability concerns.
- **Subprocess Terraform:** Creates binary dependency, state management overhead, and HCL templating complexity for a use case that is 5 API calls total.
- **God adapter with provider branches:** A single adapter class with `if provider == "hetzner": ... elif provider == "vultr": ...` defeats the open/closed principle. The current registry pattern correctly avoids this.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| SSH command execution | Custom SSH client | `paramiko` (already in use) | Handles key formats, banners, retries |
| SSH key fingerprint computation | Custom MD5 hash | Already in `HetznerAdapter.register_ssh_key()` — keep as-is | Provider-specific, correctly isolated |
| Multi-cloud state polling | Generic polling abstraction | Per-provider polling in each adapter | Boot times and status fields differ per provider |

**Key insight:** For VPS provisioning with 5 operations (create, destroy, get IP, list locations, register SSH key), the abstraction cost of a universal library exceeds the benefit. Each adapter is ~70-100 lines. Adding a third provider costs ~70-100 lines — not hundreds.

---

## Common Pitfalls

### Pitfall 1: Assuming Libcloud Covers All Cloud Providers
**What goes wrong:** Developer assumes Apache Libcloud has breadth to handle all providers, adds it as a dependency, then discovers Hetzner requires a separate SDK anyway.
**Why it happens:** Libcloud's marketing ("50+ providers") refers mostly to legacy providers (AWS, Rackspace, etc.). Modern European VPS providers (Hetzner Cloud) are absent.
**How to avoid:** Always check the supported providers list before adopting a universal library. As of March 2026, Hetzner Cloud is not listed.
**Warning signs:** PR #1154 (Hetzner) was closed unmerged in 2018 and has not been revived.

### Pitfall 2: Assuming create_node() Blocks Until Running
**What goes wrong:** Developer uses Libcloud's `create_node()` expecting it to return a running server, immediately attempts SSH, fails.
**Why it happens:** `create_node()` returns immediately after the API call. The node is in `pending` state.
**How to avoid:** Always call `driver.wait_until_running([node])` after `create_node()`. The current custom polling loop already handles this per-provider.
**Warning signs:** SSH connection refused or timeout immediately after `create_node()`.

### Pitfall 3: Libcloud Size/Image Object Requirement
**What goes wrong:** Developer tries to pass `size="cx22"` string directly to `create_node()` in Libcloud; gets a TypeError or wrong behavior.
**Why it happens:** Libcloud's base API requires `NodeSize` and `NodeImage` objects, not strings. You must call `list_sizes()` and filter first. This adds 2 extra API calls per create operation.
**How to avoid:** The current pattern passes strings in `ServerSpec` and lets each adapter translate — simpler and more direct.

### Pitfall 4: Adopting Libcloud and Accepting Its Sustainability Risk
**What goes wrong:** Project takes on Libcloud as a core dependency; Libcloud enters Apache Attic (retirement); dependency goes unmaintained.
**Why it happens:** Libcloud published a "call-for-maintainers" post in March 2025, explicitly discussing the possibility of retirement. The project requires at least 3 active PMC members; it has struggled to meet this threshold.
**How to avoid:** Avoid taking a dependency on Libcloud for new projects. Native vendor SDKs (hcloud, vultr-python) are maintained by the cloud providers themselves and are far more likely to remain current.

### Pitfall 5: Pulumi State File Corruption in Bot Context
**What goes wrong:** Telegram bot creates servers, Pulumi state becomes inconsistent (crashed mid-apply, concurrent invocations), infrastructure orphaned.
**Why it happens:** Pulumi's state model is designed for declarative, single-operator workflows. A Telegram bot may have concurrent invocations or mid-operation crashes.
**How to avoid:** Do not use Pulumi for imperative, bot-driven provisioning. Direct API calls with explicit error handling (as in the current `rotation.py`) are more robust.

---

## State of the Art

| Old Approach | Current Approach | Verdict |
|--------------|------------------|---------|
| Apache Libcloud universal adapter | Per-provider SDK adapters | Per-provider is now preferred for VPS use cases |
| Terraform for provisioning | Direct API calls in Python | Direct API preferred for bot/programmatic use |
| CloudBridge for IaaS abstraction | N/A (hyperscaler-focused) | Not relevant for VPS tier |
| CDKTF (HashiCorp Python SDK) | Deprecated December 2025 | Do not use — archived |

**Deprecated/outdated:**
- CDKTF: Archived by HashiCorp on December 10, 2025. Do not adopt.
- CloudBridge 2.x: Last major release was 2.0 in 2019; v3.x has minimal activity. Not suitable for VPS providers.

---

## Open Questions

1. **Will additional providers be added beyond Hetzner and Vultr?**
   - What we know: The architecture supports this trivially (one file, one registry line)
   - What's unclear: If a provider is added that IS supported by Libcloud (e.g., DigitalOcean, Linode), is there value in using Libcloud for just that provider?
   - Recommendation: No. Libcloud's `create_node()` non-blocking behavior and object-not-string API surface means each Libcloud-based adapter would still need custom wrapping. Keep the direct SDK pattern.

2. **Should the project eventually need DigitalOcean or Linode support?**
   - What we know: Both have first-class Python SDKs (`python-digitalocean`, `linode-api4`)
   - What's unclear: Timing
   - Recommendation: When adding a new provider, use the vendor's official Python SDK, not Libcloud. Write a ~70-line adapter file.

---

## Recommendation: Evidence Summary

**Keep the current per-provider adapter pattern.** The evidence is decisive:

1. **Libcloud does not support Hetzner Cloud** — confirmed by official supported providers page (March 2026). A universal library that doesn't cover a current production provider is not universal.

2. **Provider-specific quirks cannot be abstracted away** — status polling conditions, SSH key identity formats, image/size naming, server ID types all differ per provider and must be expressed somewhere. The adapter layer is the correct place.

3. **Libcloud's maintenance status is concerning** — March 2025 post explicitly discussed retirement risk. Native vendor SDKs (hcloud v2.16.0 released March 2026 by Hetzner themselves) are actively maintained by providers.

4. **The current pattern is already optimal** — 70-100 lines per provider, fully isolated, open/closed, tested independently. No architectural improvement is available.

5. **Pulumi and Terraform are wrong-shaped tools** — IaC tools assume declarative desired-state; this project uses imperative provisioning (create now, destroy later). State management would add risk with no benefit.

---

## Sources

### Primary (HIGH confidence)
- https://libcloud.readthedocs.io/en/latest/supported_providers.html — Confirmed Hetzner Cloud absent from supported providers list (Apache Libcloud 3.9.0)
- https://libcloud.apache.org/blog/2025/03/19/call-to-action-the-future-of-libcloud.html — Official Libcloud sustainability concerns blog post, March 2025
- https://pypi.org/project/apache-libcloud/ — Version 3.9.0, released February 9, 2026; Python >=3.10 required
- https://hcloud-python.readthedocs.io/en/stable/ — hcloud v2.16.0 (March 2026), official Hetzner SDK, actively maintained
- https://libcloud.readthedocs.io/en/latest/compute/api.html — Confirmed create_node() non-blocking, requires NodeSize/NodeImage objects not strings

### Secondary (MEDIUM confidence)
- https://libcloud.readthedocs.io/en/latest/_modules/libcloud/compute/drivers/vultr.html — VultrNodeDriverV2 implementation: returns immediately, accepts `ex_ssh_key_ids` by UUID
- https://github.com/apache/libcloud/pull/1154 — Hetzner PR closed without merge (opened Dec 2017, closed Jan 2018)
- https://github.com/CloudVE/cloudbridge — CloudBridge supports AWS/Azure/GCP/OpenStack only; v3.2.0 last release ~Sep 2023
- https://www.pulumi.com/docs/iac/automation-api/ — Pulumi Automation API requires state backend management

### Tertiary (LOW confidence — for context only)
- https://medium.com/@anthonypjshaw/multi-cloud-what-are-the-options-part-1-low-level-abstraction-libraries-ce500f29120f — Multi-cloud abstraction comparison (403 on fetch, used search summary only)

---

## Metadata

**Confidence breakdown:**
- Hetzner-not-in-Libcloud claim: HIGH — verified directly on official Libcloud supported providers page
- Libcloud maintenance concern: HIGH — official blog post
- Vultr driver behavior: HIGH — read driver source code directly
- CloudBridge provider coverage: HIGH — official docs
- Pulumi overhead assessment: MEDIUM — based on official docs + architectural reasoning
- Per-provider adapter as industry standard: MEDIUM — CloudBridge paper, Cloud Computing Patterns documentation

**Research date:** 2026-03-03
**Valid until:** 2026-09-03 (6 months — stable topic; check Libcloud for Hetzner addition if re-evaluating)
