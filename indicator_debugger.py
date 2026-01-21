import MetaTrader5 as mt5
import pandas as pd
import logging
from indicators import SMA, EMA, RSI, MACD, BollingerBands, StochasticOscillator, ATR, Fractals, ADX, VolumeAnalysis, CandlestickAnalysis

class IndicatorDebugger:
    def __init__(self, symbol="XAUUSD", timeframe=mt5.TIMEFRAME_M15, bars=100):
        self.symbol = symbol
        self.timeframe = timeframe
        self.bars = bars
        self.df = pd.DataFrame()

    def fetch_data(self):
        rates = mt5.copy_rates_from_pos(self.symbol, self.timeframe, 0, self.bars)
        if rates is None or len(rates) == 0:
            logging.warning(f"No data fetched for {self.symbol} at {self.timeframe}")
            return pd.DataFrame()
        df = pd.DataFrame(rates)
        df["time"] = pd.to_datetime(df["time"], unit="s")
        return df

    def apply_indicators(self, df):
        df = SMA(14).calculate(df)
        df = EMA(14).calculate(df)
        df = RSI(14).calculate(df)
        df = MACD().calculate(df)
        df = BollingerBands().calculate(df)
        df = StochasticOscillator().calculate(df)
        df = ATR().calculate(df)
        df = Fractals().calculate(df)
        df = ADX().calculate(df)
        df = VolumeAnalysis().calculate(df)
        df = CandlestickAnalysis().calculate(df)
        return df

    def run(self):
        if not mt5.initialize():
            logging.error("Failed to initialize MT5")
            return

        logging.info(f"Fetching and analyzing indicators for {self.symbol}")
        df = self.fetch_data()
        if df.empty:
            return

        df = self.apply_indicators(df)
        print(df.tail(10)[[
            "time", "close", "SMA_14", "EMA_14", "RSI_14",
            "MACD", "MACD_signal", "MACD_hist",
            "BB_upper", "BB_middle", "BB_lower",
            "Stoch_K", "Stoch_D", "ATR_14",
            "ADX_14", "Volume_MA", "Price_Volume",
            "bullish_engulfing", "bearish_engulfing"
        ]])

if __name__ == "__main__":
    debugger = IndicatorDebugger(symbol="XAUUSD", timeframe=mt5.TIMEFRAME_M15)
    debugger.run()
