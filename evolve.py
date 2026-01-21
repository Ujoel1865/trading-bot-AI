import os
import json
import logging
from datetime import datetime, timedelta
from dateutil.parser import parse
import openai

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

# OPENAI API Key
openai.api_key = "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"

class Evolver:
    def __init__(self, trade_history_path="trade_history.json", feedback_path="strategy_feedback.json"):
        self.path = trade_history_path
        self.feedback_path = feedback_path
        self.trades = self.load_trades()

    def load_trades(self):
        if not os.path.exists(self.path):
            logging.warning("[Evolver] No trade history found.")
            return []
        try:
            with open(self.path, "r") as f:
                return json.load(f)
        except Exception as e:
            logging.error(f"[Evolver] Failed to load trade history: {e}")
            return []

    def filter_trades_by_period(self, start_date, end_date):
        filtered = []
        for t in self.trades:
            try:
                trade_time = datetime.fromisoformat(t["timestamp"]).date()
                if (
                    start_date.date() <= trade_time <= end_date.date()
                    and t.get("profit") is not None
                    and t.get("exit_price") is not None
                ):
                    filtered.append(t)
            except Exception as e:
                logging.warning(f"[Evolver] Skipping invalid trade entry: {t} | Error: {e}")
        logging.info(f"✅ Trades matching {start_date.date()} to {end_date.date()}: {len(filtered)}")
        return filtered

    def analyze_trades(self, trades, period_label="Daily"):
        results = {}
        enriched = []
        sweep_affected = {"total": 0, "wins": 0, "losses": 0}

        for t in trades:
            strategy_raw = t.get("strategy", "Unknown + Unknown + Unknown")
            timeframe = t.get("timeframe", "unknown")

            # Split and extract parts
            parts = strategy_raw.split("+")
            components = [p.strip() for p in parts if p.strip() not in ["Bullish", "Bearish", "BUY", "SELL"]]
            trend = "Bullish" if "Bullish" in strategy_raw else "Bearish" if "Bearish" in strategy_raw else "Unknown"
            direction = "BUY" if "BUY" in strategy_raw else "SELL" if "SELL" in strategy_raw else "HOLD"
            strategy_clean = "+".join(components)

            key = f"{timeframe} | {strategy_clean} | {trend} | {direction}"

            if key not in results:
                results[key] = {"count": 0, "wins": 0, "losses": 0, "profit": 0.0}

            results[key]["count"] += 1
            results[key]["profit"] += t["profit"]
            if t["profit"] > 0:
                results[key]["wins"] += 1
            else:
                results[key]["losses"] += 1

            was_sweep = t.get("liquidity_sweep_triggered", False)
            if was_sweep:
                sweep_affected["total"] += 1
                if t["profit"] > 0:
                    sweep_affected["wins"] += 1
                else:
                    sweep_affected["losses"] += 1

            enriched.append({
                "symbol": t.get("symbol"),
                "timeframe": timeframe,
                "trend": t.get("trend"),
                "pattern": t.get("pattern"),
                "entry_zone": t.get("structure_zone"),
                "confirmed_patterns": t.get("confirmed_patterns", []),
                "indicators": t.get("indicators_snapshot", {}),
                "strategy": strategy_raw,
                "profit": t.get("profit"),
                "trend_alignment": t.get("trend_alignment"),
                "closed_by": t.get("closed_by"),
                "close_reason": t.get("reason"),
                "liquidity_sweep_triggered": was_sweep
            })

        if sweep_affected["total"] > 0:
            results["liquidity_sweep_impact"] = sweep_affected

        self.send_summary_to_openai(results, enriched, period_label)

    def send_summary_to_openai(self, results, enriched_trades, label):
        summary = {
            "label": label,
            "summary": results,
            "trades": enriched_trades
        }
        try:
            response = openai.ChatCompletion.create(
                model="gpt-4o-mini",
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "These are trades you made previously from main.py.\n"
                            "Remember, you were the one who made these trades, so learn and evolve.\n"
                            "Evaluate the outcome of your past trades shown below.\n"
                            "Use win/loss count, profit value, market structure (support/resistance), indicator alignment, patterns, "
                            "and liquidity sweep context to determine what worked and what failed.\n"
                            "Suggest clear actions to improve your entries, timing, and trade filtering."
                        )
                    },
                    {
                        "role": "user",
                        "content": json.dumps(summary, indent=2)
                    }
                ],
                max_tokens=800
            )
            suggestion = response.choices[0].message["content"]
            logging.info(f"\n📈 [Evolver] Strategy Evolution ({label}):\n{suggestion}")
            self.save_feedback(label, suggestion)
        except Exception as e:
            logging.error(f"[Evolver] Failed to send data to OpenAI: {e}")

    def save_feedback(self, label, suggestion):
        timestamp = datetime.utcnow().isoformat()
        feedback = {
            "label": label,
            "timestamp": timestamp,
            "suggestion": suggestion
        }
        try:
            data = []
            if os.path.exists(self.feedback_path):
                with open(self.feedback_path, "r") as f:
                    data = json.load(f)

                one_month_ago = datetime.utcnow() - timedelta(days=30)
                data = [entry for entry in data if datetime.fromisoformat(entry["timestamp"]) >= one_month_ago]

                grouped = {}
                for entry in data:
                    week = datetime.fromisoformat(entry["timestamp"]).isocalendar()[1]
                    if week not in grouped:
                        grouped[week] = []
                    grouped[week].append(entry)
                if len(grouped) > 4:
                    oldest_week = min(grouped)
                    data = [e for e in data if datetime.fromisoformat(e["timestamp"]).isocalendar()[1] != oldest_week]

            data.append(feedback)

            with open(self.feedback_path, "w") as f:
                json.dump(data, f, indent=2)
            logging.info(f"✅ Strategy feedback saved to {self.feedback_path}")
        except Exception as e:
            logging.error(f"[Evolver] Failed to save strategy feedback: {e}")

    def analyze_today(self):
        today = datetime.utcnow().date()
        start = datetime.combine(today, datetime.min.time())
        end = datetime.combine(today, datetime.max.time())
        trades_today = self.filter_trades_by_period(start, end)
        if trades_today:
            logging.info("[Evolver] Analyzing today's trades...")
            self.analyze_trades(trades_today, "Daily")
        else:
            logging.warning("[Evolver] No trades found for today.")

    def analyze_week(self):
        today = datetime.utcnow()
        start = today - timedelta(days=today.weekday())
        end = start + timedelta(days=6)
        trades_week = self.filter_trades_by_period(start, end)
        if trades_week:
            logging.info("[Evolver] Analyzing this week's trades...")
            self.analyze_trades(trades_week, "Weekly")
        else:
            logging.warning("[Evolver] No trades found for this week.")

if __name__ == "__main__":
    evolver = Evolver()
    evolver.analyze_today()
    evolver.analyze_week()
