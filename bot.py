"""
Crypto Trading Bot - Telegram Only (Stable)
"""
import ccxt
import pandas as pd
import numpy as np
from datetime import datetime
from dotenv import load_dotenv
import os
import json
import time

load_dotenv()

# Config
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
API_KEY = os.getenv("BYBIT_API_KEY")
API_SECRET = os.getenv("BYBIT_API_SECRET")
MIN_DEPOSIT = 5.5

MAX_LEVERAGE = {
    'BTCUSDT': 100, 'ETHUSDT': 100, 'BNBUSDT': 75,
    'SOLUSDT': 75, 'XRPUSDT': 75, 'DOGEUSDT': 75,
}


class TradingBot:
    def __init__(self):
        self.exchange = ccxt.bybit({
            'apiKey': API_KEY,
            'secret': API_SECRET,
            'options': {'defaultType': 'swap'},
            'enableRateLimit': True
        })
        self.exchange.load_markets()

    def get_symbol(self, coin):
        for s in self.exchange.markets:
            if coin in s and 'USDT' in s:
                return s
        return f"{coin}:USDT"

    def calc_position(self, coin, price, leverage=20):
        max_lev = MAX_LEVERAGE.get(coin, 20)
        lev = min(leverage, max_lev)
        pos_value = MIN_DEPOSIT * lev
        qty = pos_value / price if price > 0 else 0
        return {'leverage': lev, 'qty': round(qty, 8), 'value': pos_value}

    def analyze(self, df):
        close = df['close'].values
        high = df['high'].values
        low = df['low'].values
        price = close[-1]

        # RSI
        delta = pd.Series(close).diff()
        gain = delta.where(delta > 0, 0).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        current_rsi = float(rsi.iloc[-1]) if not pd.isna(rsi.iloc[-1]) else 50

        # MACD
        exp1 = pd.Series(close).ewm(span=12).mean()
        exp2 = pd.Series(close).ewm(span=26).mean()
        macd = exp1 - exp2
        signal = macd.ewm(span=9).mean()
        macd_hist = float((macd - signal).iloc[-1])

        # Bollinger
        sma20 = pd.Series(close).rolling(20).mean()
        std = pd.Series(close).rolling(20).std()
        upper = float((sma20 + 2*std).iloc[-1])
        lower = float((sma20 - 2*std).iloc[-1])

        # Trend
        sma50 = pd.Series(close).rolling(50).mean()
        if price > float(sma20.iloc[-1]) > float(sma50.iloc[-1]):
            trend = 'bullish'
        elif price < float(sma20.iloc[-1]) < float(sma50.iloc[-1]):
            trend = 'bearish'
        else:
            trend = 'neutral'

        # Score
        score = 0
        reasons = []

        if current_rsi < 30:
            score += 2
            reasons.append(f'RSI перепродан ({current_rsi:.0f})')
        elif current_rsi > 70:
            score -= 2
            reasons.append(f'RSI перекуплен ({current_rsi:.0f})')

        if macd_hist > 0:
            score += 1
            reasons.append('MACD бычий')
        else:
            score -= 1
            reasons.append('MACD медвежий')

        if price < lower:
            score += 2
            reasons.append('Цена ниже Bollinger')
        elif price > upper:
            score -= 2
            reasons.append('Цена выше Bollinger')

        if trend == 'bullish':
            score += 1
            reasons.append('Бычий тренд')
        elif trend == 'bearish':
            score -= 1
            reasons.append('Медвежий тренд')

        direction = 'long' if score >= 3 else 'short' if score <= -3 else 'neutral'

        # ATR for SL/TP
        atr = float((pd.Series(high) - pd.Series(low)).rolling(14).mean().iloc[-1])
        if direction == 'long':
            sl = price - atr * 1.5
            tp = price + atr * 3
        elif direction == 'short':
            sl = price + atr * 1.5
            tp = price - atr * 3
        else:
            sl = tp = None

        return {
            'price': price, 'direction': direction, 'score': abs(score),
            'rsi': current_rsi, 'macd': macd_hist, 'trend': trend,
            'reasons': reasons, 'sl': sl, 'tp': tp, 'atr': atr
        }

    def send_telegram_sync(self, text):
        """Synchronous Telegram send"""
        try:
            import requests
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
            requests.post(url, json={'chat_id': CHAT_ID, 'text': text, 'parse_mode': 'HTML'}, timeout=10)
            print(f"✅ Telegram sent")
        except Exception as e:
            print(f"⚠️ Telegram error: {e}")

    def scan_market(self):
        """Scan top coins"""
        coins = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'XRPUSDT', 'BNBUSDT']

        print(f"\n📊 Scanning {len(coins)} coins... {datetime.now().strftime('%H:%M:%S')}")

        for coin in coins:
            try:
                symbol = self.get_symbol(coin)
                df = pd.DataFrame(
                    self.exchange.fetch_ohlcv(symbol, '1h', limit=100),
                    columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
                )

                analysis = self.analyze(df)

                print(f"  {coin}: ${analysis['price']:.2f} | {analysis['direction']} | Score: {analysis['score']}")

                if analysis['direction'] != 'neutral' and analysis['score'] >= 3:
                    pos = self.calc_position(coin, analysis['price'], 20)

                    emoji = "🟢" if analysis['direction'] == 'long' else "🔴"
                    action = "BUY" if analysis['direction'] == 'long' else "SELL"

                    msg = f"""
{emoji} <b>{action} {coin}</b>

💰 Цена: ${analysis['price']:,.4f}
📊 Сила: {'█' * analysis['score']}{'░' * (5-analysis['score'])} {analysis['score']}/5
📈 Тренд: {analysis['trend'].upper()}

🎯 Entry: ${analysis['price']:,.4f}
🛑 SL: ${analysis['sl']:,.4f}
✅ TP: ${analysis['tp']:,.4f}

💼 Плечо: {pos['leverage']}x
💵 Депозит: ${MIN_DEPOSIT}
📦 Позиция: ${pos['value']:.2f}

📝 Причины:
"""
                    for r in analysis['reasons']:
                        msg += f"• {r}\n"

                    msg += f"\n⏰ {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}"

                    self.send_telegram_sync(msg)

                time.sleep(1)

            except Exception as e:
                print(f"  ❌ {coin}: {e}")

    def run(self):
        """Main loop"""
        print("🚀 Crypto Trading Bot Started!")
        self.send_telegram_sync("🤖 <b>Crypto Bot запущен!</b>\n\n📊 Сканирование рынка...")

        while True:
            try:
                self.scan_market()
                print(f"\n💤 Next scan in 5 min...")
                time.sleep(300)
            except KeyboardInterrupt:
                print("\n⛔ Stopped")
                break
            except Exception as e:
                print(f"❌ Error: {e}")
                time.sleep(60)


if __name__ == "__main__":
    bot = TradingBot()
    bot.run()
