import MetaTrader5 as mt5
import pandas as pd
import numpy as np
import logging
from datetime import datetime

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Initialize MT5
if not mt5.initialize():
    logging.error("MT5 initialization failed.")
    quit()

# Parameters
symbol = "XAUUSD"
timeframes = {
    "M5": mt5.TIMEFRAME_M5,
    "M15": mt5.TIMEFRAME_M15,
    "H1": mt5.TIMEFRAME_H1,
    "H4": mt5.TIMEFRAME_H4,
    "D1": mt5.TIMEFRAME_D1,
    "W1": mt5.TIMEFRAME_W1
}
data_limit = 300  # Number of bars to fetch

# Fetch data from MT5
def fetch_data(symbol, timeframe, limit):
    logging.info(f"Fetching data for {symbol} on {timeframe} timeframe.")
    rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, limit)
    if rates is None or len(rates) == 0:
        logging.warning(f"No data fetched for {symbol} on {timeframe}.")
        return pd.DataFrame()

    df = pd.DataFrame(rates)
    df['time'] = pd.to_datetime(df['time'], unit='s')
    logging.info(f"Fetched {len(df)} rows of data for {symbol} on {timeframe}.")
    return df

# === INDICATOR CLASSES ===

class SMA:
    def __init__(self, period=14):
        self.period = period

    def calculate(self, df):
        df[f'SMA_{self.period}'] = df['close'].rolling(window=self.period).mean()

        # Price position relative to SMA
        df['SMA_position'] = np.where(df['close'] > df[f'SMA_{self.period}'], 'above', 'below')

        # Distance from SMA
        df['SMA_distance'] = abs(df['close'] - df[f'SMA_{self.period}'])

        # SMA momentum (is price moving closer or further away)
        df['SMA_prev_distance'] = df['SMA_distance'].shift(1)
        df['SMA_momentum'] = np.where(
            df['SMA_distance'] > df['SMA_prev_distance'], 'moving away', 'approaching'
        )

        # Generate SMA summary for OpenAI interpretation
        df['SMA_summary'] = 'Price is ' + df['SMA_position'] + ' SMA (' + \
            df['SMA_momentum'] + ').'

        df.drop(columns=['SMA_prev_distance'], inplace=True)

        return df



class EMA:
    def __init__(self, period=14):
        self.period = period

    def calculate(self, df):
        ema_col = f'EMA_{self.period}'
        df[ema_col] = df['close'].ewm(span=self.period, adjust=False).mean()

        # --- EMA Position ---
        df['EMA_position'] = np.where(df['close'] > df[ema_col], 'above', 'below')

        # --- EMA Distance (momentum strength) ---
        df['EMA_distance'] = abs(df['close'] - df[ema_col])

        # --- EMA Momentum (is price approaching or moving away?) ---
        df['EMA_momentum'] = np.where(
            df['EMA_position'] == 'above',
            np.where(df['close'].diff() > 0, 'moving away', 'approaching'),
            np.where(df['close'].diff() < 0, 'moving away', 'approaching')
        )

        # --- Human-readable EMA Summary ---
        df['EMA_summary'] = (
            "Price is " + df['EMA_position'] +
            " EMA (" + df['EMA_momentum'] + ")."
        )

        return df


class RSI:
    def __init__(self, period=14):
        self.period = period

    def calculate(self, df):
        delta = df['close'].diff()
        gain = np.where(delta > 0, delta, 0)
        loss = np.where(delta < 0, -delta, 0)
        avg_gain = pd.Series(gain).rolling(window=self.period).mean()
        avg_loss = pd.Series(loss).rolling(window=self.period).mean()
        rs = avg_gain / avg_loss
        df[f'RSI_{self.period}'] = 100 - (100 / (1 + rs))

        if 'BB_trend_signal' in df.columns:
            df['RSI_override'] = ((df[f'RSI_{self.period}'] > 70) | (df[f'RSI_{self.period}'] < 30)) & (df['BB_trend_signal'] != 'none')
        else:
            df['RSI_override'] = False
        return df


