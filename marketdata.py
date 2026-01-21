import MetaTrader5 as mt5
import pandas as pd
import logging
import time
import threading

# Import all indicator modules
from indicators import SMA, EMA, RSI, MACD, BollingerBands, StochasticOscillator, ATR, Fractals, ADX, VolumeAnalysis, CandlestickAnalysis

class MarketData:
    def __init__(self, symbol, timeframes=['5m', '15m', '1h', '4h', '1d', '1w'], historical_count=100):
        self.symbol = symbol
        self.timeframes = timeframes
        self.data = {}
        self.max_retries = 3
        self.retry_delay = 5
        self.refresh_interval = 60  # seconds
        self.historical_count = historical_count

        # Initialize all indicators with their default parameters
        self.sma = SMA(period=14)
        self.ema = EMA(period=14)
        self.rsi = RSI(period=14)
        self.macd = MACD(fast_period=12, slow_period=26, signal_period=9)
        self.bollinger = BollingerBands(period=20)
        self.stochastic = StochasticOscillator(period=14)
        self.atr = ATR(period=14)
        self.fractals = Fractals()
        self.adx = ADX(period=14)
        self.volume_analysis = VolumeAnalysis(period=14)
        self.candlestick_analysis = CandlestickAnalysis()

        if self.initialize_mt5():
            threading.Thread(target=self.auto_refresh, daemon=True).start()

    def initialize_mt5(self):
        if not mt5.initialize():
            logging.error("MT5 initialization failed.")
            return False
        logging.info("MT5 initialized successfully.")
        return True

    def timeframe_to_mt5(self, timeframe):
        mapping = {
            '1m': mt5.TIMEFRAME_M1,
            '5m': mt5.TIMEFRAME_M5,
            '15m': mt5.TIMEFRAME_M15,
            '1h': mt5.TIMEFRAME_H1,
            '4h': mt5.TIMEFRAME_H4,
            '1d': mt5.TIMEFRAME_D1,
            '1w': mt5.TIMEFRAME_W1
        }
        return mapping.get(timeframe, mt5.TIMEFRAME_M1)

    def fetch_historical_data(self, timeframe, count):
        retries = 0
        while retries < self.max_retries:
            logging.debug(f"Fetching historical data for {self.symbol} on timeframe {timeframe} (Attempt {retries + 1})...")
            rates = mt5.copy_rates_from_pos(self.symbol, self.timeframe_to_mt5(timeframe), 0, count)
            if rates is not None and len(rates) > 0:
                df = pd.DataFrame(rates)
                df['time'] = pd.to_datetime(df['time'], unit='s')
                self.data[timeframe] = df
                logging.info(f"Successfully retrieved historical data for {self.symbol} on timeframe {timeframe}.")
                logging.debug(f"Fetched Historical Data (first 5 rows):\n{df.head()}")
                return df
            retries += 1
            logging.warning(f"Failed to retrieve historical data for {self.symbol} on {timeframe}. Retrying {retries}/{self.max_retries}")
            time.sleep(self.retry_delay)

        logging.error(f"Failed to retrieve historical data for {self.symbol} on {timeframe} after {self.max_retries} attempts.")
        return None

    def fetch_latest_data(self, timeframe):
        retries = 0
        while retries < self.max_retries:
            logging.debug(f"Fetching latest market data for {self.symbol} on timeframe {timeframe} (Attempt {retries + 1})...")
            rates = mt5.copy_rates_from_pos(self.symbol, self.timeframe_to_mt5(timeframe), 0, 1)
            if rates is not None and len(rates) > 0:
                df = pd.DataFrame(rates)
                df['time'] = pd.to_datetime(df['time'], unit='s')

                # Fix: use pd.concat instead of append (deprecated)
                if timeframe in self.data:
                    self.data[timeframe] = pd.concat([self.data[timeframe], df], ignore_index=True)
                else:
                    self.data[timeframe] = df

                logging.info(f"Successfully retrieved latest data for {self.symbol} on timeframe {timeframe}.")
                logging.debug(f"Fetched Latest Data (new row):\n{df.tail(1)}")
                return df
            retries += 1
            logging.warning(f"Failed to retrieve latest market data for {self.symbol} on {timeframe}. Retrying {retries}/{self.max_retries}")
            time.sleep(self.retry_delay)

        logging.error(f"Failed to retrieve latest data for {self.symbol} on {timeframe} after {self.max_retries} attempts.")
        return None

    def apply_indicators(self, df):
        if df is None or df.empty:
            logging.warning(f"No data provided for applying indicators.")
            return df

        # Apply all indicators to the DataFrame
        df = self.sma.calculate(df)
        df = self.ema.calculate(df)
        df = self.rsi.calculate(df)
        df = self.macd.calculate(df)
        df = self.bollinger.calculate(df)
        df = self.stochastic.calculate(df)
        df = self.atr.calculate(df)
        df = self.fractals.calculate(df)
        df = self.adx.calculate(df)
        df = self.volume_analysis.calculate(df)
        df = self.candlestick_analysis.calculate(df)

        logging.info(f"Indicators applied successfully.")
        return df

    def get_indicator_data(self, timeframe):
        """Fetch historical data first and then update with live data."""
        df = self.fetch_historical_data(timeframe, self.historical_count)
        if df is not None and not df.empty:
            df = self.apply_indicators(df)
            self.fetch_latest_data(timeframe)
            return df
        else:
            logging.error(f"No data available for {self.symbol} on timeframe {timeframe}")
            return None


    def get_historical_data(self, timeframe="5m", limit=100):
        from_timeframe_map = {
            "1m": mt5.TIMEFRAME_M1,
            "5m": mt5.TIMEFRAME_M5,
            "15m": mt5.TIMEFRAME_M15,
            "1h": mt5.TIMEFRAME_H1,
            "4h": mt5.TIMEFRAME_H4,
            "1d": mt5.TIMEFRAME_D1,
            "1w": mt5.TIMEFRAME_W1
        }

        if timeframe not in from_timeframe_map:
            raise ValueError(f"Unsupported timeframe: {timeframe}")

        rates = mt5.copy_rates_from_pos(self.symbol, from_timeframe_map[timeframe], 0, limit)
        if rates is None:
            raise RuntimeError("Failed to retrieve rates from MT5")

        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s')
        return df


    def auto_refresh(self):
        """Auto refresh data and apply indicators every refresh interval."""
        while True:
            logging.info(f"Starting auto-refresh cycle for {self.symbol}...")
            try:
                for timeframe in self.timeframes:
                    df = self.get_indicator_data(timeframe)
                    if df is not None:
                        self.data[timeframe] = df
                        logging.info(f"Data updated with indicators for {self.symbol} on {timeframe}.")
                    else:
                        logging.warning(f"Failed to update data for {self.symbol} on {timeframe}.")
            except Exception as e:
                logging.error(f"Unexpected error in auto-refresh: {e}")
            time.sleep(self.refresh_interval)

# Main execution example
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    market_data = MarketData(symbol='XAUUSD', timeframes=['5m', '15m', '1h', '4h', '1d', '1w'])
