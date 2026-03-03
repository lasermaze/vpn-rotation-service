#!/usr/bin/env python3
"""Entry point for the VPN rotation Telegram bot."""
from __future__ import annotations

import logging
import sys

from src.config import load_config
from src.bot import run_bot


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    try:
        config = load_config("config.yaml")
    except (FileNotFoundError, ValueError) as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        sys.exit(1)
    run_bot(config)


if __name__ == "__main__":
    main()
