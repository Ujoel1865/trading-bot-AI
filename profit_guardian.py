# profit_guardian.py

import MetaTrader5 as mt5
import logging
import time
from datetime import datetime
import json
import os

class ProfitGuardian:
    def __init__(self, symbol, market_data, structure_analyzer, trade_history_path="trade_history.json"):
        self.symbol = symbol
        self.market_data = market_data
        self.structure_analyzer = structure_analyzer
        self.trade_history_path = trade_history_path
        self.active = True

    def start_live_monitoring(self, check_interval=60):
        logging.info(f"[{self.symbol}] ⏳ ProfitGuardian started live monitoring...")
        while self.active:
            positions = mt5.positions_get(symbol=self.symbol)
            if not positions:
                logging.info(f"[{self.symbol}] 🛑 No open trades left. Stopping monitoring.")
                break

            profitable_trades = [p for p in positions if p.profit > 0]
            if not profitable_trades:
                logging.info(f"[{self.symbol}] ⚠️ No profitable trades to guard. Waiting...")
                time.sleep(check_interval)
                continue

            self.structure_analyzer.multi_timeframe_analysis()  # Refresh structure
            structure = self.structure_analyzer.market_structure.get("5m", {})
            resistance_levels = structure.get("support_resistance", {}).get("resistance", [])
            support_levels = structure.get("support_resistance", {}).get("support", [])

            for trade in profitable_trades:
                current_price = mt5.symbol_info_tick(self.symbol).bid if trade.type == mt5.ORDER_TYPE_SELL else mt5.symbol_info_tick(self.symbol).ask

                if trade.type == mt5.ORDER_TYPE_SELL:
                    for support in support_levels:
                        if abs(current_price - support) <= 1.0:
                            self.close_trade(trade, current_price, "SELL profit protected near support")
                            break
                    for resistance in resistance_levels:
                        if abs(current_price - resistance) <= 1.0:
                            self.close_trade(trade, current_price, "SELL target hit at resistance")
                            break

                elif trade.type == mt5.ORDER_TYPE_BUY:
                    for resistance in resistance_levels:
                        if abs(current_price - resistance) <= 1.0:
                            self.close_trade(trade, current_price, "BUY profit protected near resistance")
                            break
                    for support in support_levels:
                        if abs(current_price - support) <= 1.0:
                            self.close_trade(trade, current_price, "BUY reversal warning at support")
                            break

            time.sleep(check_interval)

    def close_trade(self, trade, price, reason):
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "position": trade.ticket,
            "symbol": trade.symbol,
            "volume": trade.volume,
            "type": mt5.ORDER_TYPE_BUY if trade.type == mt5.ORDER_TYPE_SELL else mt5.ORDER_TYPE_SELL,
            "price": price,
            "deviation": 10,
            "magic": 0,
            "comment": f"Closed early by ProfitGuardian: {reason}"
        }

        result = mt5.order_send(request)
        if result.retcode == mt5.TRADE_RETCODE_DONE:
            logging.info(f"[{self.symbol}] ✅ Trade {trade.ticket} closed early at {price}. Reason: {reason}")
            self.log_to_trade_history(trade, price, reason)
        else:
            logging.warning(f"[{self.symbol}] ❌ Failed to close trade {trade.ticket}. Code: {result.retcode}")

    def log_to_trade_history(self, trade, close_price, reason):
        log_entry = {
            "ticket": trade.ticket,
            "symbol": trade.symbol,
            "volume": trade.volume,
            "type": "SELL" if trade.type == mt5.ORDER_TYPE_SELL else "BUY",
            "entry_price": trade.price_open,
            "exit_price": close_price,
            "profit": trade.profit,
            "time": datetime.now().isoformat(),
            "closed_by": "ProfitGuardian",
            "reason": reason
        }

        try:
            if os.path.exists(self.trade_history_path):
                with open(self.trade_history_path, "r") as f:
                    data = json.load(f)
            else:
                data = []

            data.append(log_entry)

            with open(self.trade_history_path, "w") as f:
                json.dump(data, f, indent=4)

            logging.info(f"[{self.symbol}] 📘 Trade logged successfully.")
        except Exception as e:
            logging.error(f"[{self.symbol}] ⚠️ Failed to log trade: {e}")
