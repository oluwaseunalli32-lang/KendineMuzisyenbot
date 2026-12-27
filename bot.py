import logging
import os
import random

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("edu-game-bot")

BOT_TOKEN = os.environ["BOT_TOKEN"]

# --- Question bank ---------------------------------------------------------
QUESTIONS = [
    {"q": "What is 7 x 8?", "options": ["54", "56", "64", "48"], "answer": 1},
    {"q": "Which planet is the Red Planet?", "options": ["Venus", "Mars", "Jupiter", "Mercury"], "answer": 1},
    {"q": "What is the capital of France?", "options": ["Berlin", "Madrid", "Paris", "Rome"], "answer": 2},
    {"q": "What is the chemical symbol for gold?", "options": ["Ag", "Au", "Gd", "Go"], "answer": 1},
]

# In-memory scores (reset on redeploy). Replace with a DB for persistence.
scores: dict[int, int] = {}


# --- Handlers --------------------------------------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Hi! I'm a quiz bot.\n"
        "Commands:\n"
        "/quiz  - get a random question\n"
        "/score - see your score\n"
        "/reset - reset your score"
    )


async def quiz(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    q = random.choice(QUESTIONS)
    context.user_data["answer"] = q["answer"]
    keyboard = [
        [InlineKeyboardButton(text=opt, callback_data=str(i))]
        for i, opt in enumerate(q["options"])
    ]
    await update.message.reply_text(q["q"], reply_markup=InlineKeyboardMarkup(keyboard))


async def on_answer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    correct = context.user_data.get("answer")
    if correct is None:
        await query.edit_message_text("No active question. Send /quiz.")
        return

    try:
        chosen = int(query.data)
    except (TypeError, ValueError):
        await query.edit_message_text("Invalid answer.")
        return

    if chosen == correct:
        scores[user_id] = scores.get(user_id, 0) + 1
        await query.edit_message_text("Correct! +1 point 🎉")
    else:
        await query.edit_message_text("Wrong 😅 Try /quiz again.")

    context.user_data["answer"] = None


async def score_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    await update.message.reply_text(f"Your score: {scores.get(user_id, 0)}")


async def reset_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    scores[user_id] = 0
    await update.message.reply_text("Score reset to 0.")


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    err = context.error
    if err is not None and "Conflict" in str(err):
        # Happens briefly during a redeploy when the old poller is still
        # shutting down. The library retries automatically; just log it.
        log.warning("Polling conflict (likely deploy overlap): %s", err)
        return
    log.exception("Unhandled error", exc_info=err)


# --- Entry point -----------------------------------------------------------
def main() -> None:
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("quiz", quiz))
    app.add_handler(CommandHandler("score", score_cmd))
    app.add_handler(CommandHandler("reset", reset_cmd))
    app.add_handler(CallbackQueryHandler(on_answer))
    app.add_error_handler(error_handler)

    log.info("Starting bot (single polling instance)")
    # drop_pending_updates clears any queued updates left from a previous
    # run — this is the main fix for 409 Conflict on redeploy.
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
