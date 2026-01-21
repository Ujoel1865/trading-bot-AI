from chartpattern import ChartPatternRecognizer
from data_fetcher import MT5DataFetcher
import MetaTrader5 as mt5
import winsound
import time
from datetime import datetime

symbol = "XAUUSD"
timeframes = ["M5", "M15", "H1", "H4", "D1", "W1"]
limit = 200

while True:
    current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    print(f"\n{'='*70}")
    print(f"🕒 New Pattern Scan - {current_time}")
    print(f"{'='*70}")

    if not mt5.initialize():
        print("[MT5 ERROR] Initialization failed:", mt5.last_error())
        time.sleep(30)
        continue

    fetcher = MT5DataFetcher(symbol=symbol, timeframes=timeframes, limit=limit)
    confirmed_any = False

    for tf in timeframes:
        print(f"\n{'-'*60}")
        print(f"[INFO] Fetching and analyzing: {symbol} ({tf})")
        df = fetcher.fetch_historical_data(tf)

        if df is None or df.empty:
            print(f"[ERROR] No data fetched for {symbol} ({tf}) timeframe.")
            continue

        recognizer = ChartPatternRecognizer(symbol=symbol, timeframe=tf, limit=limit)
        patterns_found = recognizer.detect_patterns(df)

        print(f"\n[TEST] Chart Pattern Detection on {symbol} ({tf})")
        for name, result in patterns_found.items():
            found = result.get("found", False)
            confirmed = result.get("confirmed", False)
            if found:
                confirm_msg = '✅ Confirmed' if confirmed else '⚠️ Not Confirmed'
                print(f"  • {name}: ✅ Found | {confirm_msg}", end="")
                if confirmed:
                    confirmation_price = result.get("price", "N/A")
                    confirmation_time = result.get("time", "N/A")
                    print(f" | 📍 Price: {confirmation_price} at ⏰ {confirmation_time}")
                    confirmed_any = True
                else:
                    print()
            else:
                print(f"  • {name}: ❌ Not Found")

    if confirmed_any:
        print("🔔 [ALERT] Confirmed pattern detected! Beep sounding...")
        winsound.Beep(1000, 500)

    mt5.shutdown()
    print(f"[⏳] Sleeping 4.5 minutes before next scan...\n{'='*70}")
    time.sleep(270)
