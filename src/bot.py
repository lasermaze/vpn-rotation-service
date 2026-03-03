from __future__ import annotations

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
                "/status — Show server status"
            )
            await update.message.reply_text(user_section + admin_section)
        else:
            await update.message.reply_text(user_section)
    return handler


def make_status_handler(config: Config):
    """Factory: returns a /status handler (admin only) that captures config."""
    async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        user_id = update.effective_user.id
        if not is_allowed(user_id, config):
            return
        if not is_admin(user_id, config):
            await update.message.reply_text("This command is for admin only.")
            return
        await update.message.reply_text("Server status: [not yet implemented]")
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
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, make_message_handler(config))
    )

    app.run_polling()
