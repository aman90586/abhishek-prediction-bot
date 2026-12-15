
import os
import json
import asyncio
import random
from datetime import time as dt_time
from zoneinfo import ZoneInfo

from telegram import Update
from telegram.error import RetryAfter, TimedOut, NetworkError
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)

# =============== SETTINGS ===============

BOT_TOKEN = os.getenv("BOT_TOKEN")

ADMIN_ID = 8684832313
CHANNEL = "@predictionkingguri"

IST = ZoneInfo("Asia/Kolkata")

STICKER_PACK = "spv_ef3039d561692567af5677d9440e300f_by_stckrRobot"

START_STICKER = 1
END_STICKER = 104

WIN_STICKERS = [14, 45, 47, 79, 63, 64, 72, 73, 85, 86]

PREDICTIONS_PER_SESSION = 5

DATA_FILE = "bot_data.json"

stop_event = asyncio.Event()
session_lock = asyncio.Lock()


# =============== DATA ===============

def load_data():
    try:
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {"game_link": ""}


def save_data():
    with open(DATA_FILE, "w") as f:
        json.dump(data, f)


data = load_data()


# =============== TELEGRAM RETRY ===============

async def send_with_retry(function, *args, **kwargs):
    for attempt in range(8):
        try:
            return await function(*args, **kwargs)

        except RetryAfter as e:
            wait_time = getattr(e, "retry_after", 5)
            await asyncio.sleep(float(wait_time) + 1)

        except (TimedOut, NetworkError) as e:
            print(f"Telegram network error: {e}")
            await asyncio.sleep(3 + attempt)

    raise RuntimeError("Telegram send failed after retries")


# =============== STICKERS ===============

async def get_stickers(bot):
    if "sticker_list" not in bot_data:
        sticker_set = await bot.get_sticker_set(STICKER_PACK)
        bot_data["sticker_list"] = sticker_set.stickers

    return bot_data["sticker_list"]


async def send_sticker_number(bot, number):
    stickers = await get_stickers(bot)

    if number < 1 or number > len(stickers):
        raise ValueError(
            f"Sticker #{number} not found. Total: {len(stickers)}"
        )

    sticker = stickers[number - 1]

    await send_with_retry(
        bot.send_sticker,
        chat_id=CHANNEL,
        sticker=sticker.file_id
    )


# =============== GAME LINK ===============

async def send_game_link(bot):
    link = data.get("game_link", "")

    if link:
        await send_with_retry(
            bot.send_message,
            chat_id=CHANNEL,
            text=link,
            disable_web_page_preview=False
        )


# =============== PREDICTION ===============

async def send_prediction(bot, period):
    result = random.choice(["BIGG", "SMALL"])

    message = (
        "🚀🚀 WINGO 1 MIN 🚀🚀\n\n"
        f"     👍👍 {result} 👍👍\n\n"
        f"PERIOD NO 👆 🌟👑\n"
        f"{period}\n\n"
        "BET 🎉 -IN LIVE * BET 😃"
    )

    await send_with_retry(
        bot.send_message,
        chat_id=CHANNEL,
        text=message
    )


# =============== SESSION ===============

async def run_session(bot):
    if session_lock.locked():
        print("Session already running")
        return

    async with session_lock:
        stop_event.clear()

        try:
            print("SESSION STARTED")

            await send_game_link(bot)

            if stop_event.is_set():
                return

            await send_sticker_number(bot, START_STICKER)

            starting_period = random.randint(1, 9996)

            for i in range(PREDICTIONS_PER_SESSION):

                if stop_event.is_set():
                    break

                period = starting_period + i

                await send_prediction(bot, period)

                try:
                    await asyncio.wait_for(
                        stop_event.wait(),
                        timeout=60
                    )
                    break

                except asyncio.TimeoutError:
                    pass

                if stop_event.is_set():
                    break

                selected = random.sample(WIN_STICKERS, 2)

                for sticker_number in selected:
                    if stop_event.is_set():
                        break

                    await send_sticker_number(
                        bot,
                        sticker_number
                    )

            print("SESSION FINISHED")

        except Exception as e:
            print("SESSION ERROR:", repr(e))

        finally:
            try:
                await send_sticker_number(bot, END_STICKER)
                await send_game_link(bot)
            except Exception as e:
                print("SESSION END ERROR:", repr(e))


async def scheduled_session(context: ContextTypes.DEFAULT_TYPE):
    await run_session(context.bot)


# =============== ADMIN CHECK ===============

def is_admin(update):
    return (
        update.effective_user is not None
        and update.effective_user.id == ADMIN_ID
    )


# =============== COMMANDS ===============

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return

    await update.message.reply_text(
        "ABHISHEK PREDICTION BOT ACTIVE ✅"
    )


async def setlink(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return

    if not context.args:
        await update.message.reply_text(
            "Use: /setlink YOUR_GAME_LINK"
        )
        return

    data["game_link"] = " ".join(context.args)
    save_data()

    await update.message.reply_text(
        "Game link updated successfully ✅"
    )


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return

    session_status = (
        "Running" if session_lock.locked() else "Stopped"
    )

    await update.message.reply_text(
        "BOT STATUS\n"
        f"Session: {session_status}\n"
        f"Channel: {CHANNEL}\n"
        "Predictions: 5\n"
        "Period: Random start + 1\n"
        "BIGG/SMALL: Random\n"
        "WIN Stickers: Active\n"
        "LOSS: Removed"
    )


async def testsession(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return

    if session_lock.locked():
        await update.message.reply_text(
            "Session already running."
        )
        return

    await update.message.reply_text(
        "Test session started."
    )

    asyncio.create_task(run_session(context.bot))


async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return

    stop_event.set()

    await update.message.reply_text(
        "Stop command sent."
    )


async def teststicker(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return

    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text(
            "Use: /teststicker NUMBER"
        )
        return

    number = int(context.args[0])

    try:
        await send_sticker_number(context.bot, number)

        await update.message.reply_text(
            f"Sticker #{number} sent to channel."
        )

    except Exception as e:
        await update.message.reply_text(
            f"Sticker error: {e}"
        )


async def allstickers(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return

    try:
        stickers = await get_stickers(context.bot)

        await update.message.reply_text(
            f"Total stickers loaded: {len(stickers)}"
        )

        for number, sticker in enumerate(stickers, start=1):
            await send_with_retry(
                context.bot.send_sticker,
                chat_id=update.effective_chat.id,
                sticker=sticker.file_id
            )

            await asyncio.sleep(0.5)

    except Exception as e:
        await update.message.reply_text(
            f"Sticker error: {e}"
        )


# =============== MAIN ===============

bot_data = {}


def main():
    if not BOT_TOKEN:
        raise RuntimeError(
            "BOT_TOKEN environment variable missing"
        )

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("setlink", setlink))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("testsession", testsession))
    app.add_handler(CommandHandler("stop", stop))
    app.add_handler(CommandHandler("teststicker", teststicker))
    app.add_handler(CommandHandler("allstickers", allstickers))

    app.job_queue.run_daily(
        scheduled_session,
        time=dt_time(11, 0, tzinfo=IST)
    )

    app.job_queue.run_daily(
        scheduled_session,
        time=dt_time(15, 0, tzinfo=IST)
    )

    app.job_queue.run_daily(
        scheduled_session,
        time=dt_time(20, 0, tzinfo=IST)
    )

    print("ABHISHEK BOT STARTING...")

    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
