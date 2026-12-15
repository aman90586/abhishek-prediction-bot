
import os
import asyncio
import random
from datetime import time as dt_time
from zoneinfo import ZoneInfo

from telegram import Update
from telegram.error import (
    TelegramError,
    RetryAfter,
    TimedOut,
    NetworkError,
)
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)

# ==============================
# BOT SETTINGS
# ==============================

BOT_TOKEN = os.getenv("BOT_TOKEN")

ADMIN_ID = 8684832313
CHANNEL = "@predictionkingguri"

IST = ZoneInfo("Asia/Kolkata")

STICKER_PACK = "spv_ef3039d561692567af5677d9440e300f_by_stckrRobot"

START_STICKER = 1
END_STICKER = 104

WIN_STICKERS = [14, 45, 47, 79, 63, 64, 72, 73, 85, 86]

PREDICTIONS_PER_SESSION = 5
PREDICTION_DELAY = 60

SESSION_TIMES = [
    dt_time(11, 0, tzinfo=IST),
    dt_time(15, 0, tzinfo=IST),
    dt_time(20, 0, tzinfo=IST),
]

# ==============================
# BOT STATE
# ==============================

sticker_cache = None
session_lock = asyncio.Lock()
stop_event = asyncio.Event()

session_running = False
prediction_count = 0
current_period = 0
game_link = ""

# ==============================
# ADMIN CHECK
# ==============================

def is_admin(update: Update):
    return (
        update.effective_user
        and update.effective_user.id == ADMIN_ID
    )

# ==============================
# RETRY SYSTEM
# ==============================

async def send_with_retry(function, **kwargs):
    for attempt in range(8):
        try:
            return await function(**kwargs)

        except RetryAfter as error:
            delay = error.retry_after
            if hasattr(delay, "total_seconds"):
                delay = delay.total_seconds()
            await asyncio.sleep(float(delay) + 1)

        except (TimedOut, NetworkError):
            if attempt == 7:
                raise
            await asyncio.sleep(3)

        except TelegramError:
            if attempt == 7:
                raise
            await asyncio.sleep(3)

    raise RuntimeError("Telegram send failed after retries")

# ==============================
# STICKER FUNCTIONS
# ==============================

async def get_stickers(bot):
    global sticker_cache

    if sticker_cache is None:
        sticker_set = await bot.get_sticker_set(STICKER_PACK)
        sticker_cache = sticker_set.stickers

    return sticker_cache


async def send_sticker(bot, number):
    stickers = await get_stickers(bot)

    if number < 1 or number > len(stickers):
        raise ValueError(
            f"Sticker #{number} was not loaded. "
            f"Total stickers: {len(stickers)}"
        )

    sticker = stickers[number - 1]

    await send_with_retry(
        bot.send_sticker,
        chat_id=CHANNEL,
        sticker=sticker.file_id
    )

# ==============================
# GAME LINK
# ==============================

async def send_game_link(bot):
    if not game_link:
        print("GAME LINK NOT SET")
        return

    await send_with_retry(
        bot.send_message,
        chat_id=CHANNEL,
        text=game_link,
        disable_web_page_preview=False
    )

# ==============================
# PREDICTION MESSAGE
# ==============================

async def send_prediction(bot, period):
    result = random.choice(["BIGG", "SMALL"])

    message = (
        "🚀🚀 WINGO 1 MIN 🚀🚀\n\n"
        f"     👍👍 {result} 👍👍\n\n"
        f"PERIOD NO   {period}\n\n"
        "BET 🎉 -IN LIVE * BET 😃"
    )

    await send_with_retry(
        bot.send_message,
        chat_id=CHANNEL,
        text=message
    )

# ==============================
# WIN STICKERS
# ==============================

async def send_win_stickers(bot):
    selected = random.sample(WIN_STICKERS, 2)

    for number in selected:
        await send_sticker(bot, number)

# ==============================
# SESSION SYSTEM
# ==============================

