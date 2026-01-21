import pandas as pd
import logging

class LiquiditySweepDetector:
    def __init__(self, lookback=5):
        """
        Initialize with the number of candles to look back for swing high/low reference.
        """
        self.lookback = lookback

    def detect_sweeps(self, df: pd.DataFrame) -> list:
        """
        Detect liquidity sweeps in a DataFrame and return a list of sweeps.
        A sweep is defined as a wick piercing above/below recent high/low,
        then closing back inside the range (potential trap).
        """
        if df is None or len(df) <= self.lookback:
            logging.warning("Insufficient data to detect liquidity sweeps.")
            return []

        sweeps = []

        for i in range(self.lookback, len(df)):
            current = df.iloc[i]
            prev_highs = df.iloc[i - self.lookback:i]['high']
            prev_lows = df.iloc[i - self.lookback:i]['low']

            swing_high = prev_highs.max()
            swing_low = prev_lows.min()

            # Sweep of previous high: price spikes above but closes below
            if current['high'] > swing_high and current['close'] < swing_high:
                sweeps.append({
                    "type": "liquidity_sweep_high",
                    "index": i,
                    "price": current['high'],
                    "time": current.get('datetime', current.get('time')),
                    "confirmed": True
                })

            # Sweep of previous low: price dips below but closes above
            elif current['low'] < swing_low and current['close'] > swing_low:
                sweeps.append({
                    "type": "liquidity_sweep_low",
                    "index": i,
                    "price": current['low'],
                   "time": current.get('datetime', current.get('time')),
                    "confirmed": True
                })

        return sweeps
