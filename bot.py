[10.12.2026 15:24] Evgen Lyfar: import random
import threading
import time
import numpy as np
import pandas as pd
import telebot
from telebot import types
from ta.momentum import RSIIndicator, StochasticOscillator
from ta.trend import MACD, CCIIndicator

BOT_TOKEN = "9290949268:AAFYYKid3L-lTjURZmvULuX5H1I61D0H7sU"
bot = telebot.TeleBot(BOT_TOKEN)

OTC_PAIRS = {
"EUR/USD OTC": 1.08500,
"GBP/USD OTC": 1.27200,
"USD/JPY OTC": 152.400,
"AUD/CAD OTC": 0.90800,
"USD/CHF OTC": 0.88100,
"EUR/JPY OTC": 165.300,
"NZD/USD OTC": 0.59400,
"USD/CAD OTC": 1.39200,
}

TIMEFRAMES = {
"5 секунд": 5,
"15 секунд": 15,
"30 секунд": 30,
"1 хвилина": 60,
}

active_scanners = {}
price_histories = {}

def ensure_history(pair: str, start_price: float):
if pair not in price_histories:
prices = [start_price]
step_scale = start_price * 0.00025
for _ in range(79):
delta = random.gauss(0, step_scale)
prices.append(max(0.0001, prices[-1] + delta))
price_histories[pair] = prices

def next_candle(pair: str, start_price: float, tf_sec: int) -> pd.DataFrame:
ensure_history(pair, start_price)
hist = price_histories[pair]
vol = start_price * (0.00018 + (tf_sec / 60.0) * 0.00025)

for _ in range(2):
    prev = hist[-1]
    wave = np.sin(len(hist) * 0.25) * (vol * 0.4)
    change = random.gauss(0, vol) + wave
    hist.append(max(0.0001, prev + change))

if len(hist) > 160:
    price_histories[pair] = hist[-160:]
    hist = price_histories[pair]

rows = []
step = 2 if tf_sec <= 15 else 3
for i in range(max(1, len(hist) - 60), len(hist) - step + 1, step):
    chunk = hist[i : i + step]
    o = chunk[0]
    c = chunk[-1]
    h = max(chunk) + abs(random.gauss(0, vol * 0.3))
    l = min(chunk) - abs(random.gauss(0, vol * 0.3))
    rows.append({"open": o, "high": h, "low": l, "close": c})

return pd.DataFrame(rows)
def analyze_otc(pair: str, start_price: float, tf_label: str, tf_sec: int):
df = next_candle(pair, start_price, tf_sec)
if len(df) < 35:
return None

close = df["close"].astype(float)
high = df["high"].astype(float)
low = df["low"].astype(float)

rsi = RSIIndicator(close=close, window=14).rsi().iloc[-1]

stoch = StochasticOscillator(high=high, low=low, close=close, window=14, smooth_window=3)
stoch_k = stoch.stoch().iloc[-1]
stoch_d = stoch.stoch_signal().iloc[-1]

macd_diff = MACD(close=close, window_slow=26, window_fast=12, window_sign=9).macd_diff()
macd_now = macd_diff.iloc[-1]
macd_prev = macd_diff.iloc[-2]

cci = CCIIndicator(high=high, low=low, close=close, window=20).cci().iloc[-1]

price = close.iloc[-1]
support = low.iloc[-25:-1].min()
resistance = high.iloc[-25:-1].max()
span = resistance - support if resistance != support else 0.0001

near_sup = (price - support) / span <= 0.18
near_res = (resistance - price) / span <= 0.18

call_score = sum([
    rsi < 36,
    stoch_k < 28 and stoch_k > stoch_d,
    macd_now > macd_prev,
    cci < -95,
    near_sup,
])

put_score = sum([
    rsi > 64,
    stoch_k > 72 and stoch_k < stoch_d,
    macd_now < macd_prev,
    cci > 95,
    near_res,
])

if call_score >= 3:
    return {
        "pair": pair,
        "tf": tf_label,
        "dir": "🟢 ВГОРУ (CALL)",
        "rsi": round(rsi, 1),
        "stoch": round(stoch_k, 1),
        "cci": round(cci, 1),
        "level": f"Підтримка {support:.5f}" if near_sup else "Імпульс вгору",
    }

if put_score >= 3:
    return {
        "pair": pair,
        "tf": tf_label,
        "dir": "🔴 ВНИЗ (PUT)",
        "rsi": round(rsi, 1),
        "stoch": round(stoch_k, 1),
        "cci": round(cci, 1),
        "level": f"Опір {resistance:.5f}" if near_res else "Імпульс вниз",
    }

return None
def scanner_loop(chat_id: int):
while active_scanners.get(chat_id, {}).get("running", False):
tf_label = active_scanners[chat_id]["tf"]
tf_sec = TIMEFRAMES[tf_label]

    for pair, start_p in OTC_PAIRS.items():
        if not active_scanners.get(chat_id, {}).get("running", False):
            break
        sig = analyze_otc(pair, start_p, tf_label, tf_sec)
        if sig:
            msg = (
                f"⚡ **СИГНАЛ OTC**\n\n"
                f"💱 Пара: `{sig['pair']}`\n"
[10.12.2026 15:24] Evgen Lyfar: f"⏱ Таймфрейм: **{sig['tf']}**\n"
                f"📊 Напрямок: **{sig['dir']}**\n"
                f"📍 Рівень: {sig['level']}\n"
                f"📉 RSI: `{sig['rsi']}` | Stoch: {sig['stoch']} | CCI: `{sig['cci']}`"
            )
            bot.send_message(chat_id, msg, parse_mode="Markdown")
            time.sleep(8)
    time.sleep(3)
def keyboard():
kb = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
kb.add(
types.KeyboardButton("⏱ 5 секунд"),
types.KeyboardButton("⏱ 15 секунд"),
types.KeyboardButton("⏱ 30 секунд"),
types.KeyboardButton("⏱ 1 хвилина"),
types.KeyboardButton("🛑 Стоп"),
)
return kb

@bot.message_handler(commands=["start"])
def start(m):
bot.send_message(
m.chat.id,
"OTC-сканер готовий! Обирай таймфрейм (5с, 15с, 30с, 1хв) — рахую RSI, Stochastic, MACD, CCI та рівні:",
reply_markup=keyboard(),
)

@bot.message_handler(func=lambda m: True)
def handle(m):
cid = m.chat.id
txt = m.text.replace("⏱ ", "").strip()

if txt == "🛑 Стоп":
    if cid in active_scanners:
        active_scanners[cid]["running"] = False
    bot.send_message(cid, "Зупинено.", reply_markup=keyboard())
    return

if txt in TIMEFRAMES:
    if cid in active_scanners:
        active_scanners[cid]["running"] = False
        time.sleep(1)
    active_scanners[cid] = {"running": True, "tf": txt}
    threading.Thread(target=scanner_loop, args=(cid,), daemon=True).start()
    bot.send_message(cid, f"🔎 Запущено OTC-сканер на0, vol) + w..", parse_mode="Markdown")
if name == "main":
bot.infinity_polling()
