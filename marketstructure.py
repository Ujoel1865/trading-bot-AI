import logging
from marketdata import MarketData
import required_market  # Ensure your symbols come from here
import pandas as pd
from liquidity_sweep import LiquiditySweepDetector  # ✅ New import

class MarketStructureAnalyzer:
    def __init__(self, market_data, timeframes=['5m', '15m', '1h', '4h', '1d', '1w']):
        """
        Initialize the Market Structure Analyzer with market data instance and timeframes.
        """
        self.market_data = market_data  # MarketData instance
        self.symbol = market_data.symbol
        self.timeframes = timeframes
        self.market_structure = {}

    def fetch_candles(self, timeframe):
        """
        Fetch historical candles for a given timeframe.
        """
        data = self.market_data.fetch_historical_data(timeframe, self.market_data.historical_count)
        if data is None or data.empty:
            logging.error(f"[{self.symbol}][{timeframe}] No candle data available.")
            return None
        return data

    def identify_support_resistance(self, data):
        """
        Identify support and resistance levels.
        """
        if data is not None:
            highest_high = data['high'].max()
            lowest_low = data['low'].min()
            return {'resistance': highest_high, 'support': lowest_low}
        return None

    def detect_liquidity_zones(self, data):
        """
        Detect liquidity zones based on price consolidation.
        """
        if data is not None:
            data['range'] = data['high'] - data['low']
            avg_range = data['range'].tail(20).mean()
            liquidity_zones = data[data['range'] < avg_range]

            if not liquidity_zones.empty:
                if 'datetime' in liquidity_zones.columns:
                    return liquidity_zones[['datetime', 'low', 'high']]
                else:
                    logging.warning(f"[{self.symbol}] 'datetime' column not found. Available: {liquidity_zones.columns}")
                    return liquidity_zones[['time', 'low', 'high']]

        return None

    def identify_order_blocks(self, data):
        """
        Placeholder for order block identification logic.
        """
        return None

    def detect_trend(self, data):
        """
        Detect market trend based on the most recent candle.
        """
        if data is not None:
            if data['close'].iloc[-1] > data['open'].iloc[-1]:
                return "Bullish"
            else:
                return "Bearish"
        return None

    def detect_breakouts(self, data):
        """
        Detect breakouts based on closing above resistance or below support
        with volume and trend confirmation.
        """
        if data is None or len(data) < 20:
            return None

        support_resistance = self.identify_support_resistance(data)
        trend = self.detect_trend(data)

        recent_candle = data.iloc[-1]
        avg_volume = data['tick_volume'].tail(20).mean()
        breakout_volume = recent_candle['tick_volume']

        breakout = None

        if recent_candle['close'] > support_resistance['resistance']:
            if breakout_volume > avg_volume and trend == "Bullish":
                breakout = "Bullish Breakout"

        elif recent_candle['close'] < support_resistance['support']:
            if breakout_volume > avg_volume and trend == "Bearish":
                breakout = "Bearish Breakdown"

        return breakout

    def is_hammer(self, index, data):
        candle = data.iloc[index]
        body = abs(candle['close'] - candle['open'])
        candle_range = candle['high'] - candle['low']
        lower_shadow = candle['open'] - candle['low'] if candle['close'] > candle['open'] else candle['close'] - candle['low']
        upper_shadow = candle['high'] - candle['close'] if candle['close'] > candle['open'] else candle['high'] - candle['open']
        return body <= candle_range * 0.3 and lower_shadow >= body * 2 and upper_shadow <= body * 0.3

    def is_inverted_hammer(self, index, data):
        candle = data.iloc[index]
        body = abs(candle['close'] - candle['open'])
        candle_range = candle['high'] - candle['low']
        lower_shadow = candle['open'] - candle['low'] if candle['close'] > candle['open'] else candle['close'] - candle['low']
        upper_shadow = candle['high'] - candle['close'] if candle['close'] > candle['open'] else candle['high'] - candle['open']
        return body <= candle_range * 0.3 and upper_shadow >= body * 2 and lower_shadow <= body * 0.3

    def is_bullish_engulfing(self, index, data):
        current = data.iloc[index]
        previous = data.iloc[index - 1]
        return (current['close'] > current['open'] and previous['close'] < previous['open'] and
                current['open'] < previous['close'] and current['close'] > previous['open'])

    def is_bearish_engulfing(self, index, data):
        current = data.iloc[index]
        previous = data.iloc[index - 1]
        return (current['close'] < current['open'] and previous['close'] > previous['open'] and
                current['open'] > previous['close'] and current['close'] < previous['open'])

    def determine_structure_zone(self, price, support, resistance):
        if support is not None and price <= support + 2:
            return "support"
        elif resistance is not None and price >= resistance - 2:
            return "resistance"
        else:
            return "mid"


    def detect_candlestick_patterns(self, data):
        patterns = []
        for i in range(1, len(data)):
            if self.is_hammer(i, data):
                patterns.append(f"Hammer at index {i}")
            if self.is_inverted_hammer(i, data):
                patterns.append(f"Inverted Hammer at index {i}")
            if self.is_bullish_engulfing(i, data):
                patterns.append(f"Bullish Engulfing at index {i}")
            if self.is_bearish_engulfing(i, data):
                patterns.append(f"Bearish Engulfing at index {i}")
        return patterns


    def calculate_trend_slope(self, df):
        slope = (df['close'].iloc[-1] - df['close'].iloc[-10]) / 10
        return {
            "value": round(slope, 5),
            "direction": "Bullish" if slope > 0 else "Bearish" if slope < 0 else "Sideways"
        }

    def recent_candle_momentum(self, df):
        closes = df['close'].tail(4).values
        if all(closes[i] < closes[i+1] for i in range(len(closes)-1)):
            return "Higher Highs"
        elif all(closes[i] > closes[i+1] for i in range(len(closes)-1)):
            return "Lower Lows"
        return "Mixed"



    def multi_timeframe_analysis(self):
        """
        Perform market structure analysis for each configured timeframe.
        """
        for tf in self.timeframes:
            data = self.fetch_candles(tf)
            if data is None:
                logging.warning(f"Skipping {self.symbol} {tf}: no data.")
                continue

            # Get enriched indicator data
            indicator_data = self.market_data.get_indicator_data(tf)
            if indicator_data is not None:
                indicator_data.rename(columns={'time': 'datetime'}, inplace=True)
                data = indicator_data

            patterns = self.detect_candlestick_patterns(data)

            # ✅ Liquidity sweep detection
            sweep_detector = LiquiditySweepDetector(lookback=5)
            sweeps = sweep_detector.detect_sweeps(data)

            current_price = data["close"].iloc[-1]
            s_r = self.identify_support_resistance(data)  # Use for support/resistance logic only
            support = s_r["support"] if s_r else None
            resistance = s_r["resistance"] if s_r else None
            zone = self.determine_structure_zone(current_price, support, resistance)

            self.market_structure[tf] = {                
                "support_resistance": self.identify_support_resistance(data),
                "liquidity_zones": self.detect_liquidity_zones(data),
                "order_blocks": self.identify_order_blocks(data),
                "trend": self.detect_trend(data),
                "breakouts": self.detect_breakouts(data),
                "candlestick_patterns": patterns,
                "liquidity_sweeps": sweeps,  # ✅ Added here
                "zone": zone  # ✅
            }

            logging.info(f"[{self.symbol}][{tf}] Market structure analysis complete.")

        return self.market_structure