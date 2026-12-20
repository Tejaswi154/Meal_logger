import os
import tempfile
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

from db import init_db, get_today_totals, get_user_targets, set_user_targets
from flow import create_meal_flow

load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

ACTIVITY_MULTIPLIERS = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
}


def calculate_targets(
    weight_kg: float,
    height_cm: float,
    age: int,
    gender: str,
    goal: str,
    activity: str,
):
    if gender == "m":
        bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + 5
    else:
        bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age - 161

    tdee = bmr * ACTIVITY_MULTIPLIERS[activity]

    if goal in ("lose", "cut"):
        calories = max(1200.0, tdee - 400)
        protein = weight_kg * 2.0
    elif goal in ("gain", "bulk"):
        calories = tdee + 300
        protein = weight_kg * 1.8
    else:  # maintain
        calories = tdee
        protein = weight_kg * 1.6

    fiber = round((calories / 1000) * 14, 1)
    return round(calories, 0), round(protein, 1), fiber


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.effective_user.first_name or "there"
    await update.message.reply_text(
        f"Hey {name}! Send me a meal description (e.g., '2 boiled eggs and 1 carrot') "
        "or a food photo, and I'll log your macros.\n\n"
        "Commands:\n"
        "/profile <weight_kg> <height_cm> <age> <m/f> <lose/maintain/gain> <sedentary/light/moderate/active> — One-time setup for your daily targets\n"
        "/setgoals <calories> <protein_g> <fiber_g> — Manually override targets\n"
        "/today — View today's totals and remaining calories, protein & fiber"
    )


async def set_profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if len(context.args) != 6:
        await update.message.reply_text(
            "Usage: /profile <weight_kg> <height_cm> <age> <m/f> <lose/maintain/gain> <activity>\n"
            "Activity options: sedentary, light, moderate, active\n\n"
            "Example: /profile 47.5 152 20 f gain moderate"
        )
        return

    try:
        weight_kg = float(context.args[0])
        height_cm = float(context.args[1])
        age = int(context.args[2])
        gender = context.args[3].lower()
        goal = context.args[4].lower()
        activity = context.args[5].lower()

        if gender not in ("m", "f"):
            await update.message.reply_text("Gender must be 'm' or 'f'.")
            return
        if goal not in ("lose", "cut", "maintain", "gain", "bulk"):
            await update.message.reply_text("Goal must be 'lose', 'maintain', or 'gain'.")
            return
        if activity not in ACTIVITY_MULTIPLIERS:
            await update.message.reply_text(
                "Activity must be one of: sedentary, light, moderate, active."
            )
            return

        calories, protein, fiber = calculate_targets(
            weight_kg, height_cm, age, gender, goal, activity
        )
        set_user_targets(user_id, calories, protein, fiber)

        await update.message.reply_text(
            f"Profile saved! ({weight_kg} kg, {height_cm} cm, {age}y, {goal}, {activity})\n"
            f"Daily Targets: {calories:.0f} kcal | {protein:.1f}g protein | {fiber:.1f}g fiber\n\n"
            "You won't need to enter this again unless your stats change. "
            "You can tweak numbers manually anytime with /setgoals."
        )
    except ValueError:
        await update.message.reply_text(
            "Check your numbers! Example: /profile 47.5 152 20 f gain moderate"
        )


async def set_goals(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if len(context.args) != 3:
        await update.message.reply_text(
            "Usage: /setgoals <calories> <protein_g> <fiber_g>\n"
            "Example: /setgoals 2200 120 35"
        )
        return
    try:
        calories, protein, fiber = map(float, context.args)
        set_user_targets(user_id, calories, protein, fiber)
        await update.message.reply_text(
            f"Goals updated!\nDaily targets: {calories:.0f} kcal | {protein:.1f}g protein | {fiber:.1f}g fiber"
        )
    except ValueError:
        await update.message.reply_text(
            "Please enter numbers only. Example: /setgoals 2200 120 35"
        )


async def today(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    targets = get_user_targets(user_id)
    tot_cal, tot_prot, tot_carbs, tot_fat, tot_fib = get_today_totals(user_id)
    rem_cal = max(0.0, targets["calories"] - tot_cal)