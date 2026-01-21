import logging
import numpy as np
import MetaTrader5 as mt5
from datetime import datetime, timedelta
import json
import os
import sys
from TradeHistory import TradeHistory  # Import TradeHistory class to load trade history

# Ensure logging is set to DEBUG to capture all messages
logging.basicConfig(level=logging.DEBUG, format="%(levelname)s: %(message)s")

# Define the Piip class for predefined pip values
class Piip:
    pip_values = {
        'XAUUSD': 0.10,
        'GBPJPY': 0.008,
        'EURUSD': 0.0001,
        'USDJPY': 0.01,
    }

    @classmethod
    def get_pip_value(cls, symbol):
        return cls.pip_values.get(symbol, 0)

class RiskManager:
    def __init__(self, account_balance, risk_per_trade=0.01, max_daily_loss=0.022, max_weekly_loss=0.06):
        self.account_balance = account_balance
        self.risk_per_trade = risk_per_trade
        self.max_daily_loss = max_daily_loss
        self.max_weekly_loss = max_weekly_loss
        self.daily_loss = 0
        self.weekly_loss = 0
        self.recent_profit_loss = []
        self.detected_price = None
        self.trade_history_file = "trade_history.json"

    def get_pip_value(self, symbol):
        if isinstance(symbol, (int, float)):
            self.detected_price = symbol
            logging.info(f"✅ Saved detected price: {self.detected_price}")
            logging.warning(f"⚠️ Auto-correcting detected price {symbol} to 'XAUUSD' in get_pip_value().")
            symbol = "XAUUSD"

        pip_value = Piip.get_pip_value(symbol)

        if pip_value == 0:
            logging.error(f"❌ Error: Pip value for {symbol} is not defined.")
        else:
            logging.debug(f"[DEBUG] Pip value for {symbol}: {pip_value}")

        return pip_value

    def get_detected_price(self):
        if self.detected_price is not None:
            logging.info(f"ℹ️ Retrieved detected price: {self.detected_price}")
        else:
            logging.debug("[DEBUG] No detected price stored yet.")
        return self.detected_price

    def calculate_lot_size(self, symbol, stop_loss_pips, market_condition, liquidity_sweep=False, trade_count=1):
        risk_amount = self.account_balance * (self.risk_per_trade / trade_count)
        pip_value = self.get_pip_value(symbol)

        if pip_value == 0 or stop_loss_pips == 0:
            logging.error(f"❌ Invalid pip value or stop loss pips for {symbol}.")
            return 0

        base_lot_size = risk_amount / (stop_loss_pips * pip_value)

        if market_condition == "BREAKOUT":
            lot_size_range = (0.11, 0.5)
        elif market_condition == "CONSOLIDATION":
            lot_size_range = (0.01, 0.02)
        else:
            lot_size_range = (0.05, 0.15)

        lot_size = base_lot_size * np.random.uniform(lot_size_range[0], lot_size_range[1])

        if liquidity_sweep:
            logging.info("✅ Liquidity sweep detected: Using smaller initial lot size.")
            lot_size *= 0.5

        return round(lot_size, 2)

    def calculate_stop_loss(self, entry_price, atr, atr_multiplier=1.0):
        if atr <= 0:
            logging.error("❌ ATR must be positive for stop loss calculation.")
            return None

        stop_loss = entry_price - (atr * atr_multiplier)
        logging.info(f"✅ Stop loss set at {stop_loss} (ATR Multiplier: {atr_multiplier})")
        return stop_loss

    def calculate_take_profit(self, entry_price, atr, openai_feedback=None, default_reward_risk_ratio=2.0):
        if atr <= 0:
            logging.error("❌ ATR must be positive for take profit calculation.")
            return None

        reward_risk_ratio = openai_feedback.get("reward_risk_ratio", default_reward_risk_ratio) if openai_feedback else default_reward_risk_ratio
        take_profit = entry_price + (atr * reward_risk_ratio)
        logging.info(f"✅ Take profit set at {take_profit} (Reward-Risk Ratio: {reward_risk_ratio})")
        return take_profit

    def update_daily_loss(self, trade_result):
        self.recent_profit_loss.append(trade_result)

        if trade_result < 0:
            self.daily_loss += abs(trade_result)

        if len(self.recent_profit_loss) > 10:
            self.recent_profit_loss.pop(0)

    def get_daily_loss_from_history(self):
        history_instance = TradeHistory()
        trade_history = history_instance.history
        today = datetime.today().date()
        today_loss = 0

        for trade in trade_history:
            close_time = datetime.strptime(trade['close_time'], "%Y-%m-%d %H:%M:%S").date()
            if close_time == today:
                today_loss += trade['profit']

        logging.info(f"✅ Today's loss from history: {today_loss}")
        return today_loss

    def get_weekly_loss_from_history(self):
        history_instance = TradeHistory()
        trade_history = history_instance.history
        current_week_start = datetime.now() - timedelta(days=datetime.now().weekday())
        current_week_loss = 0

        for trade in trade_history:
            close_time = datetime.strptime(trade['close_time'], "%Y-%m-%d %H:%M:%S")
            if close_time >= current_week_start:
                current_week_loss += trade['profit']

        logging.info(f"✅ This week's loss from history: {current_week_loss}")
        return current_week_loss

    def check_risk(self):
        self.daily_loss = self.get_daily_loss_from_history()
        self.weekly_loss = self.get_weekly_loss_from_history()

        max_daily_loss_amount = self.account_balance * self.max_daily_loss
        max_weekly_loss_amount = self.account_balance * self.max_weekly_loss

        if self.daily_loss >= max_daily_loss_amount:
            logging.warning("⚠️ Daily loss limit reached. Stopping trading for today.")
            return False

        if self.weekly_loss >= max_weekly_loss_amount:
            logging.warning("⚠️ Weekly loss limit reached. Stopping trading for the week.")
            return False

        return True

    def reset_daily_limits(self):
        self.daily_loss = 0
        logging.info("🔄 Daily loss tracking reset.")

    def reset_weekly_limits(self):
        self.weekly_loss = 0
        logging.info("🔄 Weekly loss tracking reset.")

    def check_symbol_availability(self, symbol):
        symbols = mt5.symbols_get()
        available_symbols = [symbol.name for symbol in symbols]
        if symbol not in available_symbols:
            logging.error(f"❌ Symbol {symbol} is not available in MetaTrader 5.")
            return False
        return True

# Example test to verify logging
if __name__ == "__main__":
    risk_manager = RiskManager(account_balance=10000)

    if risk_manager.check_risk():
        print("✅ Risk check passed.")
    else:
        print("❌ Risk limits exceeded.")
