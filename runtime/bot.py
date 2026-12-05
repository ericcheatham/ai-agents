"""Telegram bot: answers only your chat. /status and /report for now."""
from __future__ import annotations

import logging
import os
from pathlib import Path

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from runtime.messages import format_report, format_status, is_allowed
from runtime.runner import describe_error, run_fitness
from tools.quickcoach.run import run as quickcoach_run
from tools.quickcoach.snapshot import latest_snapshot

log = logging.getLogger("bot")
HELP = "Fitness bot\n/status: last QuickCoach read\n/report: read QuickCoach and analyze what changed"


def _chat_id() -> str | None:
    return os.environ.get("TELEGRAM_CHAT_ID")


def _data_dir() -> Path:
    return Path(os.environ.get("DATA_DIR", "data")) / "quickcoach"


async def _allowed(update: Update) -> bool:
    chat = update.effective_chat
    if is_allowed(chat.id, _chat_id()):
        return True
    if not _chat_id():
        # Setup mode only: tell you your chat ID so you can lock the bot to it.
        await update.effective_message.reply_text(
            f"Setup mode. Your chat ID is {chat.id}. Put it in TELEGRAM_CHAT_ID and restart.")
    else:
        log.warning("ignored message from chat %s", chat.id)
    return False


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if await _allowed(update):
        await update.effective_message.reply_text(HELP)


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if await _allowed(update):
        await update.effective_message.reply_text(format_status(latest_snapshot(_data_dir())))


async def report(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _allowed(update):
        return
    msg = update.effective_message
    url = os.environ.get("QUICKCOACH_URL")
    if not url:
        await msg.reply_text("QUICKCOACH_URL isn't set.")
        return
    await msg.reply_text("Reading QuickCoach… (about a minute)")
    await update.effective_chat.send_action(ChatAction.TYPING)
    try:
        out = await quickcoach_run(url, _data_dir())
    except Exception as e:  # keep the bot alive; tell you what broke
        log.exception("report failed")
        await msg.reply_text(f"Report failed: {type(e).__name__}: {e}"[:500])
        return
    if out is None:
        await msg.reply_text("QuickCoach read looked incomplete. Kept the last good snapshot. Try again.")
        return
    result, snap = out
    plain = format_report(result, plan_count=len(snap["plans"]))
    await msg.reply_text("Got it. Analyzing…")
    await update.effective_chat.send_action(ChatAction.TYPING)
    snapshot_path = str(sorted(_data_dir().glob("*.json"))[-1])
    try:
        text, cost = await run_fitness(result, snapshot_path)
    except Exception as e:
        log.exception("fitness agent failed")
        text, cost = None, 0.0
        plain += f"\n\n(Analysis failed: {describe_error(e)})"
    if text is None:
        await _send_long(msg, plain if "Analysis failed" in plain else plain + "\n\n(Analysis unavailable.)")
        return
    await _send_long(msg, f"{text}\n\n— ${cost:.3f}")


async def _send_long(msg, text: str) -> None:
    for i in range(0, len(text), 4000):  # Telegram caps messages at 4096 chars
        await msg.reply_text(text[i:i + 4000])


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # its logs include the bot token in URLs
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN isn't set. Add it to .env in the repo root.")
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler(["start", "help"], help_cmd))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("report", report))
    app.add_handler(MessageHandler(filters.ALL, help_cmd))
    app.run_polling(drop_pending_updates=True)
