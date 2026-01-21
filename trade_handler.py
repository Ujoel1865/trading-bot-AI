import MetaTrader5 as mt5
import logging
import json
import os
from datetime import datetime, timedelta
from risk_manager import RiskManager

# Set up logging
logging.basicConfig(filename="trade_log.log", level=logging.DEBUG, format="%(asctime)s - %(message)s")

# Path to MT5 Terminal
MT5_PATH = "C:\\Program Files\\MetaTrader 5 Terminal\\terminal64.exe"
MT5_LOGIN = USER NAME
MT5_PASSWORD = "YOUR PASSWORD"
MT5_SERVER = "Deriv-Demo"
TRADE_HISTORY_PATH = "trade_history.json"

class TradeHandler:
    def __init__(self, account_balance, risk_manager):
        self.connect_mt5()
        account_info = mt5.account_info()
        if account_info is None:
            logging.error("Failed to retrieve account information.")
            raise Exception("Failed to retrieve account information.")
        self.account_balance = account_balance
        self.risk_manager = risk_manager

    def connect_mt5(self):
        if not mt5.initialize(path=MT5_PATH, login=MT5_LOGIN, password=MT5_PASSWORD, server=MT5_SERVER):
            logging.error("MT5 initialization failed! Check login details or terminal path.")
            raise Exception("MT5 initialization failed. Ensure the terminal path and credentials are correct.")
        logging.info(f"Connected to MT5 successfully! Account: {MT5_LOGIN}")

    def place_trade(self, symbol, direction, context):
        logging.debug(f"Attempting to place trade for {symbol} with direction {direction}")

        if direction not in ["BUY", "SELL"]:
            logging.warning(f"Invalid trade direction for {symbol}: {direction}. Trade aborted.")
            return {"status": "Failed", "reason": "Invalid trade signal."}

        atr = self.calculate_atr(symbol)
        if atr is None:
            logging.warning("ATR calculation failed. Trade aborted.")
            return {"status": "Failed", "reason": "ATR calculation error."}

        stop_loss_points = int(atr / mt5.symbol_info(symbol).point)
        market_condition = context.get("market_condition", "NORMAL")
        lot_size = self.risk_manager.calculate_lot_size(symbol, stop_loss_points, market_condition)
        logging.debug(f"Calculated lot size: {lot_size} for {symbol}")

        symbol_info = mt5.symbol_info(symbol)
        min_volume = symbol_info.volume_min
        max_volume = symbol_info.volume_max
        step_volume = symbol_info.volume_step

        lot_size = max(min_volume, min(max_volume, round(lot_size / step_volume) * step_volume))
        logging.debug(f"Adjusted lot size: {lot_size} after constraints check for {symbol}")

        if lot_size <= 0:
            logging.warning(f"Invalid lot size after adjustment for {symbol}. Trade aborted.")
            return {"status": "Failed", "reason": "Lot size adjustment error."}

        if not self.risk_manager.check_risk():
            logging.warning("Trading halted due to risk management constraints.")
            return {"status": "Failed", "reason": "Risk management constraints."}

        tick = mt5.symbol_info_tick(symbol)
        price = tick.ask if direction == "BUY" else tick.bid
        sl, tp = self.calculate_stop_loss_take_profit(symbol, price, direction, stop_loss_points)

        if sl is None or tp is None:
            logging.warning(f"SL/TP calculation error for {symbol}. Trade aborted.")
            return {"status": "Failed", "reason": "SL/TP calculation error."}

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": lot_size,
            "type": mt5.ORDER_TYPE_BUY if direction == "BUY" else mt5.ORDER_TYPE_SELL,
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": 10,
            "magic": 1001,
            "comment": "Automated trade",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_FOK,
        }

        result = mt5.order_send(request)
        logging.debug(f"Full order response: {result}")

        if result.retcode == mt5.TRADE_RETCODE_DONE:
            logging.info(f"Trade executed successfully: {direction} {symbol}, Lot: {lot_size}, Entry: {price}, SL: {sl}, TP: {tp}")

            closed_trade = {
                "symbol": symbol,
                "direction": direction,
                "timeframe": context.get("timeframe"),
                "strategy": context.get("strategy"),
                "entry_price": price,
                "exit_price": None,
                "profit": None,
                "timestamp": context.get("timestamp"),
                "structure_zone": context.get("structure_zone"),
                "trend_alignment": context.get("trend_alignment", context.get("timeframe_confirmed")),
                "confirmed_patterns": context.get("confirmed_patterns", []),
                "indicator_snapshot": context.get("indicator_snapshot", {})
            }

            self.append_trade_history(closed_trade)

            return {
                "ticket": result.order,
                "symbol": symbol,
                "direction": direction,
                "lot_size": lot_size,
                "entry_price": price,
                "stop_loss": sl,
                "take_profit": tp,
                "profit": None,
                "status": "Success"
            }
        else:
            error_msg = f"Trade failed for {symbol}: {result.comment}, Retcode: {result.retcode}. Full Response: {result}"
            logging.error(f"ERROR: {error_msg}")
            return {"status": "Failed", "reason": error_msg}

    def append_trade_history(self, trade):
        try:
            if not os.path.exists(TRADE_HISTORY_PATH):
                with open(TRADE_HISTORY_PATH, "w") as file:
                    json.dump([trade], file, indent=2)
            else:
                with open(TRADE_HISTORY_PATH, "r") as file:
                    try:
                        history = json.load(file)
                        if not isinstance(history, list):
                            history = []
                    except:
                        history = []

                history.append(trade)

                with open(TRADE_HISTORY_PATH, "w") as file:
                    json.dump(history, file, indent=2)
        except Exception as e:
            logging.error(f"Failed to write to trade history: {e}")

    def update_trade_history_with_closures(self):
        try:
            if not os.path.exists(TRADE_HISTORY_PATH):
                logging.warning("Trade history file not found for updating closures.")
                return

            with open(TRADE_HISTORY_PATH, "r") as file:
                history = json.load(file)

            recent_closures = self.get_recent_closed_trades()
            updated = False

            for trade in history:
                if trade["exit_price"] is not None:
                    continue

                for closed in recent_closures:
                    if (trade["symbol"] == closed["symbol"] and
                        trade["direction"] == closed["direction"] and
                        abs(trade["entry_price"] - closed["entry_price"]) <= 0.05):

                        trade["exit_price"] = closed["exit_price"]
                        trade["profit"] = closed["profit"]
                        updated = True
                        print(f"✅ Match: {trade['symbol']} | Entry: {trade['entry_price']} → Exit: {trade['exit_price']} | Profit: {trade['profit']}")
                        break

            if updated:
                with open(TRADE_HISTORY_PATH, "w") as file:
                    json.dump(history, file, indent=2)
                logging.info("Trade history updated with closed trade outcomes.")

        except Exception as e:
            logging.error(f"Error updating trade history with closures: {e}")

    def calculate_stop_loss_take_profit(self, symbol, entry_price, direction, stop_loss_points):
        point = mt5.symbol_info(symbol).point
        if direction == "BUY":
            stop_loss = entry_price - stop_loss_points * point
            take_profit = entry_price + stop_loss_points * point
        else:
            stop_loss = entry_price + stop_loss_points * point
            take_profit = entry_price - stop_loss_points * point
        return stop_loss, take_profit

    def calculate_atr(self, symbol, period=14):
        rates = mt5.copy_rates_from_pos(symbol, mt5.TIMEFRAME_M15, 0, period + 1)
        if rates is None or len(rates) < period:
            return None

        tr = []
        for i in range(1, len(rates)):
            high = rates[i]['high']
            low = rates[i]['low']
            prev_close = rates[i - 1]['close']
            tr_val = max(high - low, abs(high - prev_close), abs(low - prev_close))
            tr.append(tr_val)

        atr = sum(tr) / len(tr)
        logging.debug(f"Calculated ATR for {symbol}: {atr}")
        return atr

    def get_recent_closed_trades(self, days=7):
        deals = mt5.history_deals_get(datetime.now() - timedelta(days=days), datetime.now())
        if deals is None:
            logging.warning("No recent deals found from MT5.")
            return []

        positions = {}
        for deal in deals:
            if deal.position_id not in positions:
                positions[deal.position_id] = []
            positions[deal.position_id].append(deal)

        closed_trades = []
        for pos_id, group in positions.items():
            entry_deal = next((d for d in group if d.entry == mt5.DEAL_ENTRY_IN), None)
            exit_deal = next((d for d in group if d.entry == mt5.DEAL_ENTRY_OUT), None)

            if entry_deal and exit_deal:
                closed_trades.append({
                    "symbol": entry_deal.symbol,
                    "direction": "BUY" if entry_deal.type == mt5.ORDER_TYPE_BUY else "SELL",
                    "entry_price": round(entry_deal.price, 2),
                    "exit_price": round(exit_deal.price, 2),
                    "profit": round(exit_deal.profit, 2),
                    "time_closed": datetime.fromtimestamp(exit_deal.time).isoformat()
                })

        return closed_trades
