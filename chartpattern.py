import plotly.graph_objects as go
import pandas as pd
import time
from data_fetcher import MT5DataFetcher
from datetime import datetime
import threading
import webbrowser
import os
import numpy as np
from scipy.signal import find_peaks

class ChartPatternRecognizer:
    def __init__(self, symbol="XAUUSD", timeframe="M15", limit=200):
        self.symbol = symbol
        self.timeframe = timeframe
        self.limit = limit
        self.fetcher = MT5DataFetcher(symbol=symbol, timeframes=[timeframe], limit=limit)
        self.dynamic_threshold = 0.2

        self.lookback_windows = {
            "M5": 30,
            "M15": 40,
            "H1": 50,
            "H4": 60,
            "D1": 80,
            "W1": 100
        }
        self.window = self.lookback_windows.get(self.timeframe, 50)

    def detect_patterns(self, df: pd.DataFrame) -> dict:
        if df.empty or len(df) < 10:
            return {}

        df = df.tail(self.window).copy()
        self.dynamic_threshold = (df['high'] - df['low']).mean() * 0.6
        patterns = {}

        checks = {
            "Double Top": self._detect_double_top,
            "Head and Shoulders": self._detect_head_and_shoulders,
            "Triple Top": self._detect_triple_top,
            "Triple Bottom": self._detect_triple_bottom,
            "Falling Wedge": self._detect_falling_wedge,
            "Rising Wedge": self._detect_rising_wedge,
            "Rounding Bottom": self._detect_rounding_bottom,
            "Diamond Top": self._detect_diamond_top,
            "Diamond Bottom": self._detect_diamond_bottom,
            "Bullish Flag": self._detect_bullish_flag,
            "Bearish Flag": self._detect_bearish_flag,
            "Pennants": self._detect_pennants,
            "Symmetrical Triangle": self._detect_symmetrical_triangle,
            "Ascending Triangle": self._detect_ascending_triangle,
            "Descending Triangle": self._detect_descending_triangle,
            "Rectangle (Channel)": self._detect_rectangle_channel,
            "Cup and Handle": self._detect_cup_and_handle,
            "Gaps": self._detect_gaps,
            "Island Reversal": self._detect_island_reversal
        }

        for name, func in checks.items():
            result = func(df)
            if isinstance(result, dict):
                result['confirmed'] = self._confirm_pattern(df)
                patterns[name] = result
            else:
                patterns[name] = {
                    "found": False,
                    "confirmed": False,
                    "price": None,
                    "time": None
                }

        return patterns

    def _confirm_pattern(self, df):
        recent_close = df['close'].iloc[-1]
        recent_open = df['open'].iloc[-1]
        price_movement = abs(recent_close - recent_open)
        return price_movement > (self.dynamic_threshold * 0.5)

    def _format_result(self, df, idx):
        return {
            "found": True,
            "price": float(df['close'].iloc[idx]),
            "time": str(df['time'].iloc[idx])
        }

    def _detect_falling_wedge(self, df):
        highs = df['high'].values
        lows = df['low'].values
        high_trend = np.polyfit(range(len(highs)), highs, 1)[0]
        low_trend = np.polyfit(range(len(lows)), lows, 1)[0]
        if high_trend < 0 and low_trend < 0 and abs(high_trend) > abs(low_trend * 0.8):
            return self._format_result(df, -1)
        return False

    def _detect_rising_wedge(self, df):
        highs = df['high'].values
        lows = df['low'].values
        high_trend = np.polyfit(range(len(highs)), highs, 1)[0]
        low_trend = np.polyfit(range(len(lows)), lows, 1)[0]
        if high_trend > 0 and low_trend > 0 and abs(low_trend) < abs(high_trend * 0.8):
            return self._format_result(df, -1)
        return False

    def _detect_double_top(self, df):
        highs = df['high'].values
        peaks, _ = find_peaks(highs, distance=3)
        if len(peaks) < 2:
            return False
        for i in range(len(peaks) - 1):
            peak1, peak2 = peaks[i], peaks[i + 1]
            if abs(highs[peak1] - highs[peak2]) < self.dynamic_threshold:
                valley = np.min(df['low'].values[peak1:peak2])
                if valley < min(highs[peak1], highs[peak2]) - self.dynamic_threshold:
                    return self._format_result(df, peak2)
        return False

    def _detect_head_and_shoulders(self, df):
        highs = df['high'].values
        peaks, _ = find_peaks(highs, distance=3)
        if len(peaks) < 3:
            return False
        for i in range(len(peaks) - 2):
            left, head, right = peaks[i], peaks[i + 1], peaks[i + 2]
            if highs[left] < highs[head] and highs[right] < highs[head] and abs(highs[left] - highs[right]) < self.dynamic_threshold:
                return self._format_result(df, right)
        return False

    def _detect_triple_top(self, df):
        highs = df['high'].values
        peaks, _ = find_peaks(highs, distance=3)
        if len(peaks) < 3:
            return False
        for i in range(len(peaks) - 2):
            h1, h2, h3 = highs[peaks[i]], highs[peaks[i+1]], highs[peaks[i+2]]
            if abs(h1 - h2) < self.dynamic_threshold and abs(h2 - h3) < self.dynamic_threshold:
                return self._format_result(df, peaks[i+2])
        return False

    def _detect_triple_bottom(self, df):
        lows = df['low'].values
        troughs, _ = find_peaks(-lows, distance=3)
        if len(troughs) < 3:
            return False
        for i in range(len(troughs) - 2):
            l1, l2, l3 = lows[troughs[i]], lows[troughs[i+1]], lows[troughs[i+2]]
            if abs(l1 - l2) < self.dynamic_threshold and abs(l2 - l3) < self.dynamic_threshold:
                return self._format_result(df, troughs[i+2])
        return False

    def _detect_rounding_bottom(self, df):
        lows = df['low'].rolling(window=5).mean()
        if lows.iloc[-5] > lows.iloc[-3] < lows.iloc[-1]:
            return self._format_result(df, -1)
        return False

    def _detect_diamond_top(self, df):
        highs = df['high'].rolling(window=3).mean()
        if highs.iloc[-5] < highs.iloc[-3] and highs.iloc[-3] > highs.iloc[-1]:
            return self._format_result(df, -1)
        return False

    def _detect_diamond_bottom(self, df):
        lows = df['low'].rolling(window=3).mean()
        if lows.iloc[-5] > lows.iloc[-3] and lows.iloc[-3] < lows.iloc[-1]:
            return self._format_result(df, -1)
        return False

    def _detect_bullish_flag(self, df):
        df = df.copy()
        df['returns'] = df['close'].pct_change()
        recent_surge = df['returns'][-20:].sum()
        if recent_surge < 0.015:
            return False
        flag_zone = df[-10:]
        max_range = flag_zone['high'].max() - flag_zone['low'].min()
        avg_body = (df['high'] - df['low']).mean()
        if max_range > avg_body * 2:
            return False
        if df['close'].iloc[-1] > flag_zone['high'].max():
            return self._format_result(df, -1)
        return False

    def _detect_bearish_flag(self, df):
        df = df.copy()
        df['returns'] = df['close'].pct_change()
        recent_drop = df['returns'][-20:].sum()
        if recent_drop > -0.015:
            return False
        flag_zone = df[-10:]
        max_range = flag_zone['high'].max() - flag_zone['low'].min()
        avg_body = (df['high'] - df['low']).mean()
        if max_range > avg_body * 2:
            return False
        if df['close'].iloc[-1] < flag_zone['low'].min():
            return self._format_result(df, -1)
        return False

    def _detect_pennants(self, df):
        highs = df['high'].values[-5:]
        lows = df['low'].values[-5:]
        spread = [highs[i] - lows[i] for i in range(5)]
        if max(spread) - min(spread) < self.dynamic_threshold:
            return self._format_result(df, -1)
        return False

    def _detect_symmetrical_triangle(self, df):
        highs = df['high'].values[-5:]
        lows = df['low'].values[-5:]
        if highs[0] > highs[1] > highs[2] and lows[0] < lows[1] < lows[2]:
            return self._format_result(df, -1)
        return False

    def _detect_ascending_triangle(self, df):
        highs = df['high'].values[-5:]
        lows = df['low'].values[-5:]
        if highs[0] < highs[1] < highs[2] and lows[0] < lows[1] < lows[2]:
            return self._format_result(df, -1)
        return False

    def _detect_descending_triangle(self, df):
        highs = df['high'].values[-5:]
        lows = df['low'].values[-5:]
        if highs[0] > highs[1] > highs[2] and lows[0] > lows[1] > lows[2]:
            return self._format_result(df, -1)
        return False

    def _detect_rectangle_channel(self, df):
        highs = df['high'].values[-10:]
        lows = df['low'].values[-10:]
        if max(highs) - min(highs) < self.dynamic_threshold and max(lows) - min(lows) < self.dynamic_threshold:
            return self._format_result(df, -1)
        return False

    def _detect_cup_and_handle(self, df):
        lows = df['low'].rolling(window=3).mean()
        if lows.iloc[-5] > lows.iloc[-3] < lows.iloc[-1]:
            return self._format_result(df, -1)
        return False

    def _detect_gaps(self, df):
        if abs(df['open'].iloc[-1] - df['close'].iloc[-2]) > self.dynamic_threshold:
            return self._format_result(df, -1)
        return False

    def _detect_island_reversal(self, df):
        if df['low'].iloc[-2] > df['high'].iloc[-3] and df['high'].iloc[-1] < df['low'].iloc[-2]:
            return self._format_result(df, -1)
        return False