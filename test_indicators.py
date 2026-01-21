import logging
from marketdata import MarketData
import pandas as pd

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

def test_indicators_on_timeframes(symbol="XAUUSD", timeframes=['5m', '15m', '1h', '4h']):
    print(f"\n[TESTING INDICATORS] Running indicator tests on {symbol} across timeframes...\n")

    # Initialize MarketData, which applies all indicators (Bollinger first, then RSI, etc.)
    market_data = MarketData(symbol=symbol, timeframes=timeframes)

    for tf in timeframes:
        print(f"\n=== {symbol} | Timeframe: {tf} ===")
        df = market_data.get_indicator_data(tf)

        if df is None or df.empty:
            print(f"[ERROR] No data available for {tf}")
            continue

        # Select only the columns that are actually present
        expected_columns = [
            'time', 'close', 
            'SMA_14', 'EMA_14', 'RSI_14', 'RSI_override',
            'MACD', 'MACD_signal', 'MACD_hist',
            'BB_upper', 'BB_lower', 'BB_middle', 'BB_trend_signal',
            'Stoch_K', 'Stoch_D',
            'ATR_14',
            'Fractal_High', 'Fractal_Low',
            'ADX_14',
            'Volume_MA', 'Price_Volume',
            'bullish_engulfing', 'bearish_engulfing'
        ]
        available_columns = [col for col in expected_columns if col in df.columns]

        # Print the last 5 rows of the indicators
        print(df[available_columns].tail(5))

        # Save to CSV for inspection
        output_path = f"indicator_output_{symbol}_{tf}.csv"
        df.to_csv(output_path, index=False)
        print(f"[INFO] Saved {tf} data to '{output_path}'")

if __name__ == "__main__":
    test_indicators_on_timeframes()
