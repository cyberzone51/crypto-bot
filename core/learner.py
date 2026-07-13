"""
Self-Learning System - Stable Version
"""
import sqlite3
import json
from datetime import datetime
from typing import Dict, List


class SelfLearningSystem:
    def __init__(self, db_path: str = "trading.db"):
        self.db_path = db_path
        self._init_learning_db()

    def _init_learning_db(self):
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()

        c.execute('''CREATE TABLE IF NOT EXISTS learning_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            indicator TEXT,
            old_weight REAL,
            new_weight REAL,
            win_rate_before REAL,
            win_rate_after REAL,
            improvement REAL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )''')

        c.execute('''CREATE TABLE IF NOT EXISTS news_sentiment (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            headline TEXT,
            sentiment REAL,
            impact TEXT,
            symbol TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )''')

        c.execute('''CREATE TABLE IF NOT EXISTS signal_verification (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            signal_id INTEGER,
            symbol TEXT,
            direction TEXT,
            entry_price REAL,
            current_price REAL,
            pnl_percent REAL,
            status TEXT,
            verified_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )''')

        conn.commit()
        conn.close()

    def learn_from_trades(self) -> Dict:
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()

        try:
            c.execute('''SELECT status, pnl FROM trades
                        WHERE status IN ('win', 'loss')
                        AND closed_at >= datetime('now', '-7 days')''')

            wins = 0
            losses = 0
            total_pnl = 0

            for row in c.fetchall():
                if row[0] == 'win':
                    wins += 1
                else:
                    losses += 1
                total_pnl += row[1] or 0

            total = wins + losses
            win_rate = (wins / total * 100) if total > 0 else 0

            recommendations = []
            if win_rate > 60:
                recommendations.append({
                    'indicator': 'overall',
                    'action': 'increase',
                    'win_rate': win_rate,
                    'reason': f'High win rate: {win_rate:.1f}%'
                })
            elif win_rate < 40:
                recommendations.append({
                    'indicator': 'overall',
                    'action': 'decrease',
                    'win_rate': win_rate,
                    'reason': f'Low win rate: {win_rate:.1f}%'
                })

            conn.close()

            return {
                'total_trades': total,
                'wins': wins,
                'losses': losses,
                'win_rate': win_rate,
                'total_pnl': total_pnl,
                'recommendations': recommendations
            }
        except Exception as e:
            conn.close()
            return {'error': str(e), 'recommendations': []}

    def get_learning_report(self) -> Dict:
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()

        try:
            c.execute('''SELECT COUNT(*) as total,
                         SUM(CASE WHEN status = 'win' THEN 1 ELSE 0 END) as wins
                         FROM trades WHERE status IN ('win', 'loss')''')
            row = c.fetchone()
            total = row[0] or 0
            wins = row[1] or 0

            c.execute('''SELECT COUNT(*) FROM learning_history''')
            adjustments = c.fetchone()[0] or 0

            conn.close()

            return {
                'total_trades': total,
                'current_win_rate': (wins / total * 100) if total > 0 else 0,
                'total_adjustments': adjustments,
                'successful_adjustments': adjustments,
                'recommendations': []
            }
        except Exception as e:
            conn.close()
            return {
                'total_trades': 0,
                'current_win_rate': 0,
                'total_adjustments': 0,
                'successful_adjustments': 0,
                'recommendations': []
            }

    def verify_signal(self, signal_data: Dict, current_price: float) -> Dict:
        entry = signal_data.get('entry_price', 0)
        direction = signal_data.get('direction', 'long')

        if entry == 0:
            return {'status': 'error', 'pnl_percent': 0}

        if direction == 'long':
            pnl = (current_price - entry) / entry * 100
        else:
            pnl = (entry - current_price) / entry * 100

        if pnl > 2:
            status = 'win'
        elif pnl < -2:
            status = 'loss'
        else:
            status = 'open'

        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()
        c.execute('''INSERT INTO signal_verification
                    (signal_id, symbol, direction, entry_price,
                     current_price, pnl_percent, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?)''',
                 (signal_data.get('id'), signal_data.get('symbol'),
                  direction, entry, current_price, pnl, status))
        conn.commit()
        conn.close()

        return {
            'status': status,
            'pnl_percent': pnl,
            'message': f"{'WIN' if status == 'win' else 'LOSS' if status == 'loss' else 'OPEN'}: {pnl:+.2f}%"
        }

    def get_verification_report(self) -> List[Dict]:
        conn = sqlite3.connect(self.db_path)
        c = conn.cursor()

        try:
            c.execute('''SELECT symbol, direction, entry_price, current_price,
                        pnl_percent, status, verified_at
                        FROM signal_verification
                        ORDER BY verified_at DESC LIMIT 20''')

            reports = []
            for row in c.fetchall():
                reports.append({
                    'symbol': row[0],
                    'direction': row[1],
                    'entry': row[2],
                    'current': row[3],
                    'pnl': row[4],
                    'status': row[5],
                    'verified_at': row[6]
                })

            conn.close()
            return reports
        except:
            conn.close()
            return []
