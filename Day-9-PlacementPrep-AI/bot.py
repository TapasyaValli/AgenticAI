import asyncio
import logging
import os
import sys
import uuid

from langgraph.errors import GraphRecursionError
from langgraph.types import Command
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[logging.FileHandler("team.log", encoding="utf-8"), logging.StreamHandler()],
)
logging.getLogger("httpx").setLevel(logging.WARNING)  # hide Telegram's polling noise

from team import graph  # noqa: E402  (tools.py loads .env)
from tools import BENCHMARKS, PREP_TRACKS  # noqa: E402

log = logging.getLogger("team")
OWNER_CHAT_ID = int(os.environ.get("OWNER_CHAT_ID", "0"))
pending = {}  # thread_id -> student chat id


def run_team(payload, tid):
    config = {"configurable": {"thread_id": tid}, "recursion_limit": 15}
    return graph.invoke(payload, config)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Hi! I'm PlacementPrep AI.\n"
        "Ask for a personalized prep plan, skill gap analysis, Tech/HR mock interview, "
        "answer evaluation, resume tips, or schedule a prep session.\n"
        "Commands: /tracks · /myid"
    )


async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(f"Your chat id is {update.effective_chat.id}")


async def tracks(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    track_lines = "\n".join(f"- {name.title()} ({mins} min default)" for name, mins in PREP_TRACKS.items())
    bench = ", ".join(f"{k.upper()}: {v}%" for k, v in BENCHMARKS.items())
    await update.message.reply_text(
        f"PlacementPrep AI Services:\n{track_lines}\n\nReadiness Benchmarks:\n{bench}"
    )


async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return
    chat_id = update.effective_chat.id
    text = update.message.text.strip()

    # Nobody can impersonate the mentor/owner by typing "Owner:" or "Mentor:"
    for prefix in ("owner:", "mentor:"):
        if text.lower().startswith(prefix):
            text = text[len(prefix):].strip()

    # The mentor/owner is identified strictly by Telegram chat ID
    is_owner = OWNER_CHAT_ID != 0 and chat_id == OWNER_CHAT_ID
    if is_owner:
        text = "Mentor: " + text

    tid = str(uuid.uuid4())
    log.info("telegram: new request from %s", "mentor" if is_owner else "student")
    try:
        result = await asyncio.to_thread(run_team, {"message": text, "done": []}, tid)
    except GraphRecursionError:
        await update.message.reply_text(
            "Sorry, that took longer than expected. A placement mentor will reply personally."
        )
        return
    except Exception:
        log.exception("team error")
        await update.message.reply_text("Sorry, something went wrong. Please try again in a minute.")
        return

    if "__interrupt__" in result:
        s = result["__interrupt__"][0].value["session"]
        pending[tid] = chat_id
        buttons = InlineKeyboardMarkup([
            [
                InlineKeyboardButton("Approve", callback_data=f"yes|{tid}"),
                InlineKeyboardButton("Decline", callback_data=f"no|{tid}"),
            ]
        ])
        await context.bot.send_message(
            OWNER_CHAT_ID,
            f"New prep session:\n"
            f"{s['student']} · {s['target_role']} · {s['focus_track']}\n"
            f"{s['hours_per_day']}h/day from {s['date']} · Weak: {s['weak_areas']}\n"
            f"Split: {s['schedule_split']}",
            reply_markup=buttons,
        )

    await update.message.reply_text(result.get("reply", "Thanks! We'll get back to you."))


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    if query.from_user.id != OWNER_CHAT_ID:
        return

    answer, tid = query.data.split("|")
    student_chat = pending.pop(tid, None)
    if student_chat is None:
        await query.edit_message_text("Already handled.")
        return

    result = await asyncio.to_thread(run_team, Command(resume=answer), tid)
    await query.edit_message_text(query.message.text + ("\nApproved" if answer == "yes" else "\nDeclined"))
    await context.bot.send_message(student_chat, result["reply"])


def main() -> None:
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("myid", myid))
    app.add_handler(CommandHandler("tracks", tracks))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))
    log.info("PlacementPrep AI Telegram bot is polling...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