class MACD:
    def __init__(self, fast_period=12, slow_period=26, signal_period=9):
        self.fast_period = fast_period
        self.slow_period = slow_period
        self.signal_period = signal_period

    def calculate(self, df):
        df['MACD_line'] = df['close'].ewm(span=self.fast_period, adjust=False).mean() - \
                          df['close'].ewm(span=self.slow_period, adjust=False).mean()
        df['MACD_signal'] = df['MACD_line'].ewm(span=self.signal_period, adjust=False).mean()
        df['MACD_histogram'] = df['MACD_line'] - df['MACD_signal']
        df['MACD_prev_hist'] = df['MACD_histogram'].shift(1)

        # Crossover direction
        df['MACD_direction'] = np.where(df['MACD_line'] > df['MACD_signal'], "Bullish crossover",
                                 np.where(df['MACD_line'] < df['MACD_signal'], "Bearish crossover", "No crossover"))

        # Histogram momentum
        df['MACD_momentum'] = np.where(abs(df['MACD_histogram']) > abs(df['MACD_prev_hist']),
                                       "increasing", "weakening")

        # Histogram zone and bias
        df['MACD_zone'] = np.where(df['MACD_histogram'] > 0, "above zero", "below zero")
        df['MACD_bias'] = np.where(df['MACD_histogram'] > 0, "bullish", "bearish")

        # Final MACD summary
        df['MACD_summary'] = df['MACD_direction'] + ". Histogram " + df['MACD_momentum'] + " " + \
                             df['MACD_zone'] + ", suggesting " + df['MACD_bias'] + " momentum."

        return df



class BollingerBands:
    def __init__(self, period=20):
        self.period = period

    def calculate(self, df):
        sma = df['close'].rolling(window=self.period).mean()
        std = df['close'].rolling(window=self.period).std()
        df['BB_middle'] = sma
        df['BB_upper'] = sma + (2 * std)
        df['BB_lower'] = sma - (2 * std)

        df['BB_width'] = df['BB_upper'] - df['BB_lower']
        df['BB_bias'] = df['close'] - df['BB_middle']

        df['BB_trend'] = np.where(
            df['BB_width'] > df['BB_width'].rolling(5).mean(), 'expanding',
            np.where(df['BB_width'] < df['BB_width'].rolling(5).mean(), 'squeezing', 'neutral')
        )

        def assign_band_position(row):
            try:
                bins = [-float('inf'), row['BB_lower'], row['BB_middle'], row['BB_upper'], float('inf')]
                labels = ["below_lower", "lower_band", "middle_band", "upper_band"]
                return pd.cut([row['close']], bins=bins, labels=labels)[0]
            except Exception:
                return None

        df['BB_band_position'] = df.apply(assign_band_position, axis=1)

        df['BB_trend_signal'] = 'none'
        condition_up = (df['close'] > df['BB_upper']) & (df['close'].shift() > df['BB_upper'].shift())
        condition_down = (df['close'] < df['BB_lower']) & (df['close'].shift() < df['BB_lower'].shift())
        condition_flat = (abs(df['BB_upper'] - df['BB_lower']) < (0.01 * df['BB_middle']))
        df.loc[condition_up, 'BB_trend_signal'] = 'upper_trend'
        df.loc[condition_down, 'BB_trend_signal'] = 'lower_trend'
        df.loc[condition_flat, 'BB_trend_signal'] = 'flat'

        def compute_bias(row):
            if row['BB_trend'] == 'expanding' and row['BB_band_position'] == 'upper_band':
                return "trend_continuation"
            elif row['BB_trend'] == 'squeezing' and row['BB_band_position'] == 'middle_band':
                return "consolidation"
            elif row['BB_band_position'] in ['lower_band', 'below_lower'] and row['BB_trend'] == 'expanding':
                return "potential_reversal"
            else:
                return "neutral"

        df['BB_bias'] = df.apply(compute_bias, axis=1)
        return df


