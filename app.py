"""
Crypto Trading Bot Pro v2.1 - Stable Release
"""
import asyncio
import sqlite3
from typing import List, Dict
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.requests import Request
from fastapi.responses import HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
import ccxt
import pandas as pd
import numpy as np
from datetime import datetime
import json
import os
from dotenv import load_dotenv

load_dotenv()

from core.trader import BybitTrader, TradingDB
from core.learner import SelfLearningSystem
from strategies.smart_strategy import SmartTradingStrategy

app = FastAPI(title="Crypto Trading Bot Pro")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

trader = None
strategy = None
learner = None
db = TradingDB()
auto_trade_enabled = True
active_connections: List[WebSocket] = []


@app.on_event("startup")
async def startup():
    global trader, strategy, learner
    api_key = os.getenv("BYBIT_API_KEY", "")
    api_secret = os.getenv("BYBIT_API_SECRET", "")

    if api_key and api_secret:
        try:
            trader = BybitTrader(api_key, api_secret)
            strategy = SmartTradingStrategy(trader)
            learner = SelfLearningSystem()
            print("✅ Bot initialized successfully")
        except Exception as e:
            print(f"⚠️ Init error: {e}")


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/api/stats")
async def get_stats():
    stats = db.get_stats()
    open_trades = db.get_open_trades()
    balance = await get_balance()
    learning_report = {}
    if learner:
        try:
            learning_report = learner.get_learning_report()
        except:
            pass

    return {
        "stats": stats,
        "open_trades": open_trades,
        "balance": balance,
        "learning": learning_report,
        "auto_trade_enabled": auto_trade_enabled
    }


@app.get("/api/analyze/{symbol}")
async def analyze_symbol(symbol: str):
    if not trader:
        return {"error": "Trader not initialized"}

    try:
        # Try different symbol formats
        formats = [f"{symbol}:USDT", f"{symbol}/USDT:USDT", f"{symbol}USDT:USDT"]
        df = None

        for fmt in formats:
            try:
                ohlcv = trader.exchange.fetch_ohlcv(fmt, '1h', limit=200)
                df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                break
            except:
                continue

        if df is None or len(df) < 50:
            return {"error": "Cannot fetch data"}

        analysis = strategy.analyze_market(df)
        position_size = trader.calculate_position_size(
            f"{symbol}:USDT",
            analysis['price']
        )

        return {
            "symbol": symbol,
            "analysis": analysis,
            "position_size": position_size,
            "dca_levels": strategy.calculate_dca_levels(
                analysis['price'],
                analysis['entry_signal']['direction']
            )
        }
    except Exception as e:
        return {"error": str(e)}


@app.post("/api/trade")
async def execute_trade(trade_data: Dict):
    if not trader:
        return {"error": "Trader not initialized"}

    symbol = trade_data.get('symbol')
    side = trade_data.get('side')
    leverage = trade_data.get('leverage', 20)

    try:
        formats = [f"{symbol}:USDT", f"{symbol}/USDT:USDT"]
        df = None

        for fmt in formats:
            try:
                ohlcv = trader.exchange.fetch_ohlcv(fmt, '1h', limit=200)
                df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                break
            except:
                continue

        if df is None:
            return {"error": "Cannot fetch data"}

        analysis = strategy.analyze_market(df)
        pos_size = trader.calculate_position_size(
            f"{symbol}:USDT",
            analysis['price'],
            leverage
        )

        result = trader.open_position(
            symbol=f"{symbol}:USDT",
            side=side,
            quantity=pos_size['quantity'],
            leverage=pos_size['leverage'],
            stop_loss=analysis['entry_signal'].get('stop_loss'),
            take_profit=analysis['entry_signal'].get('take_profit')
        )

        await broadcast_update({"type": "trade_executed", "trade": result})
        return result
    except Exception as e:
        return {"error": str(e)}


@app.post("/api/auto-trade/toggle")
async def toggle_auto_trade():
    global auto_trade_enabled
    auto_trade_enabled = not auto_trade_enabled

    try:
        status = "включен" if auto_trade_enabled else "выключен"
        await send_telegram_message(f"🤖 Автотрейдинг {status}")
    except:
        pass

    return {"enabled": auto_trade_enabled}


@app.get("/api/positions")
async def get_positions():
    if not trader:
        return {"positions": []}

    try:
        positions = trader.exchange.fetch_positions()
        active = [p for p in positions if float(p.get('contracts', 0)) > 0]
        return {"positions": active}
    except Exception as e:
        return {"error": str(e)}


