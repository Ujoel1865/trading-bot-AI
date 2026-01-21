import MetaTrader5 as mt5
import pandas as pd
from datetime import datetime
import logging
import threading
import time


class MT5DataFetcher:
    def __init__(self, symbol="XAUUSD", timeframes=None, limit=200):
        if timeframes is None:
            timeframes = ['M5', 'M15', 'H1', 'H4', 'D1', 'W1']

        tf_map = {
            "M1": mt5.TIMEFRAME_M1,
            "M5": mt5.TIMEFRAME_M5,
            "M15": mt5.TIMEFRAME_M15,
            "M30": mt5.TIMEFRAME_M30,
            "H1": mt5.TIMEFRAME_H1,
            "H4": mt5.TIMEFRAME_H4,
            "D1": mt5.TIMEFRAME_D1,
            "W1": mt5.TIMEFRAME_W1
        }

        self.timeframes = {tf: tf_map[tf] for tf in timeframes if tf in tf_map}
        self.symbol = symbol
        self.limit = limit
        self.data = {}

        if not mt5.initialize():
            raise ConnectionError("MT5 Initialization failed: " + str(mt5.last_error()))
        else:
            print(f"[INIT] Connected to MetaTrader 5 for symbol: {self.symbol}")

    def fetch_historical_data(self, timeframe_label):
        timeframe = self.timeframes[timeframe_label]
        rates = mt5.copy_rates_from_pos(self.symbol, timeframe, 0, self.limit)

        if rates is None or len(rates) == 0:
            print(f"[{timeframe_label}] No historical data returned.")
            return pd.DataFrame()

        df = pd.DataFrame(rates)
        df['time'] = pd.to_datetime(df['time'], unit='s', utc=True)
        df = df.sort_values(by='time').reset_index(drop=True)
        return df

    def fetch_latest_candle(self, timeframe_label):
        timeframe = self.timeframes[timeframe_label]
        latest = mt5.copy_rates_from_pos(self.symbol, timeframe, 0, 1)

        if latest is None or len(latest) == 0:
            print(f"[{timeframe_label}] No latest candle data.")
            return pd.DataFrame()

        df = pd.DataFrame(latest)
        df['time'] = pd.to_datetime(df['time'], unit='s', utc=True)
        df.set_index('time', inplace=True)
        return df

    def print_tick(self):
        tick = mt5.symbol_info_tick(self.symbol)
        if tick:
            tick_time = datetime.utcfromtimestamp(tick.time)
            print(f"[TICK] {tick_time.strftime('%Y-%m-%d %H:%M:%S')} UTC | Bid: {tick.bid:.2f} | Ask: {tick.ask:.2f}")
        else:
            print("[TICK] No tick data available.")

    def start_real_time_stream(self, interval_sec=60, update_full_history=False):
        def stream_loop():
            while True:
                print(f"\n[REFRESH] {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC")

                self.print_tick()

                for tf_label in self.timeframes:
                    try:
                        latest_candle = self.fetch_latest_candle(tf_label)
                        if not latest_candle.empty:
                            row = latest_candle.iloc[-1]
                            print(f"[{tf_label}] {row.name} UTC | O: {row.open:.2f} H: {row.high:.2f} L: {row.low:.2f} C: {row.close:.2f}")
                        else:
                            print(f"[{tf_label}] Latest candle unavailable.")

                        if update_full_history:
                            df = self.fetch_historical_data(tf_label)
                            self.data[tf_label] = df
                            if not df.empty:
                                print(f"[{tf_label}] Last Historical Candle:\n{df.tail(1)}")

                    except Exception as e:
                        print(f"[ERROR] {tf_label}: {e}")

                time.sleep(interval_sec)

        threading.Thread(target=stream_loop, daemon=True).start()

    def shutdown(self):
        mt5.shutdown()
        print("[SHUTDOWN] MT5 connection closed.")


if __name__ == "__main__":
    fetcher = MT5DataFetcher(symbol="XAUUSD", timeframes=["M5", "M15", "H1", "H4", "D1", "W1"])

    print("\n[INIT] Fetching historical data...")
    for tf_label in fetcher.timeframes:
        data = fetcher.fetch_historical_data(tf_label)
        print(f"\n[{tf_label}] Last 3 candles:")
        if not data.empty:
            print(data.tail(3))
        else:
            print("No data available.")

    print("\n[STARTING STREAM] Live market monitoring...")
    fetcher.start_real_time_stream(interval_sec=60, update_full_history=False)

    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        print("\n[CTRL+C] Stopping...")
        fetcher.shutdown()