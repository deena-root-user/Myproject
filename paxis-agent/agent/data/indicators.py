"""
PAXIS Agent — Technical Indicator Calculator
Computes RSI, MACD, Bollinger Bands, EMA, ATR using pandas-ta.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import pandas as pd
from loguru import logger

try:
    import pandas_ta as ta
    TA_AVAILABLE = True
except ImportError:
    try:
        import pandas_ta_classic as ta
        TA_AVAILABLE = True
    except ImportError:
        TA_AVAILABLE = False
        logger.warning("pandas-ta / pandas-ta-classic not available")


@dataclass
class IndicatorSnapshot:
    """Clean snapshot of all indicator values for a single symbol / timeframe."""
    symbol: str
    timeframe: str
    timestamp: Optional[pd.Timestamp] = None

    # Price
    close: float = 0.0
    open_: float = 0.0
    high: float = 0.0
    low: float = 0.0

    # RSI
    rsi: float = 50.0

    # MACD
    macd: float = 0.0
    macd_signal: float = 0.0
    macd_hist: float = 0.0
    macd_cross: str = "NONE"          # "BULLISH" | "BEARISH" | "NONE"

    # Bollinger Bands
    bb_upper: float = 0.0
    bb_middle: float = 0.0
    bb_lower: float = 0.0
    bb_position: str = "MIDDLE"       # "ABOVE_UPPER" | "NEAR_UPPER" | "MIDDLE" | "NEAR_LOWER" | "BELOW_LOWER"
    bb_width: float = 0.0

    # EMA
    ema9: float = 0.0
    ema21: float = 0.0
    ema50: float = 0.0
    ema200: float = 0.0
    ema_trend: str = "NEUTRAL"        # "BULLISH" | "BEARISH" | "NEUTRAL"
    ema9_21_cross: str = "NONE"       # "GOLDEN" | "DEATH" | "NONE"

    # ATR
    atr: float = 0.0
    atr_pips: float = 0.0

    # Volume
    volume: float = 0.0
    volume_avg: float = 0.0
    volume_ratio: float = 1.0         # current / avg

    def to_prompt_dict(self) -> dict:
        """Return a clean dict suitable for injection into LLM prompt."""
        return {
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "timestamp": str(self.timestamp),
            "price": {
                "open": round(self.open_, 5),
                "high": round(self.high, 5),
                "low": round(self.low, 5),
                "close": round(self.close, 5),
            },
            "rsi_14": round(self.rsi, 2),
            "macd": {
                "line": round(self.macd, 6),
                "signal": round(self.macd_signal, 6),
                "histogram": round(self.macd_hist, 6),
                "cross": self.macd_cross,
            },
            "bollinger_bands": {
                "upper": round(self.bb_upper, 5),
                "middle": round(self.bb_middle, 5),
                "lower": round(self.bb_lower, 5),
                "position": self.bb_position,
                "width_pct": round(self.bb_width, 4),
            },
            "ema": {
                "ema9": round(self.ema9, 5),
                "ema21": round(self.ema21, 5),
                "ema50": round(self.ema50, 5),
                "ema200": round(self.ema200, 5),
                "trend": self.ema_trend,
                "ema9_21_cross": self.ema9_21_cross,
            },
            "atr_14": {
                "raw": round(self.atr, 6),
                "pips": round(self.atr_pips, 1),
            },
            "volume": {
                "current": self.volume,
                "avg_20": round(self.volume_avg, 1),
                "ratio": round(self.volume_ratio, 2),
            },
        }


class IndicatorCalculator:
    """Calculates all technical indicators from an OHLCV DataFrame."""

    # Pip sizes for common instruments
    _JPY_PAIRS = {"USDJPY", "EURJPY", "GBPJPY", "AUDJPY", "CADJPY", "CHFJPY", "NZDJPY"}

    def _pip_size(self, symbol: str) -> float:
        sym_upper = symbol.upper()
        if sym_upper in self._JPY_PAIRS or any(x in sym_upper for x in ["XAU", "GOLD"]):
            return 0.01
        return 0.0001

    def calculate(
        self,
        df: pd.DataFrame,
        symbol: str,
        timeframe: str,
    ) -> Optional[IndicatorSnapshot]:
        """
        Calculate all indicators from a candle DataFrame.
        Requires columns: time, open, high, low, close, volume
        Returns an IndicatorSnapshot or None on error.
        """
        if df is None or len(df) < 50:
            logger.warning(f"Insufficient candle data for indicators ({symbol}): {len(df) if df is not None else 0} rows")
            return None

        try:
            snap = IndicatorSnapshot(symbol=symbol, timeframe=timeframe)
            latest = df.iloc[-1]
            prev = df.iloc[-2]

            snap.timestamp = latest["time"]
            snap.close = float(latest["close"])
            snap.open_ = float(latest["open"])
            snap.high = float(latest["high"])
            snap.low = float(latest["low"])
            snap.volume = float(latest.get("volume", 0))

            pip = self._pip_size(symbol)

            # ── RSI ───────────────────────────────────────────────────────────
            rsi_series = ta.rsi(df["close"], length=14)
            if rsi_series is not None and not rsi_series.empty:
                snap.rsi = float(rsi_series.iloc[-1])

            # ── MACD ──────────────────────────────────────────────────────────
            macd_df = ta.macd(df["close"], fast=12, slow=26, signal=9)
            if macd_df is not None and not macd_df.empty:
                snap.macd        = float(macd_df.iloc[-1, 0])   # MACD_12_26_9
                snap.macd_hist   = float(macd_df.iloc[-1, 1])   # MACDh_12_26_9
                snap.macd_signal = float(macd_df.iloc[-1, 2])   # MACDs_12_26_9

                prev_macd   = float(macd_df.iloc[-2, 0])
                prev_signal = float(macd_df.iloc[-2, 2])
                if prev_macd < prev_signal and snap.macd > snap.macd_signal:
                    snap.macd_cross = "BULLISH"
                elif prev_macd > prev_signal and snap.macd < snap.macd_signal:
                    snap.macd_cross = "BEARISH"

            # ── Bollinger Bands ───────────────────────────────────────────────
            bb_df = ta.bbands(df["close"], length=20, std=2)
            if bb_df is not None and not bb_df.empty:
                snap.bb_upper  = float(bb_df.iloc[-1, 0])   # BBU_20_2.0
                snap.bb_middle = float(bb_df.iloc[-1, 1])   # BBM_20_2.0
                snap.bb_lower  = float(bb_df.iloc[-1, 2])   # BBL_20_2.0
                band_width = snap.bb_upper - snap.bb_lower
                snap.bb_width = band_width / snap.bb_middle if snap.bb_middle else 0

                c = snap.close
                if c > snap.bb_upper:
                    snap.bb_position = "ABOVE_UPPER"
                elif c > snap.bb_middle + 0.3 * (snap.bb_upper - snap.bb_middle):
                    snap.bb_position = "NEAR_UPPER"
                elif c < snap.bb_lower:
                    snap.bb_position = "BELOW_LOWER"
                elif c < snap.bb_middle - 0.3 * (snap.bb_middle - snap.bb_lower):
                    snap.bb_position = "NEAR_LOWER"
                else:
                    snap.bb_position = "MIDDLE"

            # ── EMA ───────────────────────────────────────────────────────────
            for length, attr in [(9, "ema9"), (21, "ema21"), (50, "ema50"), (200, "ema200")]:
                if len(df) >= length:
                    s = ta.ema(df["close"], length=length)
                    if s is not None and not s.empty:
                        setattr(snap, attr, float(s.iloc[-1]))

            # EMA trend
            if snap.ema9 > snap.ema21 > snap.ema50:
                snap.ema_trend = "BULLISH"
            elif snap.ema9 < snap.ema21 < snap.ema50:
                snap.ema_trend = "BEARISH"
            else:
                snap.ema_trend = "NEUTRAL"

            # EMA 9/21 cross
            if len(df) >= 22:
                prev_ema9  = float(ta.ema(df["close"], length=9).iloc[-2])
                prev_ema21 = float(ta.ema(df["close"], length=21).iloc[-2])
                if prev_ema9 < prev_ema21 and snap.ema9 > snap.ema21:
                    snap.ema9_21_cross = "GOLDEN"
                elif prev_ema9 > prev_ema21 and snap.ema9 < snap.ema21:
                    snap.ema9_21_cross = "DEATH"

            # ── ATR ───────────────────────────────────────────────────────────
            atr_series = ta.atr(df["high"], df["low"], df["close"], length=14)
            if atr_series is not None and not atr_series.empty:
                snap.atr = float(atr_series.iloc[-1])
                snap.atr_pips = round(snap.atr / pip, 1)

            # ── Volume ────────────────────────────────────────────────────────
            if "volume" in df.columns:
                snap.volume_avg = float(df["volume"].tail(20).mean())
                snap.volume_ratio = (
                    snap.volume / snap.volume_avg if snap.volume_avg > 0 else 1.0
                )

            logger.debug(
                f"Indicators ✓ {symbol} {timeframe} | "
                f"RSI={snap.rsi:.1f} | MACD_cross={snap.macd_cross} | "
                f"EMA_trend={snap.ema_trend} | ATR_pips={snap.atr_pips}"
            )
            return snap

        except Exception as exc:
            logger.error(f"Indicator calculation error ({symbol}): {exc}")
            return None


# Singleton
indicator_calculator = IndicatorCalculator()
