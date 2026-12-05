"""Telegram bot: answers only your chat. /status and /report for now."""
from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from runtime.messages import config_summary, format_progress, format_report, format_status, format_tr, is_allowed, logged_value, parse_tr
from runtime.runner import describe_error, run_fitness, run_status, strava_enabled
from datetime import date, datetime

from tools.fitness.context import build_context
from tools.fitness.estimate import estimate, fit
from tools.fitness.history import load_store, merge_summary, save_store
from tools.fitness.notes import Note, append_note, load_notes
from tools.garmin.week import read_week
from tools.quickcoach.run import run as quickcoach_run
from tools.quickcoach.snapshot import latest_snapshot

log = logging.getLogger("bot")
HELP = ("Fitness bot\n/status: last QuickCoach read\n/report: read QuickCoach + Garmin and analyze\n"
        "/tr 46: log today's Garmin Training Readiness (or /tr 2026-12-04 52)\n"
        "Any other text: saved as a note; I reply with your current status")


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
    status = await msg.reply_text("Reading QuickCoach and Garmin… (about a minute)")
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
    logged = sum(1 for p in snap["plans"].values() for e in p["exercises"] if e.get("last") or e.get("result"))
    log.info("quickcoach: %d plans, %d changes, %d exercises with logged values",
             len(snap["plans"]), len(result["changes"]), logged)
    plain = format_report(result, plan_count=len(snap["plans"]))
    snapshot_path = str(sorted(_data_dir().glob("*.json"))[-1])
    context, garmin_error = await _fitness_context(snap)
    # One message edited in place, so the chat keeps a single line per source, not a stack of waits.
    await status.edit_text(format_progress(result["baseline"], len(result["changes"]), logged, context,
                                           garmin_error, strava_enabled()))
    await update.effective_chat.send_action(ChatAction.TYPING)
    try:
        text, cost = await run_fitness(result, snapshot_path, context=context, garmin_error=garmin_error)
    except Exception as e:
        log.exception("fitness agent failed")
        text, cost = None, 0.0
        plain += f"\n\n(Analysis failed: {describe_error(e)})"
    if text is None:
        await _send_long(msg, plain if "Analysis failed" in plain else plain + "\n\n(Analysis unavailable.)")
        return
    await _send_long(msg, f"{text}\n\n— ${cost:.3f}")


def _history_path() -> Path:
    return Path(os.environ.get("DATA_DIR", "data")) / "fitness" / "history.json"


def _notes_path() -> Path:
    return Path(os.environ.get("DATA_DIR", "data")) / "fitness" / "notes.jsonl"


async def note(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _allowed(update):
        return
    msg = update.effective_message
    append_note(_notes_path(), Note(at=datetime.now(), text=msg.text))
    await msg.reply_text("Noted. Checking Garmin…")
    await update.effective_chat.send_action(ChatAction.TYPING)
    ctx, garmin_error = await _fitness_context(latest_snapshot(_data_dir()) or {"plans": {}})
    try:
        text, cost = await run_status(msg.text, ctx, garmin_error)
    except Exception as e:
        log.exception("status agent failed")
        await msg.reply_text(f"Saved the note, but the status check failed: {describe_error(e)}")
        return
    await _send_long(msg, f"{text}\n\n— ${cost:.3f}" if text else "Saved the note. Status unavailable.")


async def log_readiness(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _allowed(update):
        return
    parsed = parse_tr(context.args or [], date.today().isoformat())
    if isinstance(parsed, str):
        await update.effective_message.reply_text(parsed)
        return
    day, score = parsed
    store = load_store(_history_path())
    value = logged_value(day, score, date.today().isoformat(), datetime.now().strftime("%H:%M"))
    store["readiness_logged"][day] = value
    save_store(_history_path(), store)
    est = None
    if day in store["days"]:
        logged = {d: v for d, v in store["readiness_logged"].items() if d != day}  # don't grade it on its own answer
        est = estimate(store, day, fit(store, logged), at=value["at"] or "07:00")
    await update.effective_message.reply_text(format_tr(day, score, est, logged=len(store["readiness_logged"])))


async def _fitness_context(snap: dict) -> tuple[dict | None, str | None]:
    """Pull Garmin into the history store (28 days until we have them, then 7), then build the timeline."""
    data = Path(os.environ.get("DATA_DIR", "data"))
    path = _history_path()
    store = load_store(path)
    key = os.environ.get("GARMIN_PERSONAL_API_KEY")
    error = None
    if not key:
        log.warning("garmin: GARMIN_PERSONAL_API_KEY not set, skipping")
    else:
        days = 7 if len(store["days"]) >= 28 else 28
        try:
            summary = await asyncio.to_thread(read_week, key, days, data / "garmin" / "raw")
            store = merge_summary(store, summary)
            save_store(path, store)
            log.info("garmin: fetched %d days, %d activities; history %d days",
                     len(summary["days"]), len(summary["activities"]), len(store["days"]))
            for name, err in summary["errors"].items():
                log.warning("garmin: %s failed: %s", name, err)
        except Exception as e:  # the report still goes out, from saved history
            log.exception("garmin read failed")
            error = str(e)[:200]
    if not store["days"]:
        return None, error
    return build_context(snap, store, date.today().isoformat(), notes=load_notes(_notes_path())), error


async def _send_long(msg, text: str) -> None:
    for i in range(0, len(text), 4000):  # Telegram caps messages at 4096 chars
        await msg.reply_text(text[i:i + 4000])


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # its logs include the bot token in URLs
    log.info(config_summary(os.environ))
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("TELEGRAM_BOT_TOKEN isn't set. Add it to .env in the repo root.")
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler(["start", "help"], help_cmd))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("report", report))
    app.add_handler(CommandHandler("tr", log_readiness))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, note))
    app.add_handler(MessageHandler(filters.ALL, help_cmd))
    app.run_polling(drop_pending_updates=True)
