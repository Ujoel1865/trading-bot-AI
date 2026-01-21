import MetaTrader5 as mt5
import logging
import time

from marketdata import MarketData
from marketstructure import MarketStructureAnalyzer

# Setup logging
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')

# Initialize MT5
if not mt5.initialize():
    logging.error("MT5 initialization failed")
    raise RuntimeError("MT5 initialization failed")
else:
    logging.info("MT5 initialized successfully")

# Define symbol
symbol = "XAUUSD"

try:
    # Initialize MarketData (auto-refreshing inside)
    market_data = MarketData(symbol=symbol)

    # MarketStructureAnalyzer
    market_structure_analyzer = MarketStructureAnalyzer(market_data=market_data)

    # Continuous sync loop
    while True:
        try:
            logging.info("Running live multi-timeframe analysis...")

            market_structure = market_structure_analyzer.multi_timeframe_analysis()

            for timeframe, structure in market_structure.items():
                logging.info(f"\nMarket structure for {symbol} on {timeframe}:\n{structure}")

        except Exception as inner_error:
            logging.error(f"Live analysis error: {inner_error}", exc_info=True)

        # Wait before next refresh (should match or be longer than MarketData refresh_interval)
        time.sleep(60)

except Exception as outer_error:
    logging.error(f"Critical error in main loop: {outer_error}", exc_info=True)