async def run_session(application):
    global session_running
    global prediction_count
    global current_period

    if session_lock.locked():
        print("SESSION ALREADY RUNNING")
        return

    async with session_lock:
        session_running = True
        prediction_count = 0
        stop_event.clear()

        current_period = random.randint(1, 10000)

        try:
            # Starting game link
            await send_game_link(application.bot)

            # Session start sticker
            await send_sticker(application.bot, START_STICKER)

            # Five predictions
            for _ in range(PREDICTIONS_PER_SESSION):

                if stop_event.is_set():
                    break

                await send_prediction(
                    application.bot,
                    current_period
                )

                prediction_count += 1
                current_period += 1

                # Wait one minute
                await asyncio.sleep(PREDICTION_DELAY)

                if stop_event.is_set():
                    break

                # Two random WIN stickers
                await send_win_stickers(application.bot)

        except Exception as error:
            print("SESSION ERROR:", error)

        finally:
            # Always try session end sticker
            try:
                await send_sticker(
                    application.bot,
                    END_STICKER
                )
                print("SESSION END STICKER SENT")

            except Exception as error:
                print("END STICKER ERROR:", error)

            # Always try final game link
            try:
                await send_game_link(application.bot)
                print("FINAL GAME LINK SENT")

            except Exception as error:
                print("FINAL GAME LINK ERROR:", error)

            session_running = False
            print("SESSION FINISHED")

# ==============================
# SCHEDULED SESSIONS
# ==============================

async def scheduled_session(context: ContextTypes.DEFAULT_TYPE):
    await run_session(context.application)

# ==============================
# COMMANDS
# ==============================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return

    await update.message.reply_text(
        "🤖 ABHISHEK PREDICTION BOT ACTIVE\n\n"
        "/status - Bot status\n"
        "/setlink LINK - Set game link\n"
        "/testsession - Test session\n"
        "/stop - Stop session\n"
        "/teststicker NUMBER - Test sticker\n"
        "/allstickers - Sticker pack information"
    )


async def setlink(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global game_link

    if not is_admin(update):
        return

    if not context.args:
        await update.message.reply_text(
            "Use:\n/setlink https://your-game-link.com"
        )
        return

    game_link = " ".join(context.args)

    await update.message.reply_text(
        "✅ Game link updated successfully."
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return

    session_status = "Running" if session_running else "Stopped"

    await update.message.reply_text(
        "🤖 ABHISHEK BOT STATUS\n\n"
        f"Session: {session_status}\n"
        f"Channel: {CHANNEL}\n"
        f"Predictions: {PREDICTIONS_PER_SESSION}\n"
        "Period: Random start + 1\n"
        "BIGG/SMALL: Random\n"
        "WIN Stickers: Active\n"
        "LOSS: Removed\n"
        f"Current Period: {current_period}\n"
        f"Game Link: {'Set' if game_link else 'Not Set'}"
    )


async def testsession(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return

    if session_lock.locked():
        await update.message.reply_text(
            "⚠️ A session is already running."
        )
        return

    await update.message.reply_text(
        "✅ Test session started."
    )

    asyncio.create_task(
        run_session(context.application)
    )


async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return

    if not session_running:
        await update.message.reply_text(
            "No session is running."
        )
        return

    stop_event.set()

    await update.message.reply_text(
        "🛑 Stop request received."
    )


async def teststicker(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return

    if not context.args:
        await update.message.reply_text(
            "Use: /teststicker 1"
        )
        return

    try:
        number = int(context.args[0])
        await send_sticker(context.bot, number)

        await update.message.reply_text(
            f"✅ Sticker #{number} sent to channel."
        )

    except Exception as error:
        await update.message.reply_text(
            f"❌ Sticker error: {error}"
        )


async def allstickers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return

    try:
        stickers = await get_stickers(context.bot)

        await update.message.reply_text(
            f"✅ Sticker pack loaded.\n"
            f"Total stickers: {len(stickers)}\n"
            "Use /teststicker NUMBER to test a sticker."
        )

    except Exception as error:
        await update.message.reply_text(
            f"❌ Sticker pack error: {error}"
        )

# ==============================
# MAIN
# ==============================

def main():
    if not BOT_TOKEN:
        raise RuntimeError(
            "BOT_TOKEN is missing in Railway Variables."
        )

    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .build()
    )

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("setlink", setlink))
    application.add_handler(CommandHandler("status", status))
    application.add_handler(CommandHandler("testsession", testsession))
    application.add_handler(CommandHandler("stop", stop))
    application.add_handler(CommandHandler("teststicker", teststicker))
    application.add_handler(CommandHandler("allstickers", allstickers))

    # Daily sessions in Indian time
    for session_time in SESSION_TIMES:
        application.job_queue.run_daily(
            scheduled_session,
            time=session_time
        )

    print("ABHISHEK BOT STARTING...")

    application.run_polling()


if __name__ == "__main__":
    main()
    
