"""Telegram bot: answers only your chat. Handlers only; data gathering is in gather.py, wording in prompts.py."""
from __future__ import annotations

import logging
import os
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from runtime import strava_fetch
from runtime.gather import data_dir, fitness_context, history_path, notes_path
from runtime.messages import (config_summary, format_progress, format_report, format_status, format_tr, is_allowed,
                              logged_value, parse_tr)
from runtime.prompts import build_fitness_prompt, build_morning_prompt, build_status_prompt
from runtime.runner import describe_error, run_agent
from tools.fitness.chart import parse_tallies, tally_chart
from tools.fitness.estimate import estimate, fit
from tools.fitness.history import load_store, save_store
from tools.fitness.notes import Note, append_note
from tools.quickcoach.run import run as quickcoach_run
from tools.quickcoach.snapshot import latest_snapshot
from tools.weather.forecast import fetch_forecast

log = logging.getLogger("bot")
MORNING_AT = time(9, 30, tzinfo=ZoneInfo("America/New_York"))
TELEGRAM_LIMIT = 4000  # Telegram caps messages at 4096 chars
HELP = ("Fitness bot\n/status: last QuickCoach read\n/report: read QuickCoach + Garmin and analyze\n"
        "/morning: the morning check-in now (sleep, readiness, weather)\n"
        "/tr 46: log today's Garmin Training Readiness (or /tr 2026-12-04 52)\n"
        "Any other text: saved as a note; I reply with your current status")


def _qc_dir() -> Path:
    return data_dir() / "quickcoach"


def _hypotheses_path() -> Path:
    workspace = Path(os.environ.get("AGENT_WORKSPACE", Path(__file__).resolve().parent.parent))
    return workspace / "agents" / "fitness" / "knowledge" / "hypotheses.md"


def _with_cost(text: str | None, cost: float, fallback: str) -> str:
    return f"{text}\n\n— ${cost:.3f}" if text else fallback


async def _allowed(update: Update) -> bool:
    chat = update.effective_chat
    if is_allowed(chat.id, os.environ.get("TELEGRAM_CHAT_ID")):
        return True
    if not os.environ.get("TELEGRAM_CHAT_ID"):
        # Setup mode only: tell you your chat ID so you can lock the bot to it.
        await update.effective_message.reply_text(
            f"Setup mode. Your chat ID is {chat.id}. Put it in TELEGRAM_CHAT_ID and restart.")
    else:
        log.warning("ignored message from chat %s", chat.id)
    return False


async def _send_long(msg, text: str) -> None:
    for i in range(0, len(text), TELEGRAM_LIMIT):
        await msg.reply_text(text[i:i + TELEGRAM_LIMIT])


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if await _allowed(update):
        await update.effective_message.reply_text(HELP)


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if await _allowed(update):
        await update.effective_message.reply_text(format_status(latest_snapshot(_qc_dir())))


