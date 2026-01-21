import logging
from marketdata import MarketData
from marketstructure import MarketStructureAnalyzer

# Setup basic logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

class StructureTestRunner:
    def __init__(self, symbol="XAUUSD", timeframes=["15m", "1h", "4h", "1d"]):
        self.symbol = symbol
        self.timeframes = timeframes
        self.market_data = MarketData(symbol=self.symbol)
        self.analyzer = MarketStructureAnalyzer(self.market_data, timeframes=self.timeframes)

    def run(self):
        print(f"\n🔍 Support & Resistance Zones for {self.symbol} on latest data")
        print("-----------------------------------------------------------")

        structure = self.analyzer.multi_timeframe_analysis()

        for tf in self.timeframes:
            tf_data = structure.get(tf)
            if not tf_data:
                print(f"[{tf.upper()}] No data available.")
                continue

            sr_zone = tf_data.get("support_resistance", {})
            support = sr_zone.get("support")
            resistance = sr_zone.get("resistance")

            if support is not None and resistance is not None:
                print(f"[{tf.upper()}] 🟩 Support: {support:.4f}, 🟥 Resistance: {resistance:.4f}")
            else:
                print(f"[{tf.upper()}] Support/Resistance not found.")

if __name__ == "__main__":
    tester = StructureTestRunner(symbol="XAUUSD")
    tester.run()
