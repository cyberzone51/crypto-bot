"""
Trading Bot Core - Stable Version
"""
import ccxt
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Dict, List, Optional
import json
import sqlite3


class BybitTrader:
    """Профессиональный трейдер для Bybit"""

    MAX_LEVERAGE = {
        'BTCUSDT': 100, 'ETHUSDT': 100, 'BNBUSDT': 75,
        'SOLUSDT': 75, 'XRPUSDT': 75, 'DOGEUSDT': 75,
        'ADAUSDT': 50, 'AVAXUSDT': 50, 'DOTUSDT': 50,
        'LINKUSDT': 50, 'MATICUSDT': 50, 'UNIUSDT': 25,
        'LTCUSDT': 50, 'ATOMUSDT': 50, 'NEARUSDT': 50,
        'APTUSDT': 50, 'ARBUSDT': 50, 'OPUSDT': 50,
        'SUIUSDT': 50, 'INJUSDT': 50, 'FETUSDT': 50,
        'RNDRUSDT': 50, 'TIAUSDT': 50, 'SEIUSDT': 50
    }

    MIN_DEPOSIT_USD = 5.5

    def __init__(self, api_key: str, api_secret: str):
        self.exchange = ccxt.bybit({
            'apiKey': api_key,
            'secret': api_secret,
            'options': {'defaultType': 'swap'},
            'enableRateLimit': True
        })
        self.exchange.load_markets()
        self.db = TradingDB()

    def get_symbol_format(self, symbol: str) -> str:
        """Получить правильный формат символа для Bybit"""
        # Clean symbol
        clean = symbol.replace(':USDT', '').replace('/USDT:USDT', '')

        # Find matching market
        for market_symbol in self.exchange.markets:
            if clean in market_symbol and 'USDT' in market_symbol:
                return market_symbol

        # Default format
        return f"{clean}:USDT"

    def get_max_leverage(self, symbol: str) -> int:
        clean = symbol.replace(':USDT', '').replace('/USDT:USDT', '')
        base = clean.replace('USDT', '')
        return self.MAX_LEVERAGE.get(f"{base}USDT", 20)

    def calculate_position_size(self, symbol: str, entry_price: float,
                                 leverage: int = None) -> Dict:
        max_lev = self.get_max_leverage(symbol)
        used_leverage = min(leverage, max_lev) if leverage else max_lev

        real_money = self.MIN_DEPOSIT_USD
        position_value = real_money * used_leverage
        quantity = position_value / entry_price if entry_price > 0 else 0

        return {
            'symbol': symbol,
            'leverage': used_leverage,
            'max_leverage': max_lev,
            'real_money': real_money,
            'position_value': position_value,
            'quantity': round(quantity, 8),
            'entry_price': entry_price,
            'margin_required': real_money,
            'liquidation_price': self._calc_liquidation_price(
                entry_price, used_leverage, 'long'
            )
        }

    def _calc_liquidation_price(self, entry_price: float, leverage: int,
                                 side: str) -> float:
        maintenance_margin = 0.005
        if side == 'long':
            liq_price = entry_price * (1 - 1/leverage + maintenance_margin)
        else:
            liq_price = entry_price * (1 + 1/leverage + maintenance_margin)
        return round(liq_price, 6)

    def set_leverage(self, symbol: str, leverage: int):
        try:
            self.exchange.set_leverage(leverage, symbol)
        except Exception as e:
            print(f"Leverage error: {e}")

    def open_position(self, symbol: str, side: str, quantity: float,
                      leverage: int, stop_loss: float = None,
                      take_profit: float = None) -> Dict:
        try:
            self.set_leverage(symbol, leverage)

            order = self.exchange.create_order(
                symbol=symbol,
                type='market',
                side=side,
                amount=quantity
            )

            trade_data = {
                'symbol': symbol,
                'side': side,
                'quantity': quantity,
                'leverage': leverage,
                'entry_price': order.get('average', order.get('price', 0)),
                'stop_loss': stop_loss,
                'take_profit': take_profit,
                'order_id': order['id'],
                'status': 'open'
            }
            self.db.save_trade(trade_data)

            return {'success': True, 'order': order, 'trade': trade_data}
        except Exception as e:
            return {'success': False, 'error': str(e)}

    def close_position(self, symbol: str, side: str, quantity: float) -> Dict:
        try:
            close_side = 'sell' if side == 'long' else 'buy'
            order = self.exchange.create_order(
                symbol=symbol,
                type='market',
                side=close_side,
                amount=quantity,
                params={'reduceOnly': True}
            )
            return {'success': True, 'order': order}
        except Exception as e:
            return {'success': False, 'error': str(e)}


class TradingDB:
    def __init__(self, db_path: str = "trading.db"):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()

        c.execute('''CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT, side TEXT, quantity REAL,
            leverage INTEGER, entry_price REAL,
            stop_loss REAL, take_profit REAL,
            exit_price REAL, pnl REAL,
            order_id TEXT, status TEXT,
            opened_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            closed_at TIMESTAMP
        )''')

        c.execute('''CREATE TABLE IF NOT EXISTS signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT, direction TEXT, confidence REAL,
            reasons TEXT, price_at_signal REAL,
            result TEXT, pnl REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )''')

        c.execute('''CREATE TABLE IF NOT EXISTS stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            total_trades INTEGER, wins INTEGER,
            losses INTEGER, total_pnl REAL,
            win_rate REAL, updated_at TIMESTAMP
        )''')

        conn.commit()
        conn.close()

    def save_trade(self, trade: Dict):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute('''INSERT INTO trades (symbol, side, quantity, leverage,
                    entry_price, stop_loss, take_profit, order_id, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                  (trade['symbol'], trade['side'], trade['quantity'],
                   trade['leverage'], trade['entry_price'],
                   trade.get('stop_loss'), trade.get('take_profit'),
                   trade.get('order_id'), trade['status']))
        conn.commit()
        conn.close()

    def get_open_trades(self) -> List[Dict]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute('SELECT * FROM trades WHERE status = "open"')
        trades = [dict(row) for row in c.fetchall()]
        conn.close()
        return trades

    def get_stats(self) -> Dict:
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute('''SELECT COUNT(*) as total,
                     SUM(CASE WHEN pnl > 0 THEN 1 ELSE 0 END) as wins,
                     SUM(CASE WHEN pnl <= 0 THEN 1 ELSE 0 END) as losses,
                     SUM(pnl) as total_pnl
                     FROM trades WHERE status = "closed"''')
        row = c.fetchone()
        conn.close()

        total = row[0] or 0
        wins = row[1] or 0
        return {
            'total_trades': total,
            'wins': wins,
            'losses': row[2] or 0,
            'total_pnl': row[3] or 0,
            'win_rate': (wins / total * 100) if total > 0 else 0
        }
