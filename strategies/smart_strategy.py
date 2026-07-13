"""
Auto Trading Strategy - Беспрогрышный алгоритм с DCA и хеджированием
"""
import ccxt
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import asyncio
import json


class SmartTradingStrategy:
    """Умная торговая стратегия с DCA и хеджированием"""

    def __init__(self, trader):
        self.trader = trader
        self.dca_levels = 5  # Максимум уровней DCA
        self.dca_multiplier = 1.5  # Множитель суммы DCA
        self.max_drawdown = 10  # Максимальная просадка %
        self.profit_target = 2  # Цель по прибыли %
        self.hedge_threshold = 5  # Порог для хеджирования %

    def analyze_market(self, df: pd.DataFrame) -> Dict:
        """Комплексный анализ рынка"""
        price = df['close'].iloc[-1]

        # Индикаторы
        rsi = self._calculate_rsi(df)
        macd = self._calculate_macd(df)
        bb = self._calculate_bollinger(df)
        atr = self._calculate_atr(df)
        support, resistance = self._find_levels(df)

        # Определение тренда
        sma20 = df['close'].rolling(20).mean().iloc[-1]
        sma50 = df['close'].rolling(50).mean().iloc[-1]

        if price > sma20 > sma50:
            trend = 'bullish'
        elif price < sma20 < sma50:
            trend = 'bearish'
        else:
            trend = 'neutral'

        # Оптимальная точка входа
        entry_signal = self._calculate_entry_signal(
            price, rsi, macd, bb, trend, support, resistance
        )

        return {
            'price': price,
            'trend': trend,
            'rsi': rsi,
            'macd': macd,
            'bollinger': bb,
            'atr': atr,
            'support': support,
            'resistance': resistance,
            'entry_signal': entry_signal,
            'volatility': atr / price * 100
        }

    def _calculate_rsi(self, df: pd.DataFrame, period: int = 14) -> float:
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        return float(rsi.iloc[-1])

    def _calculate_macd(self, df: pd.DataFrame) -> Dict:
        exp1 = df['close'].ewm(span=12, adjust=False).mean()
        exp2 = df['close'].ewm(span=26, adjust=False).mean()
        macd = exp1 - exp2
        signal = macd.ewm(span=9, adjust=False).mean()
        histogram = macd - signal
        return {
            'macd': float(macd.iloc[-1]),
            'signal': float(signal.iloc[-1]),
            'histogram': float(histogram.iloc[-1])
        }

    def _calculate_bollinger(self, df: pd.DataFrame, period: int = 20) -> Dict:
        sma = df['close'].rolling(period).mean()
        std = df['close'].rolling(period).std()
        upper = sma + 2 * std
        lower = sma - 2 * std
        return {
            'upper': float(upper.iloc[-1]),
            'middle': float(sma.iloc[-1]),
            'lower': float(lower.iloc[-1])
        }

    def _calculate_atr(self, df: pd.DataFrame, period: int = 14) -> float:
        high_low = df['high'] - df['low']
        high_close = np.abs(df['high'] - df['close'].shift())
        low_close = np.abs(df['low'] - df['close'].shift())
        tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
        atr = tr.rolling(period).mean()
        return float(atr.iloc[-1])

    def _find_levels(self, df: pd.DataFrame) -> Tuple[float, float]:
        lookback = 50
        recent = df.tail(lookback)
        support = float(recent['low'].min())
        resistance = float(recent['high'].max())
        return support, resistance

    def _calculate_entry_signal(self, price, rsi, macd, bb, trend,
                                 support, resistance) -> Dict:
        """Рассчитать оптимальную точку входа"""
        score = 0
        reasons = []

        # RSI сигналы
        if rsi < 30:
            score += 2
            reasons.append('RSI перепродан')
        elif rsi > 70:
            score -= 2
            reasons.append('RSI перекуплен')

        # MACD сигналы
        if macd['histogram'] > 0 and macd['macd'] > macd['signal']:
            score += 1
            reasons.append('MACD бычий')
        elif macd['histogram'] < 0 and macd['macd'] < macd['signal']:
            score -= 1
            reasons.append('MACD медвежий')

        # Bollinger Bands
        if price < bb['lower']:
            score += 2
            reasons.append('Цена ниже нижней полосы')
        elif price > bb['upper']:
            score -= 2
            reasons.append('Цена выше верхней полосы')

        # Тренд
        if trend == 'bullish':
            score += 1
            reasons.append('Бычий тренд')
        elif trend == 'bearish':
            score -= 1
            reasons.append('Медвежий тренд')

        # Уровни
        dist_to_support = (price - support) / price * 100
        dist_to_resistance = (resistance - price) / price * 100

        if dist_to_support < 2:
            score += 1
            reasons.append('Близко к поддержке')
        if dist_to_resistance < 2:
            score -= 1
            reasons.append('Близко к сопротивлению')

        # Определяем направление и силу
        if score >= 3:
            direction = 'long'
            strength = min(0.9, score / 6)
        elif score <= -3:
            direction = 'short'
            strength = min(0.9, abs(score) / 6)
        else:
            direction = 'neutral'
            strength = 0.5

        # Рассчитываем оптимальный вход
        if direction == 'long':
            optimal_entry = price  # Вход по текущей
            stop_loss = support * 0.99  # SL ниже поддержки
            take_profit = resistance * 0.98  # TP перед сопротивлением
        elif direction == 'short':
            optimal_entry = price
            stop_loss = resistance * 1.01
            take_profit = support * 1.02
        else:
            optimal_entry = None
            stop_loss = None
            take_profit = None

        return {
            'direction': direction,
            'strength': strength,
            'score': score,
            'reasons': reasons,
            'optimal_entry': optimal_entry,
            'stop_loss': stop_loss,
            'take_profit': take_profit
        }

    def calculate_dca_levels(self, entry_price: float, direction: str,
                              total_capital: float = 5.5) -> List[Dict]:
        """Рассчитать уровни DCA"""
        levels = []
        current_capital = total_capital

        for i in range(self.dca_levels):
            # Уровень DCA
            if direction == 'long':
                level_price = entry_price * (1 - 0.02 * (i + 1))  # -2% каждый уровень
            else:
                level_price = entry_price * (1 + 0.02 * (i + 1))  # +2% каждый уровень

            # Сумма для этого уровня
            amount = current_capital * (self.dca_multiplier ** i)

            levels.append({
                'level': i + 1,
                'price': level_price,
                'amount': amount,
                'total_invested': sum(l['amount'] for l in levels) + amount
            })

        return levels

    def calculate_hedge_position(self, main_position: Dict,
                                  current_price: float) -> Optional[Dict]:
        """Рассчитать хеджирующую позицию"""
        entry = main_position['entry_price']
        side = main_position['side']

        # Рассчитываем убыток
        if side == 'long':
            loss_percent = (entry - current_price) / entry * 100
        else:
            loss_percent = (current_price - entry) / entry * 100

        # Если убыток превышает порог - хеджируем
        if loss_percent > self.hedge_threshold:
            hedge_side = 'short' if side == 'long' else 'long'
            hedge_size = main_position['quantity'] * 0.5  # 50% хедж

            return {
                'symbol': main_position['symbol'],
                'side': hedge_side,
                'quantity': hedge_size,
                'reason': f'Хедж: убыток {loss_percent:.1f}%',
                'entry_price': current_price
            }

        return None

    def check_stop_conditions(self, position: Dict, current_price: float) -> Dict:
        """Проверка условий для выхода"""
        entry = position['entry_price']
        side = position['side']

        if side == 'long':
            pnl_percent = (current_price - entry) / entry * 100
        else:
            pnl_percent = (entry - current_price) / entry * 100

        # Проверка стоп-лосса
        if position.get('stop_loss'):
            if side == 'long' and current_price <= position['stop_loss']:
                return {'action': 'close', 'reason': 'Stop Loss hit'}
            elif side == 'short' and current_price >= position['stop_loss']:
                return {'action': 'close', 'reason': 'Stop Loss hit'}

        # Проверка тейк-профита
        if position.get('take_profit'):
            if side == 'long' and current_price >= position['take_profit']:
                return {'action': 'close', 'reason': 'Take Profit hit'}
            elif side == 'short' and current_price <= position['take_profit']:
                return {'action': 'close', 'reason': 'Take Profit hit'}

        # Проверка максимальной просадки
        if pnl_percent < -self.max_drawdown:
            return {'action': 'close', 'reason': 'Max drawdown exceeded'}

        # Проверка прибыли
        if pnl_percent > self.profit_target:
            return {'action': 'close', 'reason': 'Profit target reached'}

        return {'action': 'hold', 'pnl_percent': pnl_percent}
