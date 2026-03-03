from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from src.config import Config
from src.state import load_state, save_state
from src.rotation import rotate
from src.dns import update_dns
from src.vless import build_vless_uri

logger = logging.getLogger(__name__)


def is_allowed(user_id: int, config: Config) -> bool:
    """Return True if user_id is in allowed_user_ids OR equals admin_user_id."""
    return user_id == config.telegram.admin_user_id or user_id in config.telegram.allowed_user_ids


def is_admin(user_id: int, config: Config) -> bool:
    """Return True if user_id equals admin_user_id."""
    return user_id == config.telegram.admin_user_id


def make_start_handler(config: Config):
    """Factory: returns a /start handler that captures config."""
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not is_allowed(update.effective_user.id, config):
            return
        await update.message.reply_text(
            "VPN bot active. Use /help to see available commands."
        )
    return handler


def make_help_handler(config: Config):
    """Factory: returns a /help handler that captures config."""
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user_id = update.effective_user.id
        if not is_allowed(user_id, config):
            return
        user_section = (
            "Available commands:\n"
            "/start — Check that the bot is active\n"
            "/help  — Show this help message"
        )
        if is_admin(user_id, config):
            admin_section = (
                "\n\nAdmin commands:\n"
                "/status — Show server status\n"
                "/rotate — Rotate to a new server"
            )
            await update.message.reply_text(user_section + admin_section)
        else:
            await update.message.reply_text(user_section)
    return handler


def make_status_handler(config: Config):
    """Factory: returns a /status handler (admin only) showing real server state."""
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user_id = update.effective_user.id
        if not is_allowed(user_id, config):
            return
        if not is_admin(user_id, config):
            await update.message.reply_text("This command is for admin only.")
            return
        state = load_state(config.state_file)
        if state is None:
            await update.message.reply_text(
                "No server state on record. Use /rotate to provision the first server."
            )
        else:
            await update.message.reply_text(
                f"Current server:\n"
                f"  IP: {state.current_ip}\n"
                f"  Provider: {state.current_provider}\n"
                f"  Location: {state.current_location}\n"
                f"  Server ID: {state.current_server_id}\n"
                f"  Queue slot: {state.queue_index} "
                f"({config.rotation_queue[state.queue_index]})"
            )
    return handler


def make_rotate_handler(config: Config):
    """
    Factory: returns a /rotate handler (admin only) that triggers server rotation.

    Responds immediately ("Rotation started..."), runs rotate() as a background task,
    then sends a completion message with the new IP when done.
    """
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user_id = update.effective_user.id
        if not is_allowed(user_id, config):
            return
        if not is_admin(user_id, config):
            await update.message.reply_text("This command is for admin only.")
            return

        current_state = load_state(config.state_file)
        await update.message.reply_text(
            "Rotation started. This takes 2-5 minutes. I'll message you when done."
        )

        async def _do_rotate():
            try:
                new_state = await rotate(config, current_state)
                save_state(new_state, config.state_file)

                # DNS-01: Update Cloudflare A record to new server IP
                await asyncio.to_thread(update_dns, config.cloudflare, new_state.current_ip)

                # CFG-01, CFG-02: Build vless:// URI and broadcast to all registered users
                vless_uri = build_vless_uri(config.vpn)
                all_user_ids = list(config.telegram.allowed_user_ids) + [config.telegram.admin_user_id]
                message = (
                    f"Rotation complete. New server ready.\n\n"
                    f"Your new VPN connection:\n"
                    f"`{vless_uri}`"
                )
                for user_id in all_user_ids:
                    try:
                        await context.bot.send_message(chat_id=user_id, text=message, parse_mode="Markdown")
                    except Exception as send_exc:
                        logger.warning("Failed to send vless to user %s: %s", user_id, send_exc)

            except Exception as exc:
                logger.exception("Rotation failed: %s", exc)
                await update.message.reply_text(f"Rotation failed: {exc}")

        asyncio.create_task(_do_rotate())

    return handler


def make_message_handler(config: Config):
    """Factory: returns a text message handler that captures config."""
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not is_allowed(update.effective_user.id, config):
            return
        await update.message.reply_text("Use /help to see available commands.")
    return handler


def run_bot(config: Config) -> None:
    """Build the Application, register handlers, and start polling (blocking)."""
    app = ApplicationBuilder().token(config.telegram.bot_token).build()

    app.add_handler(CommandHandler("start", make_start_handler(config)))
    app.add_handler(CommandHandler("help", make_help_handler(config)))
    app.add_handler(CommandHandler("status", make_status_handler(config)))
    app.add_handler(CommandHandler("rotate", make_rotate_handler(config)))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, make_message_handler(config))
    )

    app.run_polling()
