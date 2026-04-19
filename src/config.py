from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Optional, Set

import yaml
from pydantic import BaseModel, field_validator, model_validator


class LocationConfig(BaseModel):
    id: str
    name: str
    server_type: str


class ProviderConfig(BaseModel):
    enabled: bool = True
    api_key: str
    locations: List[LocationConfig]
    image: str
    ssh_key_name: str

    @property
    def location_ids(self) -> Set[str]:
        return {loc.id for loc in self.locations}


class VpnConfig(BaseModel):
    uuid: str
    reality_private_key: str
    reality_public_key: str = ""
    reality_short_id: str
    reality_sni: List[str]
    domain: str
    port: int = 8443
    transport: str = "xhttp"
    xray_min_version: str = "v26.3.27"
    # Fallback transport fields (XDNS / XICMP emergency tunneling)
    xdns_enabled: bool = False
    xdns_domain: str = ""        # e.g., "t.silverglass.live"
    xicmp_enabled: bool = False
    xicmp_id: int = 0            # ICMP echo identifier, 0 = random
    mkcp_password: str = ""      # mKCP AES-128-GCM encryption password

    @field_validator("uuid")
    @classmethod
    def uuid_not_empty(cls, v: str) -> str:
        if not v or v.startswith("YOUR_"):
            raise ValueError("vpn.uuid must be set to a real UUID")
        return v

    @field_validator("reality_sni", mode="before")
    @classmethod
    def normalize_sni(cls, v):
        if isinstance(v, str):
            return [v]
        return v

    @model_validator(mode="after")
    def validate_xdns_domain(self) -> "VpnConfig":
        """XDNS requires a domain with NS records to function."""
        if self.xdns_enabled and not self.xdns_domain:
            raise ValueError(
                "xdns_domain must be set when xdns_enabled is True "
                "(XDNS requires a domain with NS records)"
            )
        return self


class CloudflareConfig(BaseModel):
    api_key: str
    zone_id: str
    record_name: str

    @field_validator("api_key", "zone_id")
    @classmethod
    def not_placeholder(cls, v: str) -> str:
        if v.startswith("YOUR_"):
            raise ValueError(f"Cloudflare field must be set (got placeholder: {v!r})")
        return v


class TelegramConfig(BaseModel):
    bot_token: str
    admin_user_id: int
    allowed_user_ids: List[int] = []

    @field_validator("bot_token")
    @classmethod
    def token_not_placeholder(cls, v: str) -> str:
        if v.startswith("YOUR_"):
            raise ValueError("telegram.bot_token must be set")
        return v


class Config(BaseModel):
    providers: Dict[str, ProviderConfig]
    rotation_queue: List[str]
    vpn: VpnConfig
    cloudflare: CloudflareConfig
    telegram: TelegramConfig
    state_file: str = "state.json"

    @model_validator(mode="after")
    def validate_rotation_queue(self) -> "Config":
        """Every rotation_queue entry must resolve to a known provider and location."""
        for slot in self.rotation_queue:
            if ":" not in slot:
                raise ValueError(
                    f"rotation_queue entry {slot!r} must be in 'provider:location_id' format"
                )
            provider_name, location_id = slot.split(":", 1)
            if provider_name not in self.providers:
                raise ValueError(
                    f"rotation_queue entry {slot!r} references unknown provider {provider_name!r}. "
                    f"Known providers: {list(self.providers)}"
                )
            provider = self.providers[provider_name]
            if location_id not in provider.location_ids:
                raise ValueError(
                    f"rotation_queue entry {slot!r}: location {location_id!r} not defined "
                    f"under providers.{provider_name}.locations. "
                    f"Known locations: {sorted(provider.location_ids)}"
                )
        return self


def load_config(config_path: str = "config.yaml") -> Config:
    """
    Load and validate the VPN rotation config file.

    Args:
        config_path: Path to config.yaml. Defaults to config.yaml in current directory.

    Returns:
        Validated Config object.

    Raises:
        FileNotFoundError: If config file does not exist.
        ValueError: If required fields are missing or invalid.
    """
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path.resolve()}")

    with path.open() as f:
        raw = yaml.safe_load(f)

    if raw is None:
        raise ValueError(f"Config file {path} is empty")

    try:
        return Config.model_validate(raw)
    except Exception as exc:
        raise ValueError(f"Config validation failed: {exc}") from exc
