import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from utils import fetch_candles, add_indicators
from openai import OpenAI
import re

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
OPENAI_KEY = os.getenv("OPENAI_KEY")
COINS = ["BTC-USD", "BCH-USD", "ETH-USD", "XRP-USD", "SOL-USD"]

logging.basicConfig(level=logging.INFO)
client = OpenAI(api_key=OPENAI_KEY)

def analyze(coin, df):
    try:
        prompt = f"Analyze {coin} data: {df.tail(20).to_dict('records')}. Return JSON: {{'trade': 'LONG'/'SHORT'/'HOLD', 'entry': float, 'stop': float, 'target': float, 'reasoning': 'string'}}"
        response = client.chat.completions.create(model="gpt-4", messages=[{"role": "user", "content": prompt}])
        match = re.search(r'\{.*\}', response.choices[0].message.content, re.DOTALL)
        return eval(match.group()) if match else {"trade": "HOLD"}
    except:
        return {"trade": "HOLD"}

async def run_scan():
    alerts = []
    for coin in COINS:
        df = fetch_candles(coin)
        if df.empty: continue
        df = add_indicators(df)
        res = analyze(coin, df)
        if res.get("trade") in ["LONG", "SHORT"]:
            alerts.append(f"🚨 *{coin}*\nDir: {res.get('trade')}\nEntry: ${res.get('entry')}\nStop: ${res.get('stop')}\nTarget: ${res.get('target')}")
    return alerts

async def start(u: Update, c: ContextTypes.DEFAULT_TYPE):
    await u.message.reply_text("🤖 Bot Online! Type /scan")

async def scan(u: Update, c: ContextTypes.DEFAULT_TYPE):
    await u.message.reply_text("🔍 Scanning...")
    for a in await run_scan(): await u.message.reply_text(a, parse_mode="Markdown")

bot = Application.builder().token(TELEGRAM_TOKEN).build()

@asynccontextmanager
async def lifespan(app: FastAPI):
    bot.add_handler(CommandHandler("start", start))
    bot.add_handler(CommandHandler("scan", scan))
    await bot.initialize(); await bot.start(); await bot.updater.start_polling()
    yield
    await bot.updater.stop(); await bot.stop(); await bot.shutdown()

api = FastAPI(lifespan=lifespan)
@api.get("/")
def home(): return "OK"
