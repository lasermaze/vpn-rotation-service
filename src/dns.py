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


def update_xdns_records(cf_config: CloudflareConfig, vpn_config, new_ip: str) -> None:
    """
    Create or update DNS records required for XDNS tunnel operation.

    For xdns_domain "t.silverglass.live":
      - A record: ns.silverglass.live -> new_ip (NS hostname)
      - NS record: t.silverglass.live -> ns.silverglass.live

    The NS hostname is derived by replacing the first label of xdns_domain with "ns".
    A records are always created/updated to point to the current server IP.
    NS records are only created if they don't already exist (they don't change on rotation).

    This is a blocking function — callers must use asyncio.to_thread.

    Args:
        cf_config: Cloudflare credentials and zone details.
        vpn_config: VPN config with xdns_domain field.
        new_ip: The new IPv4 address for the NS hostname A record.
    """
    xdns_domain = vpn_config.xdns_domain
    # Derive NS hostname: "t.silverglass.live" -> "ns.silverglass.live"
    parts = xdns_domain.split(".", 1)
    ns_hostname = "ns." + parts[1] if len(parts) > 1 else "ns." + xdns_domain

    client = Cloudflare(api_token=cf_config.api_key)

    logger.info(
        "XDNS: setting up DNS records for %s (ns=%s, ip=%s)",
        xdns_domain, ns_hostname, new_ip,
    )

    # Fetch all records in the zone
    records = list(client.dns.records.list(zone_id=cf_config.zone_id))

    # --- A record for NS hostname ---
    existing_a_id: Optional[str] = None
    for record in records:
        if record.name == ns_hostname and record.type == "A":
            existing_a_id = record.id
            break

    if existing_a_id is not None:
        client.dns.records.update(
            zone_id=cf_config.zone_id,
            dns_record_id=existing_a_id,
            type="A",
            name=ns_hostname,
            content=new_ip,
            ttl=60,
        )
        logger.info("XDNS: updated A record %s -> %s", ns_hostname, new_ip)
    else:
        client.dns.records.create(
            zone_id=cf_config.zone_id,
            type="A",
            name=ns_hostname,
            content=new_ip,
            ttl=60,
        )
        logger.info("XDNS: created A record %s -> %s", ns_hostname, new_ip)

    # --- NS record for xdns_domain ---
    ns_exists = False
    for record in records:
        if record.name == xdns_domain and record.type == "NS":
            # Check if it already points to our NS hostname
            if getattr(record, "content", None) == ns_hostname:
                ns_exists = True
                break

    if not ns_exists:
        client.dns.records.create(
            zone_id=cf_config.zone_id,
            type="NS",
            name=xdns_domain,
            content=ns_hostname,
            ttl=60,
        )
        logger.info("XDNS: created NS record %s -> %s", xdns_domain, ns_hostname)
    else:
        logger.info("XDNS: NS record %s -> %s already exists", xdns_domain, ns_hostname)