@app.post("/api/close/{symbol}")
async def close_position(symbol: str):
    if not trader:
        return {"error": "Trader not initialized"}

    try:
        positions = trader.exchange.fetch_positions()
        for pos in positions:
            if pos['symbol'] == f"{symbol}:USDT" and float(pos.get('contracts', 0)) > 0:
                side = 'long' if pos['side'] == 'buy' else 'short'
                result = trader.close_position(
                    f"{symbol}:USDT",
                    side,
                    float(pos['contracts'])
                )
                return result
        return {"error": "Position not found"}
    except Exception as e:
        return {"error": str(e)}


@app.get("/api/news")
async def get_news():
    news_items = [
        {"headline": "Bitcoin consolidates above support", "sentiment": 0.3, "impact": "medium", "symbol": "BTC"},
        {"headline": "Ethereum ecosystem grows", "sentiment": 0.5, "impact": "high", "symbol": "ETH"},
        {"headline": "Market volatility increases", "sentiment": -0.2, "impact": "medium", "symbol": "ALL"},
    ]
    return {"news": news_items}


@app.get("/api/profit-chart")
async def get_profit_chart():
    try:
        conn = sqlite3.connect("trading.db")
        c = conn.cursor()

        c.execute('''SELECT DATE(closed_at) as day,
                     SUM(pnl) as daily_pnl,
                     COUNT(*) as trades
                     FROM trades
                     WHERE status = 'closed'
                     GROUP BY DATE(closed_at)
                     ORDER BY day DESC
                     LIMIT 30''')

        data = []
        cumulative = 0
        for row in reversed(c.fetchall()):
            cumulative += row[1] or 0
            data.append({
                'date': row[0] or datetime.now().strftime('%Y-%m-%d'),
                'pnl': row[1] or 0,
                'cumulative': cumulative,
                'trades': row[2]
            })

        conn.close()
        return {"chart_data": data}
    except Exception as e:
        return {"chart_data": [], "error": str(e)}


@app.get("/api/learning/report")
async def get_learning_report():
    report = {
        'total_adjustments': 0,
        'successful_adjustments': 0,
        'current_win_rate': 0,
        'recommendations': []
    }

    if learner:
        try:
            report = learner.get_learning_report()
        except:
            pass

    return {"learning": report}


@app.get("/api/signal-verification")
async def get_signal_verification():
    return {"reports": []}


async def send_telegram_message(text: str):
    try:
        import aiohttp
        bot_token = os.getenv("TELEGRAM_BOT_TOKEN")
        chat_id = os.getenv("TELEGRAM_CHAT_ID")

        if not bot_token or not chat_id:
            return

        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        data = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}

        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=data, timeout=5) as resp:
                pass
    except:
        pass


async def get_balance():
    if not trader:
        return 0
    try:
        balance = trader.exchange.fetch_balance()
        return float(balance.get('total', {}).get('USDT', 0))
    except:
        return 0


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    active_connections.append(websocket)

    try:
        while True:
            try:
                data = await get_realtime_data()
                await websocket.send_json(data)
            except:
                pass
            await asyncio.sleep(2)
    except WebSocketDisconnect:
        if websocket in active_connections:
            active_connections.remove(websocket)
    except Exception:
        if websocket in active_connections:
            active_connections.remove(websocket)


async def get_realtime_data():
    stats = db.get_stats()
    open_trades = db.get_open_trades()
    balance = await get_balance()

    prices = {}
    symbols = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'XRPUSDT', 'BNBUSDT']

    if trader:
        for sym in symbols:
            try:
                ticker = trader.exchange.fetch_ticker(f"{sym}:USDT")
                prices[sym] = {
                    'price': ticker['last'],
                    'change': ticker.get('percentage', 0) or 0
                }
            except:
                prices[sym] = {'price': 0, 'change': 0}

    return {
        "type": "update",
        "timestamp": datetime.now().isoformat(),
        "stats": stats,
        "open_trades": open_trades,
        "prices": prices,
        "balance": balance,
        "auto_trade_enabled": auto_trade_enabled
    }


async def broadcast_update(data: Dict):
    for connection in active_connections[:]:
        try:
            await connection.send_json(data)
        except:
            if connection in active_connections:
                active_connections.remove(connection)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8080)
