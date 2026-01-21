# CHART.PY CODE


import plotly.graph_objects as go
import pandas as pd
import time
from data_fetcher import MT5DataFetcher
from datetime import datetime
import threading
import webbrowser
import os

class CandleStickVisualizer:
    def __init__(self, symbol="XAUUSD", timeframes=None, limit=200, refresh_interval=60):
        if timeframes is None:
            timeframes = ["M5", "M15", "H1", "H4", "D1", "W1"]

        self.symbol = symbol
        self.limit = limit
        self.refresh_interval = refresh_interval
        self.fetcher = MT5DataFetcher(symbol=symbol, timeframes=timeframes, limit=limit)
        self.timeframes = timeframes
        self.output_file = "multi_timeframe_chart.html"

    def generate_chart_for_timeframe(self, df, timeframe):
        if df.empty or df.isnull().values.any():
            print(f"[SKIP] No data to plot for {timeframe}")
            return None

        fig = go.Figure(data=[
            go.Candlestick(
                x=df['time'],
                open=df['open'],
                high=df['high'],
                low=df['low'],
                close=df['close'],
                name=f"{timeframe} Chart"
            )
        ])

        fig.update_layout(
            title=f"{self.symbol} - {timeframe} Candlestick Chart",
            xaxis_title="Time (UTC)",
            yaxis_title="Price",
            xaxis_rangeslider_visible=False,
            template="plotly_dark",
            height=500
        )
        return fig

    def plot_all_charts(self):
        print(f"\n[PLOT] Generating charts at {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC")
        subplots = []
        for tf in self.timeframes:
            df = self.fetcher.fetch_historical_data(tf)
            chart = self.generate_chart_for_timeframe(df, tf)
            if chart:
                subplots.append(chart)

        if not subplots:
            print("[ERROR] No valid data to render.")
            return

        # Combine into one HTML page
        with open(self.output_file, "w", encoding="utf-8") as f:
            for i, chart in enumerate(subplots):
                inner_html = chart.to_html(include_plotlyjs=i == 0, full_html=False)
                f.write(inner_html + "<br><hr><br>")

        webbrowser.open(f"file://{os.path.abspath(self.output_file)}")

    def start_live_charting(self):
        def loop():
            while True:
                try:
                    self.plot_all_charts()
                except Exception as e:
                    print(f"[ERROR] Charting: {e}")
                time.sleep(self.refresh_interval)

        threading.Thread(target=loop, daemon=True).start()


if __name__ == "__main__":
    visualizer = CandleStickVisualizer(
        symbol="XAUUSD",
        timeframes=["M5", "M15", "H1", "H4", "D1", "W1"],
        limit=200,
        refresh_interval=62  # Update every 1 minutes
    )

    visualizer.plot_all_charts()  # First load
    visualizer.start_live_charting()  # Auto-refresh in background

    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        print("\n[EXIT] Stopping chart updates.")
