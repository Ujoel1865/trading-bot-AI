import os
import json
import logging
from datetime import datetime, timedelta
import MetaTrader5 as mt5
import pandas as pd

class TradeMonitor:
    def __init__(self, symbol="XAUUSD", log_file="trade_monitor_log.json"):
        self.symbol = symbol
        self.log_file = log_file
        self.active_trades = []  # List of {entry_price, direction, time}
        self.load_previous_logs()

    def load_previous_logs(self):
        if os.path.exists(self.log_file):
            try:
                with open(self.log_file, 'r') as f:
                    self.logs = json.load(f)
            except Exception:
                self.logs = []
        else:
            self.logs = []

    def save_logs(self):
        with open(self.log_file, 'w') as f:
            json.dump(self.logs, f, indent=4)

    def track_trade(self, entry_price, direction, timestamp):
        self.active_trades.append({
            "entry_price": entry_price,
            "direction": direction,
            "timestamp": timestamp
        })

    def analyze_market(self, timeframe='M1', lookback_minutes=5):
        utc_from = datetime.utcnow() - timedelta(minutes=lookback_minutes)
        rates = mt5.copy_rates_from(self.symbol, getattr(mt5, timeframe), utc_from, lookback_minutes)
        if rates is None or len(rates) < 3:
            return None

        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        return df

    def detect_trapped_sellers(self, df, entry_price):
        # Logic: long wicks below support + price still closes above
        recent = df.tail(3)
        for _, row in recent.iterrows():
            wick = row['open'] - row['low'] if row['open'] > row['close'] else row['close'] - row['low']
            body = abs(row['open'] - row['close'])
            if wick > body * 1.5 and row['close'] > entry_price:
                return True
        return False

    def detect_aggressive_sellers(self, df, entry_price):
        # Logic: strong large red candles breaking below entry
        red_candles = df[(df['close'] < df['open']) & (df['close'] < entry_price)]
        for _, row in red_candles.iterrows():
            body = abs(row['close'] - row['open'])
            range_ = row['high'] - row['low']
            if body > range_ * 0.6:
                return True
        return False

    def monitor(self):
        if not self.active_trades:
            return

        df = self.analyze_market()
        if df is None:
            return

        for trade in self.active_trades:
            entry = trade['entry_price']
            direction = trade['direction']
            time_opened = trade['timestamp']
            notes = []

            if self.detect_trapped_sellers(df, entry):
                notes.append("trapped_sellers_detected")

            if self.detect_aggressive_sellers(df, entry):
                notes.append("aggressive_sellers_detected")

            if notes:
                log_entry = {
                    "symbol": self.symbol,
                    "entry_price": entry,
                    "direction": direction,
                    "detected_flags": notes,
                    "timestamp": datetime.utcnow().isoformat()
                }
                self.logs.append(log_entry)
                self.save_logs()
                logging.info(f"[TradeMonitor] Flags: {notes} near trade at {entry}")

        # Clear trades after one check (or extend logic to track ongoing trades)
        self.active_trades.clear()
