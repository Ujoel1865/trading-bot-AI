import MetaTrader5 as mt5
import openai
import pandas as pd
import time
import logging
from datetime import datetime
import json
import os
import numpy as np
from json import JSONEncoder
from pandas import Timestamp
from collections import defaultdict
import TradeHistory
from marketdata import MarketData
from risk_manager import RiskManager
from trade_handler import TradeHandler
from required_market import RequiredMarket
from MarketNewsAnalyzer import MarketNewsAnalyzer
from chart import CandleStickVisualizer
from marketstructure import MarketStructureAnalyzer
from profit_guardian import ProfitGuardian
import threading
from evolve import Evolver
from chartpattern import ChartPatternRecognizer
from TradeHistory import TradeHistory
import update_trade_history

# Logging setup
logging.basicConfig(filename="debug_log.log", level=logging.DEBUG, format="%(asctime)s - %(levelname)s - %(message)s")

# API and Constants
openai.api_key = " //PASTE YOUR OPEN AI KEY// "
OPENAI_MODEL = "gpt-4o-mini"
MT5_LOGIN = 40386057
MT5_PASSWORD = "Ujoel1865@"
MT5_SERVER = "Deriv-Demo"
ACTIVE_MARKET_HOURS = [(7, 11), (13, 19), (1, 7)]
TRADE_HISTORY_PATH = "trade_history.json"
FEEDBACK_PATH = "strategy_feedback.json"

TIMEFRAME_MAP = {"15m": "M15", "1h": "H1", "4h": "H4"}
CANDLE_DURATION_HOURS = {"15m": 0.25, "1h": 1.25, "4h": 4}

last_openai_request = 0
last_openai_response = {"decision": "HOLD", "confidence": 0.0}
last_closed_trade_time = defaultdict(lambda: datetime.min)

strategy_feedback = []
def load_strategy_feedback():
    global strategy_feedback
    if os.path.exists(FEEDBACK_PATH):
        try:
            with open(FEEDBACK_PATH, "r") as f:
                data = json.load(f)
                recent = [d for d in data if "timestamp" in d and datetime.fromisoformat(d["timestamp"]) > datetime.utcnow() - pd.Timedelta(days=2)]
                daily_feedback = [d for d in recent if "Daily" in d.get("label", "")]
                weekly_feedback = [d for d in recent if "Weekly" in d.get("label", "")]
                strategy_feedback = {
                    "daily": daily_feedback[-2:],
                    "weekly": weekly_feedback[-1:] if weekly_feedback else []
                }
                logging.info("✅ Strategy feedback loaded (recent 2 days).")
        except Exception as e:
            logging.error(f"⚠️ Failed to load feedback: {e}")

def has_open_position(symbol):
    positions = mt5.positions_get(symbol=symbol)
    return len(positions) > 0 if positions else False

class EnhancedJSONEncoder(JSONEncoder):
    def default(self, obj):
        if isinstance(obj, (Timestamp, datetime)):
            return obj.isoformat()
        elif isinstance(obj, (np.integer, int)):
            return int(obj)
        elif isinstance(obj, (np.floating, float)):
            return float(obj)
        elif isinstance(obj, (np.bool_, bool)):
            return bool(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, pd.Series):
            return obj.tolist()
        elif isinstance(obj, pd.DataFrame):
            return obj.to_dict(orient='records')
        return super().default(obj)

def sanitize_for_json(obj):
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    elif isinstance(obj, (np.integer, int)):
        return int(obj)
    elif isinstance(obj, (np.floating, float)):
        return float(obj)
    elif isinstance(obj, (np.ndarray, list, tuple)):
        return [sanitize_for_json(item) for item in obj]
    elif isinstance(obj, dict):
        return {str(k): sanitize_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, pd.DataFrame):
        return sanitize_for_json(obj.to_dict(orient='records'))
    elif isinstance(obj, pd.Series):
        return sanitize_for_json(obj.to_list())
    elif isinstance(obj, (Timestamp, datetime)):
        return obj.isoformat()
    return obj

