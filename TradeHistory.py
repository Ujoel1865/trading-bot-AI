import MetaTrader5 as mt5
from datetime import datetime, timedelta
import time
import json
import os

TRADE_HISTORY_FILE = "trade_history.json"

class TradeHistory:
    def __init__(self):
        self.history = []

    def initialize_mt5(self):
        if not mt5.initialize():
            print("Failed to initialize MT5 connection")
            return False
        return True

    def fetch_closed_trades_last_days(self, days=7):
        start_date = datetime.now() - timedelta(days=days)
        end_date = datetime.now()
        closed_trades = mt5.history_deals_get(start_date, end_date)
        return closed_trades if closed_trades else []

    def get_order_sl_tp(self, order_id):
        order = mt5.history_orders_get(ticket=order_id)
        if order:
            order = order[0]
            return order.sl, order.tp
        return 0.0, 0.0

    def correlate_trades(self, closed_trades):
        trade_pairs = {}
        for trade in closed_trades:
            position_id = str(trade.position_id)
            if trade.entry == 0:
                trade_pairs[position_id] = {"entry": trade}
            elif trade.entry == 1 and position_id in trade_pairs:
                trade_pairs[position_id]["exit"] = trade
        return trade_pairs

    def load_trade_history(self):
        if os.path.exists(TRADE_HISTORY_FILE):
            try:
                with open(TRADE_HISTORY_FILE, "r") as file:
                    data = json.load(file)
                    if isinstance(data, list):
                        self.history = data
                    else:
                        print("Invalid format in trade history. Resetting.")
                        self.history = []
            except json.JSONDecodeError:
                print("Corrupt JSON. Starting fresh.")
                self.history = []
        else:
            self.history = []

    def save_trade_history(self):
        with open(TRADE_HISTORY_FILE, "w") as file:
            json.dump(self.history, file, indent=2)

    def update_trade_history(self):
        current_weekday = datetime.now().weekday()
        if current_weekday == 0 and os.path.exists(TRADE_HISTORY_FILE):
            print("\nNew trading week detected! Resetting trade history...\n")
            self.history = []
        else:
            self.load_trade_history()

        closed_trades = self.fetch_closed_trades_last_days(days=7)
        trade_pairs = self.correlate_trades(closed_trades)
        updated = False

        for position_id, trade in trade_pairs.items():
            entry = trade.get("entry")
            exit_trade = trade.get("exit")
            if not entry or not exit_trade:
                continue

            matched = False
            for h in self.history:
                if (
                    h.get("symbol") == entry.symbol and
                    h.get("entry_price") == round(entry.price, 2) and
                    h.get("exit_price") is None
                ):
                    h["exit_price"] = round(exit_trade.price, 2)
                    h["profit"] = round(exit_trade.profit, 2)
                    h["timestamp"] = datetime.utcfromtimestamp(exit_trade.time).isoformat()
                    matched = True
                    updated = True
                    break

            if not matched:
                # Check if same symbol and exit is None, to enrich instead of appending duplicate
                existing = next(
                    (t for t in self.history if t.get("symbol") == entry.symbol and t.get("exit_price") is None),
                    None
                )
                if existing:
                    existing["exit_price"] = round(exit_trade.price, 2)
                    existing["profit"] = round(exit_trade.profit, 2)
                    existing["timestamp"] = datetime.utcfromtimestamp(exit_trade.time).isoformat()
                    updated = True
                else:
                    trade_data = {
                        "symbol": entry.symbol,
                        "direction": "BUY" if entry.type == 0 else "SELL",
                        "timeframe": "15m",
                        "strategy": "Unknown + {} + {}".format(
                            "Bullish" if entry.type == 0 else "Bearish",
                            "BUY" if entry.type == 0 else "SELL"
                        ),
                        "entry_price": round(entry.price, 2),
                        "exit_price": round(exit_trade.price, 2),
                        "profit": round(exit_trade.profit, 2),
                        "timestamp": datetime.utcfromtimestamp(exit_trade.time).isoformat(),
                        "structure_zone": "unknown",
                        "trend_alignment": False,
                        "confirmed_patterns": [],
                        "indicator_snapshot": {},
                        "closed_by": "MT5",
                        "reason": "auto updated"
                    }
                    self.history.append(trade_data)
                    updated = True

        if updated:
            self.save_trade_history()
            print(f"✅ Trade history updated at {datetime.now().strftime('%H:%M:%S')}.")
        else:
            print("⚠️ No new trades were appended or updated.")

    def main(self):
        if not self.initialize_mt5():
            return
        try:
            while True:
                print(f"\nFetching closed trades for {datetime.now().strftime('%Y-%m-%d')}...\n")
                self.update_trade_history()
                print("\nWaiting for 2 minutes before next update...\n")
                time.sleep(120)
        except KeyboardInterrupt:
            print("\nScript stopped by user.")
        finally:
            mt5.shutdown()

if __name__ == "__main__":
    trade_history = TradeHistory()
    trade_history.main()
