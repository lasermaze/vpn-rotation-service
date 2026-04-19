#!/usr/bin/env python3
"""One-off rotation script: provision new server, install Xray, update DNS."""
import asyncio
import logging

from src.config import load_config
from src.dns import update_dns
from src.rotation import rotate
from src.state import load_state, save_state
from src.vless import build_vless_uri

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)


async def main():
    config = load_config("config.yaml")
    state = load_state(config.state_file)
    warnings = []

    print(f"\n=== Current state ===")
    if state:
        print(f"  Provider: {state.current_provider}")
        print(f"  Location: {state.current_location}")
        print(f"  IP:       {state.current_ip}")
        print(f"  Queue idx: {state.queue_index}")
    else:
        print("  No existing state (first rotation)")

    print(f"\n=== Starting rotation ===\n")
    new_state = await rotate(config, state, warnings)

    print(f"\n=== Rotation complete ===")
    print(f"  Provider: {new_state.current_provider}")
    print(f"  Location: {new_state.current_location}")
    print(f"  IP:       {new_state.current_ip}")
    print(f"  Server ID: {new_state.current_server_id}")

    # Save state
    save_state(new_state, config.state_file)
    print(f"\n  State saved to {config.state_file}")

    # Update DNS
    print(f"\n=== Updating DNS ===")
    update_dns(config.cloudflare, new_state.current_ip)
    print(f"  DNS updated: {config.cloudflare.record_name} -> {new_state.current_ip}")

    # Show VLESS URI
    uri = build_vless_uri(config.vpn, current_sni=new_state.current_sni)
    print(f"\n=== VLESS URI ===\n{uri}\n")

    if warnings:
        print("=== Warnings ===")
        for w in warnings:
            print(f"  - {w}")


if __name__ == "__main__":
    asyncio.run(main())