async def report(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _allowed(update):
        return
    msg = update.effective_message
    url = os.environ.get("QUICKCOACH_URL")
    if not url:
        await msg.reply_text("QUICKCOACH_URL isn't set.")
        return
    progress = await msg.reply_text("Reading QuickCoach and Garmin… (about a minute)")
    await update.effective_chat.send_action(ChatAction.TYPING)
    try:
        out = await quickcoach_run(url, _qc_dir())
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
    ctx, garmin_error = await fitness_context(snap)
    # One message edited in place, so the chat keeps a single line per source, not a stack of waits.
    await progress.edit_text(format_progress(result["baseline"], len(result["changes"]), logged, ctx,
                                             garmin_error, strava_fetch.enabled()))
    await update.effective_chat.send_action(ChatAction.TYPING)
    snapshot_path = str(sorted(_qc_dir().glob("*.json"))[-1])
    try:
        text, cost = await run_agent(build_fitness_prompt(result, snapshot_path, ctx, garmin_error))
    except Exception as e:
        log.exception("fitness agent failed")
        await _send_long(msg, f"{format_report(result, plan_count=len(snap['plans']))}\n\n"
                              f"(Analysis failed: {describe_error(e)})")
        return
    if text is None:
        await _send_long(msg, f"{format_report(result, plan_count=len(snap['plans']))}\n\n(Analysis unavailable.)")
        return
    await _send_long(msg, _with_cost(text, cost, ""))
    await _send_tally_chart(msg)


async def _send_tally_chart(msg) -> None:
    path = _hypotheses_path()
    try:
        png = tally_chart(parse_tallies(path.read_text())) if path.exists() else None
        if png:
            await msg.reply_photo(png)
    except Exception:  # a broken chart shouldn't hide the report that was already sent
        log.exception("tally chart failed")


async def note(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _allowed(update):
        return
    msg = update.effective_message
    append_note(notes_path(), Note(at=datetime.now(), text=msg.text))
    await msg.reply_text("Noted. Checking Garmin…")
    await update.effective_chat.send_action(ChatAction.TYPING)
    ctx, garmin_error = await fitness_context(latest_snapshot(_qc_dir()) or {"plans": {}})
    try:
        text, cost = await run_agent(build_status_prompt(msg.text, ctx, garmin_error))
    except Exception as e:
        log.exception("status agent failed")
        await msg.reply_text(f"Saved the note, but the status check failed: {describe_error(e)}")
        return
    await _send_long(msg, _with_cost(text, cost, "Saved the note. Status unavailable."))


async def log_readiness(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _allowed(update):
        return
    today = date.today().isoformat()
    parsed = parse_tr(context.args or [], today)
    if isinstance(parsed, str):
        await update.effective_message.reply_text(parsed)
        return
    day, score = parsed
    store = load_store(history_path())
    value = logged_value(day, score, today, datetime.now().strftime("%H:%M"))
    store["readiness_logged"][day] = value
    save_store(history_path(), store)
    est = None
    if day in store["days"]:
        others = {d: v for d, v in store["readiness_logged"].items() if d != day}  # don't grade it on its own answer
        est = estimate(store, day, fit(store, others), at=value["at"] or "07:00")
    await update.effective_message.reply_text(format_tr(day, score, est, logged=len(store["readiness_logged"])))


async def _morning_text() -> str:
    ctx, garmin_error = await fitness_context(latest_snapshot(_qc_dir()) or {})
    weather, weather_error = None, None
    try:
        weather = await fetch_forecast()
    except Exception as e:  # the check-in still goes out without weather
        log.exception("forecast failed")
        weather_error = str(e)[:150]
    try:
        text, cost = await run_agent(build_morning_prompt(ctx, weather, garmin_error, weather_error))
    except Exception as e:
        log.exception("morning agent failed")
        return f"Morning check-in failed: {describe_error(e)}"
    return _with_cost(text, cost, "Morning check-in failed: the agent returned nothing.")


async def morning_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await _allowed(update):
        return
    progress = await update.effective_message.reply_text("Pulling Garmin, Strava and the forecast…")
    await update.effective_chat.send_action(ChatAction.TYPING)
    text = await _morning_text()
    await progress.delete()
    await _send_long(update.effective_message, text)


async def morning_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if not chat:
        log.warning("morning: TELEGRAM_CHAT_ID not set, skipping")
        return
    text = await _morning_text()
    for i in range(0, len(text), TELEGRAM_LIMIT):
        await context.bot.send_message(chat_id=int(chat), text=text[i:i + TELEGRAM_LIMIT])


def schedule_morning(app) -> None:
    if app.job_queue is None:  # python-telegram-bot without its job-queue extra
        log.warning("morning: no job queue, the morning check-in won't run")
        return
    app.job_queue.run_daily(morning_job, time=MORNING_AT, name="morning")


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
    app.add_handler(CommandHandler("morning", morning_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, note))
    app.add_handler(MessageHandler(filters.ALL, help_cmd))
    schedule_morning(app)
    app.run_polling(drop_pending_updates=True)