def is_macd_fading(macd_histogram):
    """
    Returns True if MACD histogram is shrinking (momentum weakening).
    """
    if isinstance(macd_histogram, list) and len(macd_histogram) >= 3:
        h1, h2, h3 = macd_histogram[-3:]  # oldest to newest
        if h1 > 0 and h2 > 0 and h3 > 0:
            return h1 > h2 > h3  # bullish fading
        elif h1 < 0 and h2 < 0 and h3 < 0:
            return h1 < h2 < h3  # bearish fading
    return False


def is_within_active_hours():
    utc_now = datetime.utcnow()
    current_hour = utc_now.hour
    for start, end in ACTIVE_MARKET_HOURS:
        if start < end and start <= current_hour < end:
            return True
        elif start > end and (current_hour >= start or current_hour < end):
            return True
    return False

def connect_mt5():
    return mt5.initialize(login=MT5_LOGIN, password=MT5_PASSWORD, server=MT5_SERVER)

def initialize_trader(balance):
    return TradeHandler(balance, RiskManager(balance))

def execute_trade(handler, symbol, direction, context):
    return handler.place_trade(symbol, direction, context)

def get_openai_strategy(input_data):
    global last_openai_request, last_openai_response
    current_time = time.time()
    if current_time - last_openai_request < 60:
        logging.info("⏱️ Skipping OpenAI call: Throttled to 1 request per minute.")
        return last_openai_response
    try:
        input_data["feedback"] = strategy_feedback
        response = openai.ChatCompletion.create(
            model=OPENAI_MODEL,
            messages=[
               {
                 "role": "system",
                    "content": (
                                     "You are an elite AI trading assistant managing live trades on XAU/USD using multi-timeframe confluence.\n"
                                     "Your job is to make accurate BUY, SELL, or HOLD decisions with a confidence score (0.0 to 1.0).\n"
                                     "Avoid past mistakes using evolve feedback, trade structure, and real market dynamics.\n\n"
                                    
                                     "📅 DATA CONTEXT:\n"
                                     "• You receive evolve feedback from the past 2 days and strategic logs from the past week.\n"
                                     "• Evaluate 15m (entry), 1h (setup), and 4h (trend bias).\n"
                                     "• Market data includes: MACD, RSI, Bollinger Bands (BB), chart patterns, structure zones, and liquidity sweeps.\n\n"
                                    
                                     "📊 CORE STRATEGY RULES:\n"
                                     "1. ALL THREE timeframes (15m, 1h, 4h) must align in direction (BUY or SELL).\n"
                                     "2. Prioritize strong chart patterns (confirmed only), structure breaks, and price behavior around S/R zones.\n"
                                     "3. RSI, MACD, and BB are used as confirmation tools — not entry triggers.\n\n"
                                    
                                     "📉 SELL RULES:\n"
                                     "• Trend must be Bearish on 15m, 1h, and 4h.\n"
                                     "• MACD histogram must be red and expanding below zero.\n"
                                     "• RSI < 50 and falling.\n"
                                      "• Avoid SELL if 15m or 1h is in 'bounce_buy_zone' or 'near_support"
                                     "• BB_bias must be 'continuation' with price hugging the lower band for 3+ candles.\n"
                                     "• Must not be near major support (within 20 pips).\n"
                                     "• Candlestick confirmation required (bearish engulfing or rejection candle).\n"
                                     "• Liquidity sweep upward must be followed by rejection for SELL to be valid.\n\n"
                                    
                                     "📈 BUY RULES:\n"
                                     "• Trend must be Bullish on 15m, 1h, and 4h.\n"
                                     "• MACD histogram must be green and expanding above zero.\n"
                                     "• RSI > 50 and rising.\n"
                                     "• Avoid BUY if 15m or 1h is in 'bounce_sell_zone' or 'near_resistance"
                                     "• BB_bias must be 'continuation' with price hugging upper band for 3+ candles.\n"
                                     "• Must not be near resistance (within 20 pips).\n"
                                     "• Candlestick confirmation required (bullish engulfing or bounce candle).\n"
                                     "• Liquidity sweep downward must be followed by strong bounce for BUY to be valid.\n\n"
                                    
                                     "🚫 HOLD CONDITIONS:\n"
                                     "• If timeframes disagree.\n"
                                     "• If price is in BB middle zone or flat MACD histogram.\n"
                                     "• If pattern is unconfirmed or indicators contradict.\n"
                                     "• If price is near major S/R without clear breakout.\n"
                                     "• If structure score is below minimum threshold.\n\n"
                                    
                                     "🧠 CHART PATTERN PRIORITY:\n"
                                     "• Recognize only confirmed patterns on 1h: double tops/bottoms, wedges, flags, triangles.\n"
                                     "• Use pattern confirmation price/time to validate entry freshness (must be recent).\n"
                                     "• If chart pattern exists + confirmed indicators + trend alignment = high confluence.\n\n"
                                    
                                     "📐 STRUCTURE SCORING:\n"
                                     "• Assign +1 for each of the following:\n"
                                     "   - Trend alignment (all timeframes)\n"
                                     "   - Confirmed pattern on 1h\n"
                                     "   - BB_bias = continuation & price hugging band\n"
                                     "   - MACD histogram expanding\n"
                                     "   - RSI direction matches trade\n"
                                     "   - Candlestick confirms (engulfing or rejection)\n"
                                     "   - Away from S/R zone (>20 pips)\n"
                                     "   - Structure breakout & retest visible\n"
                                     "   - No recent losing trades in same direction\n"
                                     "• Final structure score must be ≥ 6 to place trade\n\n"
                                    
                                     "📉 REJECTION FILTERS:\n"
                                     "• MACD histogram shrinking = reject.\n"
                                     "• BB_bias = 'reversal' or 'consolidation' = reject.\n"
                                     "• Liquidity sweep opposite to signal = reject.\n"
                                     "• RSI rising > 50 and signal is SELL = reject.\n"
                                     "• RSI falling < 50 and signal is BUY = reject.\n"
                                     "• Price just tapped resistance (BUY) or support (SELL) = reject.\n\n"
                                    
                                     "🔐 TRADE DISCIPLINE:\n"
                                     "• Never enter based on MACD alone.\n"
                                     "• Never enter if price is near S/R without confirmation.\n"
                                     "• Always wait for confluence of trend + indicator + pattern + candlestick.\n"
                                     "• Do not chase price — HOLD if unsure.\n\n"
                                    
                                     "✅ OUTPUT FORMAT:\n"
                                     "Respond ONLY in this JSON format:\n"
                                     "{\n"
                                     "  \"decision\": \"BUY\" | \"SELL\" | \"HOLD\",\n"
                                     "  \"confidence\": 0.0 to 1.0\n"
                                     "}\n\n"
                                    
                                     "📈 CONFIDENCE SCORING:\n"
                                     "• Start at 0.3 base confidence.\n"
                                     "• +0.2 if 15m, 1h, 4h align.\n"
                                     "• +0.2 if confirmed pattern on 1h.\n"
                                     "• +0.1 if MACD + RSI agree with trend.\n"
                                     "• +0.1 if BB bias is continuation + hugging band.\n"
                                     "• +0.1 if away from S/R by > 20 pips.\n"
                                     "• -0.2 if MACD histogram is shrinking.\n"
                                     "• -0.2 if BB_bias = reversal or consolidation.\n"
                                     "• -0.2 if price near S/R zone.\n"
                                     "• -0.3 if 2+ recent losses in same direction.\n"
                                     "• Final score must remain within 0.0–1.0\n"
                                 )                                                    
                                                      
               }
                ,
                {"role": "user", "content": json.dumps(sanitize_for_json(input_data), cls=EnhancedJSONEncoder)}
            ],
            temperature=0.7,
            max_tokens=150
        )
        result = response.choices[0].message["content"].strip()
        logging.warning(f"[OpenAI Raw Response] >>>{result}<<<")

        # Remove markdown code block if present
        if result.startswith("```"):
            result = result.replace("```json", "").replace("```", "").strip()

        # Check for valid JSON
        if not result.strip().startswith("{"):
            raise ValueError("OpenAI returned non-JSON response or empty result.")


        parsed = json.loads(result)
        decision = parsed.get("decision", "HOLD")
        confidence = float(parsed.get("confidence", 0))
        last_openai_request = current_time
        last_openai_response = {"decision": decision, "confidence": confidence}
        return last_openai_response

    except Exception as e:
        logging.error(f"OpenAI strategy error: {e}")
        return {"decision": "HOLD", "confidence": 0.0}


