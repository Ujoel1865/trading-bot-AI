import MetaTrader5 as mt5
import json
import os
from datetime import datetime, timedelta

TRADE_HISTORY_FILE = "trade_history.json"

def initialize_mt5():
    if not mt5.initialize():
        print("❌ Failed to initialize MT5.")
        return False
    print("✅ MT5 initialized successfully.")
    return True

def remove_duplicates(trades):
    seen = set()
    unique_trades = []
    for trade in trades:
        key = (
            trade.get("symbol"),
            trade.get("timeframe"),
            trade.get("entry_price"),
            trade.get("exit_price"),
            trade.get("profit"),
            trade.get("timestamp"),
        )
        if key not in seen:
            seen.add(key)
            unique_trades.append(trade)
    if len(unique_trades) < len(trades):
        print(f"🧹 Removed {len(trades) - len(unique_trades)} duplicate trades.")
        save_trade_history(unique_trades)
    return unique_trades

def load_trade_history():
    if not os.path.exists(TRADE_HISTORY_FILE):
        print("⚠️ No trade_history.json file found.")
        return []
    with open(TRADE_HISTORY_FILE, "r") as f:
        trades = json.load(f)
    return remove_duplicates(trades)

def save_trade_history(data):
    with open(TRADE_HISTORY_FILE, "w") as f:
        json.dump(data, f, indent=2)
    print("💾 trade_history.json updated.")

def fetch_mt5_closed_trades(days=20):
    start_date = datetime.now() - timedelta(days=days)
    end_date = datetime.now()
    return mt5.history_deals_get(start_date, end_date) or []

def correlate_trades(mt5_trades):
    pairs = {}
    for trade in mt5_trades:
        pos_id = str(trade.position_id)
        if trade.entry == 0:
            pairs[pos_id] = {"entry": trade}
        elif trade.entry == 1 and pos_id in pairs:
            pairs[pos_id]["exit"] = trade
    return pairs

def compare_with_history(history, mt5_pairs):
    total = len(history)
    null_entries = [t for t in history if t.get("exit_price") is None or t.get("profit") is None]
    unmatched = []

    for h in history:
        matched = False
        for pair in mt5_pairs.values():
            entry = pair.get("entry")
            exit_trade = pair.get("exit")
            if not entry or not exit_trade:
                continue
            if h.get("symbol") == entry.symbol and round(h.get("entry_price", 0), 2) == round(entry.price, 2):
                matched = True
                break
        if not matched:
            unmatched.append(h)

    print(f"\n📊 Total trades in history: {total}")
    print(f"❓ Trades with missing exit data: {len(null_entries)}")
    print(f"🔍 Trades not matched in MT5 history: {len(unmatched)}\n")

    if null_entries:
        print("⛔ Null Trades:")
        for t in null_entries:
            print(f" - {t['symbol']} @ {t['entry_price']} | Time: {t['timestamp']}")
    
    if unmatched:
        print("\n⚠️ Unmatched Trades:")
        for t in unmatched:
            print(f" - {t['symbol']} @ {t['entry_price']} | Time: {t['timestamp']}")

    # Remove null entries
    if null_entries:
        cleaned = [t for t in history if t not in null_entries]
        save_trade_history(cleaned)
    else:
        print("✅ No null trades to delete.")

if __name__ == "__main__":
    if initialize_mt5():
        trade_history = load_trade_history()
        mt5_trades = fetch_mt5_closed_trades()
        mt5_pairs = correlate_trades(mt5_trades)
        print("\n🔍 Scanning and comparing trade history...")
        compare_with_history(trade_history, mt5_pairs)
        mt5.shutdown()
