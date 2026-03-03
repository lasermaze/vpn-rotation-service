"""
Cloudflare DNS A record updater.

update_dns() is a blocking function — callers must wrap it in asyncio.to_thread
to avoid blocking the event loop (same pattern as HetznerAdapter calls in rotation.py).

Sets TTL=60 on every update per DNS-02.
"""
from __future__ import annotations

import logging
from typing import Optional

from cloudflare import Cloudflare

from src.config import CloudflareConfig

logger = logging.getLogger(__name__)


def update_dns(cf_config: CloudflareConfig, new_ip: str) -> None:
    """
    Find the A record for cf_config.record_name in the Cloudflare zone and update
    it to point to new_ip with TTL=60 (DNS-01, DNS-02).

    Args:
        cf_config: Cloudflare credentials and zone details.
        new_ip: The new IPv4 address to set on the A record.

    Raises:
        RuntimeError: If no A record matching record_name is found in the zone.
    """
    client = Cloudflare(api_token=cf_config.api_key)

    logger.info(
        "DNS: updating A record %s -> %s (ttl=60)",
        cf_config.record_name,
        new_ip,
    )

    record_id: Optional[str] = None
    for record in client.dns.records.list(zone_id=cf_config.zone_id):
        if record.name == cf_config.record_name and record.type == "A":
            record_id = record.id
            break

    if record_id is None:
        raise RuntimeError(
            f"DNS A record not found: {cf_config.record_name!r} in zone {cf_config.zone_id!r}"
        )

    client.dns.records.update(
        zone_id=cf_config.zone_id,
        dns_record_id=record_id,
        type="A",
        name=cf_config.record_name,
        content=new_ip,
        ttl=60,
    )

    logger.info("DNS: update complete for %s", cf_config.record_name)
