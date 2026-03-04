"""Unit tests for Phase 5 user report handlers (RPT-01 through RPT-04)."""
from unittest.mock import AsyncMock, MagicMock, patch

import asyncio
import pytest

from src.bot import (
    CANCEL_CALLBACK,
    CONFIRM_CALLBACK,
    _make_rotation_task,
    make_report_callback_handler,
    make_report_handler,
)
import src.bot as bot_module


# ---------------------------------------------------------------------------
# Helper factories
# ---------------------------------------------------------------------------

def make_config_mock():
    """Build a minimal Config-like mock for bot handler tests."""
    config = MagicMock()
    config.telegram.admin_user_id = 999
    config.telegram.allowed_user_ids = [111, 222]
    config.telegram.bot_token = "token123"
    config.state_file = "state.json"
    return config


def make_update(user_id: int):
    """Mock Update with a message (for command handlers)."""
    update = MagicMock()
    update.effective_user.id = user_id
    update.message.reply_text = AsyncMock()
    return update


def make_callback_update(user_id: int, callback_data: str):
    """Mock Update with a callback_query (for InlineKeyboard callbacks)."""
    update = MagicMock()
    query = MagicMock()
    query.from_user.id = user_id
    query.data = callback_data
    query.answer = AsyncMock()
    query.edit_message_text = AsyncMock()
    update.callback_query = query
    return update


def make_context():
    """Mock handler context with an async-capable bot."""
    context = MagicMock()
    context.bot.send_message = AsyncMock()
    return context


# ---------------------------------------------------------------------------
# Test 1 — RPT-01 access: regular allowed user can invoke /report
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_report_accessible_to_allowed_user():
    """Regular allowed user (not admin) should receive a reply from /report."""
    config = make_config_mock()
    update = make_update(user_id=111)  # in allowed_user_ids, not admin
    context = make_context()

    handler = make_report_handler(config)
    await handler(update, context)

    update.message.reply_text.assert_called_once()


# ---------------------------------------------------------------------------
# Test 2 — RPT-01 blocked: unknown user gets no response
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_report_blocked_for_unknown_user():
    """User not in allowed_user_ids and not admin should be silently ignored."""
    config = make_config_mock()
    update = make_update(user_id=888)  # not in allowed list, not admin
    context = make_context()

    handler = make_report_handler(config)
    await handler(update, context)

    update.message.reply_text.assert_not_called()


# ---------------------------------------------------------------------------
# Test 3 — RPT-02 inline keyboard: reply includes reply_markup
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_report_sends_inline_keyboard():
    """The /report reply must include an InlineKeyboardMarkup (reply_markup kwarg)."""
    config = make_config_mock()
    update = make_update(user_id=111)
    context = make_context()

    handler = make_report_handler(config)
    await handler(update, context)

    call_kwargs = update.message.reply_text.call_args.kwargs
    assert call_kwargs.get("reply_markup") is not None


# ---------------------------------------------------------------------------
# Test 4 — RPT-02+RPT-03 confirm: broadcasts in-progress to all users
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_confirm_callback_broadcasts_in_progress():
    """
    On CONFIRM_CALLBACK, send_message must be called for every registered user
    (allowed_user_ids + admin) with a progress-related message.
    edit_message_text must also be called once to remove the buttons.
    """
    config = make_config_mock()
    update = make_callback_update(user_id=111, callback_data=CONFIRM_CALLBACK)
    context = make_context()

    with patch("src.bot.asyncio.create_task"):
        handler = make_report_callback_handler(config)
        await handler(update, context)

    calls = context.bot.send_message.call_args_list
    notified_ids = {c.kwargs["chat_id"] for c in calls}
    assert 111 in notified_ids
    assert 222 in notified_ids
    assert 999 in notified_ids

    # Each broadcast message must mention "progress" (case-insensitive)
    for call in calls:
        text = call.kwargs.get("text", "")
        assert "progress" in text.lower(), f"Expected 'progress' in message text, got: {text!r}"

    update.callback_query.edit_message_text.assert_called_once()


# ---------------------------------------------------------------------------
# Test 5 — RPT-02 cancel: edits message; no rotation, no broadcast
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_cancel_callback_no_rotation():
    """
    On CANCEL_CALLBACK, edit_message_text should be called with cancellation text,
    and send_message (broadcast) must NOT be called.
    """
    config = make_config_mock()
    update = make_callback_update(user_id=111, callback_data=CANCEL_CALLBACK)
    context = make_context()

    with patch("src.bot.asyncio.create_task") as mock_create_task:
        handler = make_report_callback_handler(config)
        await handler(update, context)

    query = update.callback_query
    query.edit_message_text.assert_called_once()
    cancel_text = query.edit_message_text.call_args.args[0] if query.edit_message_text.call_args.args else query.edit_message_text.call_args.kwargs.get("text", "")
    assert "cancel" in cancel_text.lower(), f"Expected 'cancel' in edit text, got: {cancel_text!r}"

    context.bot.send_message.assert_not_called()
    mock_create_task.assert_not_called()


# ---------------------------------------------------------------------------
# Test 6 — RPT-04 rotation task: asyncio.create_task called on confirm
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_confirm_callback_launches_rotation_task():
    """On CONFIRM_CALLBACK, asyncio.create_task must be called once (background rotation)."""
    config = make_config_mock()
    update = make_callback_update(user_id=111, callback_data=CONFIRM_CALLBACK)
    context = make_context()

    with patch("src.bot.asyncio.create_task") as mock_create_task:
        handler = make_report_callback_handler(config)
        await handler(update, context)

    assert mock_create_task.called, "asyncio.create_task was not called — rotation task not dispatched"


# ---------------------------------------------------------------------------
# Test 7 — Concurrency guard: second rotation trigger dropped when lock held
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_second_rotation_dropped_when_lock_held():
    """
    If _rotation_lock is already held, _make_rotation_task must return early
    without calling rotate() and must send the admin an 'already in progress' notice.
    """
    config = make_config_mock()
    context = make_context()

    with patch("src.rotation.rotate") as mock_rotate:
        # Hold the lock for the duration of the test
        async with bot_module._rotation_lock:
            await _make_rotation_task(config, context)

        # rotate() must not have been called
        mock_rotate.assert_not_called()

    # Admin must receive the "already in progress" notice
    assert context.bot.send_message.called, "Admin should be notified that rotation is already in progress"
    sent_texts = [call.kwargs.get("text", "") for call in context.bot.send_message.call_args_list]
    assert any("already in progress" in t.lower() for t in sent_texts), (
        f"Expected 'already in progress' in admin message, got: {sent_texts}"
    )