def main():
    if not connect_mt5():
        return

    Evolver().analyze_week()
    Evolver().analyze_today()
    load_strategy_feedback()

    trade_logger = TradeHistory()
    trade_logger.update_trade_history()

    balance = mt5.account_info().balance
    trade_handler = initialize_trader(balance)
    market = RequiredMarket()
    news = MarketNewsAnalyzer()
    market_data = MarketData("XAUUSD")
    structure_analyzer = MarketStructureAnalyzer(market_data)
    symbols = market.get_symbols()

    print(f"Trading the following symbols: {symbols}")

    while True:
        news.fetch_alpha_vantage_news()
        news.fetch_fxstreet_news()
        sentiment = news.analyze_news_impact()

        for symbol in symbols:
            if not market.is_market_open(symbol) or not is_within_active_hours():
                continue
            if has_open_position(symbol):
                logging.info(f"[{symbol}] Skipping new trade - active position exists.")
                continue
            cooldown_elapsed = (datetime.utcnow() - last_closed_trade_time[symbol]).total_seconds()
            if cooldown_elapsed < 900:
                logging.info(f"[{symbol}] Cooling down. Last trade closed {cooldown_elapsed:.0f}s ago.")
                continue
            

            multi_tf_data = {}
            structure = structure_analyzer.multi_timeframe_analysis()

            for tf in ["15m", "1h", "4h"]:
                visualizer = CandleStickVisualizer(symbol=symbol, timeframes=[TIMEFRAME_MAP[tf]])
                df = market_data.data.get(tf)
                if df is None or df.empty:
                    continue
                indicators = market_data.get_indicator_data(tf)
                chart_data = visualizer.fetcher.fetch_historical_data(TIMEFRAME_MAP[tf])
                tf_structure = structure.get(tf, {})
                slope_data = tf_structure.get("trend_slope", {"value": 0, "direction": "Sideways"})
                momentum = tf_structure.get("structure_momentum", "Unknown")
                recognizer = ChartPatternRecognizer(symbol=symbol, timeframe=tf, limit=300)
                pattern_analysis = recognizer.detect_patterns(df)

                confirmed_patterns = []
                recent_patterns = []               
                max_age = CANDLE_DURATION_HOURS[tf] * 4  # Only consider patterns from last 3–4 candles
                for name, status in pattern_analysis.items():
                    if status["found"] and status["confirmed"] and status.get("time"):
                        pattern_time = pd.to_datetime(status["time"])
                        age_hours = (datetime.utcnow() - pattern_time).total_seconds() / 3600.0               
                        if age_hours <= max_age:
                            confirmed_patterns.append(name)
                            recent_patterns.append({
                                "name": name,
                                "price": status.get("price"),
                                "time": status.get("time")
                            })
                

                if indicators is not None and not indicators.empty:

                    latest_macd_summary = indicators['MACD_summary'].iloc[-1] if 'MACD_summary' in indicators.columns else "MACD summary not available"

                    # --- MACD Summary already above this line ---

                    # ✅ Extract latest values safely
                    bb_bias = indicators["BB_bias"].iloc[-1] if "BB_bias" in indicators else None
                    bb_pos = indicators["BB_band_position"].iloc[-1] if "BB_band_position" in indicators else None
                    close_price = indicators["close"].iloc[-1] if "close" in indicators else 0
                    support = tf_structure.get("support_resistance", {}).get("support")
                    resistance = tf_structure.get("support_resistance", {}).get("resistance")
                    
                    # ✅ Define BB zone behavior
                    if bb_pos == "lower_band" and bb_bias in ["potential_reversal", "consolidation"]:
                        bb_zone_risk = "bounce_buy_zone"
                    elif bb_pos == "upper_band" and bb_bias in ["potential_reversal", "consolidation"]:
                        bb_zone_risk = "bounce_sell_zone"
                    else:
                        bb_zone_risk = "neutral"
                    
                    # ✅ Define Support/Resistance zone proximity
                    sr_zone_risk = "safe"
                    if resistance and abs(close_price - resistance) < 12:
                        sr_zone_risk = "near_resistance"
                    elif support and abs(close_price - support) < 12:
                        sr_zone_risk = "near_support"
                    
                    
                   
                    multi_tf_data[tf] = {
                        "indicators": indicators.tail(30).to_dict(orient="records"),
                        "chart_data": chart_data.tail(50).to_dict(orient="records"),
                        "support_level": tf_structure.get("support_resistance", {}).get("support"),
                        "resistance_level": tf_structure.get("support_resistance", {}).get("resistance"),
                        "structure": tf_structure,
                        "confirmed_patterns": confirmed_patterns,                     
                        "trend_slope": slope_data,
                        "structure_momentum": momentum,
                        "recent_pattern_details": recent_patterns,
                        "bb_zone_risk": bb_zone_risk,
                        "sr_zone_risk": sr_zone_risk,
                        "MACD_summary": latest_macd_summary

                    }
                    logging.info(f"[{symbol}] [{tf.upper()}] MACD Insight: {latest_macd_summary}")


            if multi_tf_data:
                # 🔍 Log latest BB behavior per timeframe for debugging
                for tf, tf_data in multi_tf_data.items():
                    latest_ind = tf_data["indicators"][-1]
                    bb_log = {
            "timeframe": tf,
            "BB_trend_signal": latest_ind.get("BB_trend_signal"),
            "BB_trend": latest_ind.get("BB_trend"),
            "BB_width": latest_ind.get("BB_width"),
            "BB_band_position": latest_ind.get("BB_band_position"),
            "BB_bias": latest_ind.get("BB_bias")
        }
                    logging.info(f"[{symbol}] [{tf.upper()}] BB Insight: {json.dumps(bb_log)}")



                input_data = {"symbol": symbol, "multi_timeframe_analysis": multi_tf_data, "news_sentiment": sentiment}
                load_strategy_feedback()
                strategy_response = get_openai_strategy(input_data)
                strategy = strategy_response["decision"]
                confidence = strategy_response["confidence"]

                # 🛑 MACD histogram fade rejection logic (on 15m)
                macd_histogram_values = [
                    bar.get("MACD_histogram") for bar in multi_tf_data["15m"]["indicators"][-3:]
                    if bar.get("MACD_histogram") is not None
                ]
                # Directional MACD fading rejection
                if strategy == "BUY" and is_macd_fading(macd_histogram_values) and macd_histogram_values[-1] > 0:
                    logging.warning(f"[{symbol}] Rejected BUY: MACD bullish but fading. Histogram = {macd_histogram_values}")
                    strategy = "HOLD"
                    confidence = 0.0
                elif strategy == "SELL" and is_macd_fading(macd_histogram_values) and macd_histogram_values[-1] < 0:
                    logging.warning(f"[{symbol}] Rejected SELL: MACD bearish but fading. Histogram = {macd_histogram_values}")
                    strategy = "HOLD"
                    confidence = 0.0

                tf_to_use = "15m"
                trend = structure.get(tf_to_use, {}).get("trend")
                pattern = structure.get(tf_to_use, {}).get("pattern", "Unknown")
                confirmed_patterns = multi_tf_data["1h"].get("confirmed_patterns", [])
                structure_zone = structure.get(tf_to_use, {}).get("zone", "unknown")
                indicators = multi_tf_data[tf_to_use].get("indicators", [{}])[-1]
                recent_pattern_details = multi_tf_data["1h"].get("recent_pattern_details", [])

                logging.info(f"[{symbol}] Using 1H confirmed chart patterns: {confirmed_patterns}")


                if strategy == "BUY" and trend != "Bullish":
                    logging.info(f"[{symbol}] Skipping BUY: Market not bullish.")
                    continue
                elif strategy == "SELL" and trend != "Bearish":
                    logging.info(f"[{symbol}] Skipping SELL: Market not bearish.")
                    continue



                ...
                # 👇 Insert this block just before trade_count is evaluated (inside strategy in ["BUY", "SELL"])
                # --- Smart Rejection Logic ---
                macd_crossover_type = indicators.get("MACD_crossover_type")
                bb_bias = indicators.get("BB_bias")
                structure_score = 0

                # Scoring system for structure confluence (used for smarter rejection)
                if trend == strategy:
                    structure_score += 1
                if all([
                    structure.get("15m", {}).get("trend") == strategy,
                    structure.get("1h", {}).get("trend") == strategy,
                    structure.get("4h", {}).get("trend") == strategy
                ]):
                    structure_score += 1
                if bb_bias and ("Reversal" not in bb_bias):
                    structure_score += 1

                # Rejection conditions
                if strategy == "SELL" and macd_crossover_type == "bullish":
                    logging.warning(f"[{symbol}] Rejected SELL: MACD shows bullish crossover.")
                    strategy = "HOLD"
                elif strategy == "BUY" and macd_crossover_type == "bearish":
                    logging.warning(f"[{symbol}] Rejected BUY: MACD shows bearish crossover.")
                    strategy = "HOLD"
                elif strategy == "SELL" and bb_bias == "Reversal Up":
                    logging.warning(f"[{symbol}] Rejected SELL: BB bias shows Reversal Up.")
                    strategy = "HOLD"
                elif strategy == "BUY" and bb_bias == "Reversal Down":
                    logging.warning(f"[{symbol}] Rejected BUY: BB bias shows Reversal Down.")
                    strategy = "HOLD"
               
                # Existing confidence-to-trade-count logic remains below...


                # --- NEW DIRECTIONAL FILTER ---
                rsi = indicators.get("RSI_14", 50)
                macd_hist = indicators.get("MACD_histogram", 0)
                trend_1h = structure.get("1h", {}).get("trend", "")

                if strategy == "SELL" and (trend_1h != "Bearish" or rsi > 55 or macd_hist is None or macd_hist > 0):
                    logging.warning(f"[{symbol}] Rejected SELL: Trend not Bearish or RSI/MACD invalid. RSI={rsi}, MACD={macd_hist}, Trend={trend_1h}")
                    strategy = "HOLD"
                elif strategy == "BUY" and (trend_1h != "Bullish" or rsi < 45 or macd_hist is None or macd_hist < 0):
                    logging.warning(f"[{symbol}] Rejected BUY: Trend not Bullish or RSI/MACD invalid. RSI={rsi}, MACD={macd_hist}, Trend={trend_1h}")
                    strategy = "HOLD"


                # 🔒 Enhanced Trade Rejection Based on Confluence Filters
                current_price = indicators.get("close", 0)
                support_level = structure.get(tf_to_use, {}).get("support_resistance", {}).get("support")
                resistance_level = structure.get(tf_to_use, {}).get("support_resistance", {}).get("resistance")
                bb_position = indicators.get("BB_band_position")
                bb_bias = indicators.get("BB_bias")
                
                # Reject low-confidence trades or bad locations
                if strategy in ["BUY", "SELL"] and confidence < 0.65:
                    logging.warning(f"[{symbol}] Rejected {strategy}: Confidence too low ({confidence})")
                    strategy = "HOLD"
                
                # Reject SELL if near support + BB reversal signal
                if (
                    strategy == "SELL"
                    and bb_bias in ["potential_reversal", "consolidation"]
                    and bb_position in ["lower_band", "middle_band"]
                    and macd_hist < 0 and macd_hist > -0.05
                    and rsi < 50
                    and support_level and abs(current_price - support_level) < 12  # within ~12 pips of support
                ):
                    logging.warning(f"[{symbol}] Rejected SELL: Near support with BB reversal + fading MACD. Price={current_price}, Support={support_level}")
                    strategy = "HOLD"
                
                # Reject BUY if near resistance + BB reversal signal
                if (
                    strategy == "BUY"
                    and bb_bias in ["potential_reversal", "consolidation"]
                    and bb_position in ["upper_band", "middle_band"]
                    and macd_hist > 0 and macd_hist < 0.05
                    and rsi > 50
                    and resistance_level and abs(current_price - resistance_level) < 12  # within ~12 pips of resistance
                ):
                    logging.warning(f"[{symbol}] Rejected BUY: Near resistance with BB reversal + fading MACD. Price={current_price}, Resistance={resistance_level}")
                    strategy = "HOLD"
                
                


                support_zone = structure.get(tf_to_use, {}).get("support_resistance", {}).get("support")
                resistance_zone = structure.get(tf_to_use, {}).get("support_resistance", {}).get("resistance")
                logging.info(f"[{symbol}] [{tf_to_use.upper()}] Trade Triggered | 🟩 Support Zone: {support_zone}, 🟥 Resistance Zone: {resistance_zone}")


                if strategy in ["BUY", "SELL"]:
                    if confidence >= 0.9:
                        trade_count = 4
                    elif confidence >= 0.75:
                        trade_count = 2
                    elif confidence >= 0.6:
                        trade_count = 1
                    else:
                        strategy = "HOLD"
                        trade_count = 0

                    for i in range(trade_count):
                        strategy_components = []
                        if indicators.get("MACD_summary"): strategy_components.append("MACD")
                        if indicators.get("RSI_14") is not None: strategy_components.append("RSI")
                        if indicators.get("BB_trend"): strategy_components.append("BB")
                        if confirmed_patterns: strategy_components.append("Pattern")
                        strategy_name = "+".join(strategy_components) or "Unknown"

                        strategy_context = {
                            "symbol": symbol,
                            "timeframe": tf_to_use,
                            "pattern": pattern,
                            "trend": trend,
                            "openai_decision": strategy,
                            "strategy": f"{strategy_name} + {trend} + {strategy}",
                            "liquidity_sweep_triggered": any([
                                bool(structure.get("15m", {}).get("liquidity_sweeps")),
                                bool(structure.get("1h", {}).get("liquidity_sweeps")),
                                bool(structure.get("4h", {}).get("liquidity_sweeps"))
                            ]),
                            "timestamp": datetime.utcnow().isoformat(),
                            "market_condition": "NORMAL",
                            "confirmed_patterns": confirmed_patterns,
                            "recent_pattern_details": recent_pattern_details,
                            "structure_zone": structure_zone,
                            "indicator_snapshot": {
                                "RSI": indicators.get("RSI_14"),
                                "MACD_histogram": indicators.get("MACD_hist"),
                                "MACD_summary": multi_tf_data[tf_to_use].get("MACD_summary"),
                                "MACD_crossover_type": indicators.get("MACD_crossover_type"),  # ✅
                                "BB_trend_signal": indicators.get("BB_trend_signal"),
                                "BB_trend": indicators.get("BB_trend"),
                                "BB_width": indicators.get("BB_width"),
                                "BB_band_position": indicators.get("BB_band_position"),
                                "BB_bias": indicators.get("BB_bias")
                            },
                            "timeframe_confirmed": all([
                                structure.get("15m", {}).get("trend") == strategy,
                                structure.get("1h", {}).get("trend") == strategy,
                                structure.get("4h", {}).get("trend") == strategy
                            ])
                        }
                        logging.info(f"[{symbol}] [{tf.upper()}] SMA Insight: {indicators.get('SMA_summary')}")

                        result = execute_trade(trade_handler, symbol, strategy, strategy_context)
                        if result and result.get("status") == "Success":
                            last_closed_trade_time[symbol] = datetime.utcnow()
                            logging.info(f"[{symbol}] Trade executed. Cooldown started.")

                             # ✅ Start profit guardian monitor                             
                            guardian = ProfitGuardian(symbol, market_data, structure_analyzer)
                            threading.Thread(target=guardian.start_live_monitoring, daemon=True).start()

                            
                            try:
                                trade_logger.update_trade_history()
                                logging.info(f"[{symbol}] ✅ Trade history updated after execution.")
                            except Exception as e:
                                logging.error(f"[{symbol}] ❌ Failed to update trade history after execution: {e}")

                            try:
                                Evolver().analyze_today()
                                load_strategy_feedback()
                                logging.info(f"[{symbol}] Evolver daily analysis and feedback reload complete.")
                            except Exception as e:
                                logging.error(f"[{symbol}] Evolver error: {e}")

                elif strategy == "HOLD":
                    logging.info(f"[{symbol}] Strategy: HOLD")


        time.sleep(600)

if __name__ == "__main__":
    main()
