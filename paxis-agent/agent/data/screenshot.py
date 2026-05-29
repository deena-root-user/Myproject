"""
PAXIS Agent — Chart Screenshot Engine
Captures MT5 chart window and encodes as base64 PNG for Ollama vision API.
"""
from __future__ import annotations

import base64
import io
from pathlib import Path
from typing import Optional

import pandas as pd
from loguru import logger

try:
    import mss
    import mss.tools
    MSS_AVAILABLE = True
except ImportError:
    MSS_AVAILABLE = False

try:
    from PIL import Image
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False


class ChartCapture:
    def __init__(self, save_dir: str = "logs/screenshots"):
        self.save_dir = Path(save_dir)
        self.save_dir.mkdir(parents=True, exist_ok=True)

    def capture(
        self,
        symbol: str,
        monitor_index: int = 1,
        region: Optional[dict] = None,
        df: Optional[pd.DataFrame] = None,
    ) -> Optional[str]:
        """Capture chart screenshot → base64 PNG. Falls back to synthetic chart in headless environments."""
        import sys
        import os
        
        # If headless Linux is detected, use synthetic chart generator fallback
        if sys.platform != "win32" and "DISPLAY" not in os.environ:
            logger.debug(f"Headless environment detected (no $DISPLAY) — using high-fidelity synthetic chart fallback for {symbol}.")
            return self._generate_synthetic_chart(symbol, df)

        if not MSS_AVAILABLE:
            logger.warning(f"mss not installed — falling back to synthetic chart for {symbol}")
            return self._generate_synthetic_chart(symbol, df)
        try:
            with mss.mss() as sct:
                monitor = region or sct.monitors[monitor_index]
                shot = sct.grab(monitor)

                if PIL_AVAILABLE:
                    img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
                    if img.width > 1280:
                        ratio = 1280 / img.width
                        img = img.resize((1280, int(img.height * ratio)), Image.LANCZOS)
                    debug_path = self.save_dir / f"paxis_{symbol}_latest.png"
                    img.save(str(debug_path), "PNG")
                    buf = io.BytesIO()
                    img.save(buf, format="PNG")
                    encoded = base64.b64encode(buf.getvalue()).decode("utf-8")
                else:
                    raw_path = self.save_dir / f"paxis_{symbol}_latest.png"
                    mss.tools.to_png(shot.rgb, shot.size, output=str(raw_path))
                    with open(raw_path, "rb") as f:
                        encoded = base64.b64encode(f.read()).decode("utf-8")

                logger.debug(f"Screenshot captured for {symbol} ({len(encoded)//1024}KB)")
                return encoded
        except Exception as exc:
            logger.warning(f"Screenshot failed for {symbol} ({exc}) — falling back to high-fidelity synthetic chart.")
            return self._generate_synthetic_chart(symbol, df)

    def _generate_synthetic_chart(self, symbol: str, df: Optional[pd.DataFrame] = None) -> Optional[str]:
        """Generates a premium, dark-themed synthetic candlestick chart using PIL and encodes it as base64."""
        if not PIL_AVAILABLE:
            logger.warning(f"Pillow (PIL) is not installed — cannot generate synthetic chart for {symbol}")
            return None

        # Fetch candles dynamically if not provided
        if df is None or df.empty:
            try:
                from agent.data.mt5_feed import mt5_feed
                df = mt5_feed.get_candles(symbol, "M5", 100)
            except Exception as exc:
                logger.error(f"Failed to fetch candles for synthetic chart: {exc}")
                return None

        if df is None or df.empty:
            logger.warning(f"No candle data available to generate synthetic chart for {symbol}")
            return None

        try:
            from PIL import ImageDraw, ImageFont
            
            # Dimensions
            width, height = 1280, 720
            img = Image.new("RGB", (width, height), color="#0F172A")  # Slate-900 Dark Theme
            draw = ImageDraw.Draw(img)

            # Margins
            left_margin = 80
            right_margin = 100
            top_margin = 80
            bottom_margin = 80

            plot_width = width - left_margin - right_margin
            plot_height = height - top_margin - bottom_margin

            # Use last 80 candles for perfect visual spacing
            df_plot = df.tail(80).copy().reset_index(drop=True)
            N = len(df_plot)
            if N == 0:
                return None

            # Compute EMAs for overlay
            df_plot["ema9"] = df_plot["close"].ewm(span=9, adjust=False).mean()
            df_plot["ema21"] = df_plot["close"].ewm(span=21, adjust=False).mean()

            price_min = min(df_plot["low"].min(), df_plot["ema21"].min(), df_plot["ema9"].min())
            price_max = max(df_plot["high"].max(), df_plot["ema21"].max(), df_plot["ema9"].max())
            price_range = price_max - price_min
            if price_range == 0:
                price_range = 1.0

            # Dynamic padding to prevent clipping
            price_min -= price_range * 0.08
            price_max += price_range * 0.08
            price_range = price_max - price_min

            # Load modern system font if possible
            font_title = font_text = font_price = font_badge = None
            font_paths = [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"
            ]
            font_regular_paths = [
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
                "/usr/share/fonts/truetype/freefont/FreeSans.ttf"
            ]

            for path in font_paths:
                try:
                    font_title = ImageFont.truetype(path, 22)
                    font_badge = ImageFont.truetype(path, 16)
                    font_price = ImageFont.truetype(path, 15)
                    break
                except IOError:
                    continue

            for path in font_regular_paths:
                try:
                    font_text = ImageFont.truetype(path, 12)
                    break
                except IOError:
                    continue

            if font_title is None:
                font_title = font_badge = font_price = font_text = ImageFont.load_default()

            # 1. Draw Grid Lines and Price Labels
            num_grid_lines = 6
            for i in range(num_grid_lines):
                y = top_margin + int(i * (plot_height / (num_grid_lines - 1)))
                price = price_max - i * (price_range / (num_grid_lines - 1))
                # Subtly styled grid line
                draw.line([(left_margin, y), (width - right_margin, y)], fill="#1E293B", width=1)
                # Price text on the right axis
                draw.text((width - right_margin + 12, y - 7), f"{price:.2f}", fill="#64748B", font=font_text)

            # 2. Draw Candlesticks (Wicks and Bodies)
            for i in range(N):
                candle = df_plot.iloc[i]
                x = left_margin + int((i + 0.5) * (plot_width / N))
                candle_width = max(3, int(0.6 * (plot_width / N)))

                # Transform price → Y coordinates
                y_open = top_margin + plot_height - int((candle["open"] - price_min) / price_range * plot_height)
                y_close = top_margin + plot_height - int((candle["close"] - price_min) / price_range * plot_height)
                y_high = top_margin + plot_height - int((candle["low"] - price_min) / price_range * plot_height) if candle["high"] < candle["low"] else top_margin + plot_height - int((candle["high"] - price_min) / price_range * plot_height)
                y_low = top_margin + plot_height - int((candle["low"] - price_min) / price_range * plot_height)

                is_bullish = candle["close"] >= candle["open"]
                color = "#10B981" if is_bullish else "#EF4444"  # Vibrant Emerald Green / Scarlet Red

                # Wick (thin vertical line)
                draw.line([(x, y_high), (x, y_low)], fill=color, width=1)

                # Body (filled rectangle)
                y_top = min(y_open, y_close)
                y_bottom = max(y_open, y_close)
                if y_top == y_bottom:
                    y_bottom += 1  # Handle doji candles nicely

                draw.rectangle(
                    [x - candle_width // 2, y_top, x + candle_width // 2, y_bottom],
                    fill=color,
                    outline=color
                )

            # 3. Draw EMA Overlays
            ema9_points = []
            ema21_points = []
            for i in range(N):
                x = left_margin + int((i + 0.5) * (plot_width / N))
                y_ema9 = top_margin + plot_height - int((df_plot.loc[i, "ema9"] - price_min) / price_range * plot_height)
                y_ema21 = top_margin + plot_height - int((df_plot.loc[i, "ema21"] - price_min) / price_range * plot_height)
                ema9_points.append((x, y_ema9))
                ema21_points.append((x, y_ema21))

            if len(ema9_points) > 1:
                draw.line(ema9_points, fill="#F59E0B", width=2)  # Amber Yellow for EMA 9
            if len(ema21_points) > 1:
                draw.line(ema21_points, fill="#3B82F6", width=2)  # Royal Blue for EMA 21

            # 4. Header metadata and Title Block
            draw.text((left_margin, 25), f"PAXIS TRADING SYSTEMS", fill="#38BDF8", font=font_text)
            draw.text((left_margin, 42), f"{symbol} — Candlestick Chart (M5)", fill="#F8FAFC", font=font_title)

            # Current price badge with bullish/bearish color encoding
            last_candle = df_plot.iloc[-1]
            last_price = last_candle["close"]
            prev_price = df_plot.iloc[-2]["close"] if N > 1 else last_price
            change_pct = ((last_price - prev_price) / prev_price) * 100
            price_color = "#10B981" if last_price >= prev_price else "#EF4444"

            # Draw current price badge background
            draw.rectangle(
                [width - right_margin - 240, 25, width - right_margin, 65],
                fill="#1E293B",
                outline="#334155"
            )
            draw.text(
                (width - right_margin - 225, 33),
                f"{last_price:.2f} ({change_pct:+.2f}%)",
                fill=price_color,
                font=font_badge
            )

            # Draw dynamic legend block at the bottom
            draw.rectangle([left_margin, height - 55, width - right_margin, height - 25], fill="#1E293B", outline="#334155")
            draw.text((left_margin + 20, height - 47), "LEGEND:", fill="#94A3B8", font=font_text)
            draw.line([(left_margin + 90, height - 40), (left_margin + 120, height - 40)], fill="#F59E0B", width=2)
            draw.text((left_margin + 130, height - 47), "EMA(9)", fill="#F8FAFC", font=font_text)
            draw.line([(left_margin + 200, height - 40), (left_margin + 230, height - 40)], fill="#3B82F6", width=2)
            draw.text((left_margin + 240, height - 47), "EMA(21)", fill="#F8FAFC", font=font_text)
            draw.text((left_margin + 330, height - 47), "🟢 Bullish Candle", fill="#10B981", font=font_text)
            draw.text((left_margin + 470, height - 47), "🔴 Bearish Candle", fill="#EF4444", font=font_text)
            draw.text((width - right_margin - 250, height - 47), "SYSTEM FALLBACK CHART", fill="#64748B", font=font_text)

            # Save latest PNG preview for debugging and logs
            debug_path = self.save_dir / f"paxis_{symbol}_latest.png"
            img.save(str(debug_path), "PNG")

            # Encode to Base64
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            encoded = base64.b64encode(buf.getvalue()).decode("utf-8")

            logger.info(f"High-fidelity synthetic chart generated for {symbol} ({len(encoded)//1024}KB)")
            return encoded

        except Exception as exc:
            logger.error(f"Failed to generate synthetic chart for {symbol}: {exc}")
            return None


chart_capture = ChartCapture()