class StochasticOscillator:
    def __init__(self, period=14):
        self.period = period

    def calculate(self, df):
        low_min = df['low'].rolling(window=self.period).min()
        high_max = df['high'].rolling(window=self.period).max()
        df['Stoch_K'] = 100 * ((df['close'] - low_min) / (high_max - low_min))
        df['Stoch_D'] = df['Stoch_K'].rolling(window=3).mean()
        return df


class ATR:
    def __init__(self, period=14):
        self.period = period

    def calculate(self, df):
        df['H-L'] = df['high'] - df['low']
        df['H-C'] = abs(df['high'] - df['close'].shift())
        df['L-C'] = abs(df['low'] - df['close'].shift())
        df['TR'] = df[['H-L', 'H-C', 'L-C']].max(axis=1)
        df[f'ATR_{self.period}'] = df['TR'].rolling(window=self.period).mean()
        df.drop(['H-L', 'H-C', 'L-C', 'TR'], axis=1, inplace=True)
        return df


class Fractals:
    def __init__(self):
        pass

    def calculate(self, df):
        df['Fractal_High'] = df['high'][(df['high'].shift(2) < df['high']) &
                                        (df['high'].shift(1) < df['high']) &
                                        (df['high'].shift(-1) < df['high']) &
                                        (df['high'].shift(-2) < df['high'])]
        df['Fractal_Low'] = df['low'][(df['low'].shift(2) > df['low']) &
                                      (df['low'].shift(1) > df['low']) &
                                      (df['low'].shift(-1) > df['low']) &
                                      (df['low'].shift(-2) > df['low'])]
        return df


class ADX:
    def __init__(self, period=14):
        self.period = period

    def calculate(self, df):
        df['TR'] = np.maximum.reduce([
            df['high'] - df['low'],
            abs(df['high'] - df['close'].shift()),
            abs(df['low'] - df['close'].shift())
        ])
        df['+DM'] = np.where((df['high'] - df['high'].shift()) > (df['low'].shift() - df['low']),
                             np.maximum(df['high'] - df['high'].shift(), 0), 0)
        df['-DM'] = np.where((df['low'].shift() - df['low']) > (df['high'] - df['high'].shift()),
                             np.maximum(df['low'].shift() - df['low'], 0), 0)

        tr_smooth = df['TR'].rolling(window=self.period).mean()
        plus_di = 100 * (df['+DM'].rolling(window=self.period).mean() / tr_smooth)
        minus_di = 100 * (df['-DM'].rolling(window=self.period).mean() / tr_smooth)
        dx = (abs(plus_di - minus_di) / (plus_di + minus_di)) * 100
        df[f'ADX_{self.period}'] = dx.rolling(window=self.period).mean()

        df.drop(['TR', '+DM', '-DM'], axis=1, inplace=True)
        return df


class VolumeAnalysis:
    def __init__(self, period=14):
        self.period = period

    def calculate(self, df):
        df['Volume_MA'] = df['tick_volume'].rolling(window=self.period).mean()
        df['Price_Volume'] = df['close'] * df['tick_volume']
        return df


class CandlestickAnalysis:
    def __init__(self):
        pass

    def calculate(self, df):
        df['bullish_engulfing'] = ((df['close'] > df['open']) &
                                   (df['close'].shift() < df['open'].shift()) &
                                   (df['open'] <= df['close'].shift()) &
                                   (df['close'] >= df['open'].shift())).astype(int)

        df['bearish_engulfing'] = ((df['close'] < df['open']) &
                                   (df['close'].shift() > df['open'].shift()) &
                                   (df['open'] >= df['close'].shift()) &
                                   (df['close'] <= df['open'].shift())).astype(int)

        return df
