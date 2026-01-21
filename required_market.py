import logging
import time
import MetaTrader5 as mt5
import datetime
import pytz

class RequiredMarket:
    def __init__(self):
        self.forex_symbols = ["XAUUSD"]  # Only XAUUSD
        self.broker_timezone = pytz.timezone("Europe/London")  # Change to your broker's timezone

    def is_market_open(self, symbol):
        """Checks if the market is open for XAUUSD."""
        now_utc = datetime.datetime.utcnow().replace(tzinfo=pytz.utc)
        now_broker = now_utc.astimezone(self.broker_timezone)
        weekday = now_broker.weekday()  # Monday = 0, Sunday = 6

        print(f"[DEBUG] Checking market status for {symbol} at {now_broker} (Broker Time)")

        if symbol == "XAUUSD":
            if weekday >= 5:  # Saturday (5) and Sunday (6)
                print(f"[DEBUG] {symbol} market is closed on weekends.")
                return False
            else:
                print(f"[DEBUG] {symbol} market is open.")
                return True
        
        print(f"[DEBUG] {symbol} is not recognized. Assuming market closed.")
        return False

    def get_symbols(self):
        """Returns the only available symbol: XAUUSD."""
        return self.forex_symbols

# Example usage
if __name__ == "__main__":
    market = RequiredMarket()
    print(f"Available symbols: {market.get_symbols()}")  # Should print ['XAUUSD']
    for symbol in market.get_symbols():
        print(f"{symbol} market open: {market.is_market_open(symbol)}")
