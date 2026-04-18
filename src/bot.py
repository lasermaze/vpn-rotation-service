from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from src.config import Config
from src.state import load_state, save_state
from src.rotation import rotate
from src.dns import update_dns, update_xdns_records
from src.vless import build_vless_uri, build_vless_xdns_uri, build_vless_xicmp_uri

logger = logging.getLogger(__name__)

_rotation_lock = asyncio.Lock()

CONFIRM_CALLBACK = "report:confirm"
CANCEL_CALLBACK = "report:cancel"


def is_allowed(user_id: int, config: Config) -> bool:
    """Return True if user_id is in allowed_user_ids OR equals admin_user_id."""
    return user_id == config.telegram.admin_user_id or user_id in config.telegram.allowed_user_ids


def is_admin(user_id: int, config: Config) -> bool:
    """Return True if user_id equals admin_user_id."""
    return user_id == config.telegram.admin_user_id


async def _make_rotation_task(config: Config, context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Shared rotation coroutine: rotate server, update DNS, broadcast vless:// URI to all users.

    On error: log exception and notify admin via send_message.
    Intended to be wrapped in asyncio.create_task() by callers.
    """
    if _rotation_lock.locked():
        logger.warning("Rotation already in progress — ignoring duplicate trigger.")
        try:
            await context.bot.send_message(
                chat_id=config.telegram.admin_user_id,
                text="Rotation already in progress — request ignored.",
            )
        except Exception:
            pass
        return

    async with _rotation_lock:
        try:
            current_state = load_state(config.state_file)
            slot_warnings: list = []
            new_state = await rotate(config, current_state, warnings=slot_warnings)
            save_state(new_state, config.state_file)

            if slot_warnings:
                warning_text = "Rotation completed with warnings:\n" + "\n".join(
                    f"- {w}" for w in slot_warnings
                )
                try:
                    await context.bot.send_message(
                        chat_id=config.telegram.admin_user_id,
                        text=warning_text,
                    )
                except Exception as notify_exc:
                    logger.warning("Failed to send slot warnings to admin: %s", notify_exc)

            # DNS-01: Update Cloudflare A record to new server IP
            await asyncio.to_thread(update_dns, config.cloudflare, new_state.current_ip)

            # XDNS: Create/update NS and A records for DNS tunnel subdomain
            if config.vpn.xdns_enabled:
                await asyncio.to_thread(
                    update_xdns_records, config.cloudflare, config.vpn, new_state.current_ip
                )

            # CFG-01, CFG-02: Build vless:// URI and broadcast to all registered users
            vless_uri = build_vless_uri(config.vpn, current_sni=new_state.current_sni)

            # Build broadcast message with primary + fallback URIs
            message = (
                f"Rotation complete. New server ready.\n\n"
                f"Primary connection (XHTTP+Reality):\n"
                f"`{vless_uri}`"
            )

            if config.vpn.xdns_enabled:
                xdns_uri = build_vless_xdns_uri(config.vpn, new_state.current_ip)
                message += (
                    f"\n\nEmergency fallback (XDNS - slow but hard to block):\n"
                    f"`{xdns_uri}`"
                )

            if config.vpn.xicmp_enabled:
                xicmp_uri = build_vless_xicmp_uri(config.vpn, new_state.current_ip)
                message += (
                    f"\n\nEmergency fallback (XICMP - very slow, last resort):\n"
                    f"`{xicmp_uri}`"
                )

            all_user_ids = list(config.telegram.allowed_user_ids) + [config.telegram.admin_user_id]
            for user_id in all_user_ids:
                try:
                    await context.bot.send_message(chat_id=user_id, text=message, parse_mode="Markdown")
                except Exception as send_exc:
                    logger.warning("Failed to send vless to user %s: %s", user_id, send_exc)

        except Exception as exc:
            logger.exception("Rotation failed: %s", exc)
            try:
                await context.bot.send_message(
                    chat_id=config.telegram.admin_user_id,
                    text=f"Rotation failed: {exc}",
                )
            except Exception as notify_exc:
                logger.warning("Failed to notify admin of rotation failure: %s", notify_exc)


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
            "/help  — Show this help message\n"
            "/report — Report a VPN outage and request rotation"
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

    Responds immediately ("Rotation started..."), runs rotation as a background task,
    then sends a completion message with the new vless:// URI when done.
    """
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user_id = update.effective_user.id
        if not is_allowed(user_id, config):
            return
        if not is_admin(user_id, config):
            await update.message.reply_text("This command is for admin only.")
            return

        await update.message.reply_text(
            "Rotation started. This takes 2-5 minutes. I'll message you when done."
        )
        asyncio.create_task(_make_rotation_task(config, context))

    return handler


def make_report_handler(config: Config):
    """
    Factory: returns a /report handler available to all registered users.

    Sends an inline keyboard asking the user to confirm or cancel rotation.
    """
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user_id = update.effective_user.id
        if not is_allowed(user_id, config):
            return
        keyboard = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("Yes, rotate now", callback_data=CONFIRM_CALLBACK),
                InlineKeyboardButton("Cancel", callback_data=CANCEL_CALLBACK),
            ]
        ])
        await update.message.reply_text(
            "VPN not working? Tap 'Yes' to rotate to a new server. This takes 2\u20135 minutes.",
            reply_markup=keyboard,
        )
    return handler


def make_report_callback_handler(config: Config):
    """
    Factory: returns a CallbackQueryHandler callback for the /report inline keyboard.

    - CONFIRM_CALLBACK: broadcasts "Rotation in progress" to all users, then starts rotation.
    - CANCEL_CALLBACK: replaces prompt with cancellation acknowledgement.
    """
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.callback_query
        if not is_allowed(query.from_user.id, config):
            await query.answer()
            return

        await query.answer()

        if query.data == CONFIRM_CALLBACK:
            await query.edit_message_text("Confirmed. Starting rotation...")

            all_user_ids = list(config.telegram.allowed_user_ids) + [config.telegram.admin_user_id]
            for user_id in all_user_ids:
                try:
                    await context.bot.send_message(
                        chat_id=user_id,
                        text="Rotation in progress. Expect 2\u20135 minutes.",
                    )
                except Exception as send_exc:
                    logger.warning("Failed to send in-progress notice to user %s: %s", user_id, send_exc)

            asyncio.create_task(_make_rotation_task(config, context))

        elif query.data == CANCEL_CALLBACK:
            await query.edit_message_text("Cancelled. No changes made.")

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
    app.add_handler(CommandHandler("report", make_report_handler(config)))
    app.add_handler(CallbackQueryHandler(make_report_callback_handler(config)))
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, make_message_handler(config))
    )

    app.run_polling()
