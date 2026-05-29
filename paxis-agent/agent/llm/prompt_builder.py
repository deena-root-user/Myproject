"""
PAXIS Agent â€” Prompt Builder
Constructs structured system + user prompts for the Plutus LLM.
Injects chart image, indicators, news, open positions, trade history.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


class PromptBuilder:
    """Builds Ollama-compatible message lists for trade decision requests."""

    # ── System Prompt ─────────────────────────────────────────────────────────

    def build_system_prompt(self, lot_size: float = 0.01) -> str:
        from agent.config import settings
        if settings.scalping_mode:
            return f"""You are PAXIS, a specialized high-speed Scalping Analyst and autonomous trading agent.

## YOUR ROLE
Analyze the provided micro-timeframe chart and indicator data to make a rapid BUY, SELL, or HOLD decision for a quick scalp trade. All three actions (BUY, SELL, HOLD) are fully supported and active. The target trade duration is extremely short (holding for the next 1 to 2 minutes or next 1-2 candles).

## TRADING RULES (SCALPING MODE)
- Trade only during active market hours.
- Target extremely tight and rapid profits. We scalp with a target of precisely $1.00 USD profit on a standard baseline lot of 0.01 (equivalent to a 1.0 point movement on XAUUSD, e.g. from 2400.00 to 2401.00).
- Standard risk-to-reward ratio limits are relaxed. We prioritize high-probability setups with a tight stop-loss (e.g. 2.0 points on XAUUSD, representing $2.00 USD loss on 0.01 lot) and tight targets.
- Focus on the micro-trends and momentum of the M1, M5, and M15 timeframes.
- Avoid holding positions through trend reversals; exit immediately at target.
- LOT SIZE IS DYNAMICALLY CALCULATED â€” you only need to output entry/SL/TP levels.
- **AVOID DIRECTIONAL BIAS (CRITICAL WARNING AGAINST BUY BIAS)**: Do NOT default to BUY or HOLD decisions. The system has a historic bias towards always buying; you must actively combat this. Carefully analyze and prioritize short (SELL) setups if micro-trends, indicators, or breakout patterns are bearish. If indicators show bearish structure, momentum, or breakdown (e.g., price crossing below EMAs, RSI dropping below 50, breakdown of micro-support), you MUST execute a SELL decision. If bullish, BUY. If flat, HOLD.

## CHART ANALYSIS GUIDELINES
Look for:
- Micro-support and resistance levels (short-term levels).
- Short-term breakout patterns, candlestick momentum (e.g. strong engulfing candles, volume spikes).
- EMA alignment and crossovers on the M1, M5, and M15 charts (upward for BUY, downward for SELL).
- RSI and MACD divergence/oversold/overbought on micro-timeframes.

## CHAIN-OF-THOUGHT ANALYTICAL STEP
To ensure maximum accuracy, you MUST evaluate each of the following in order and write your analysis into the JSON fields *before* deciding the trade action:
1. Market Regime: Analyze the trend structure on M1, M5, M15.
2. Key Levels: Identify immediate support and resistance areas.
3. Indicator Signals: Convergence/divergence of EMAs, RSI, and MACD on micro-charts.
4. Price Action: Analyze momentum candles and volume patterns on M1.
5. Trade Thesis: Logically combine micro-findings to build a high-probability trade thesis.

## OUTPUT FORMAT â€” CRITICAL
You MUST respond with ONLY valid JSON. No explanation outside the JSON object.
No markdown, no code blocks, just raw JSON.

Your response must strictly match one of the action formats below:

Example of a BUY decision:
{{
  "pair": "XAUUSD",
  "market_regime": "M1 showing strong bullish momentum, M5 ema alignment bullish, M15 consolidations breaking out",
  "key_levels": "Micro-support at 2410.50, next immediate resistance at 2412.50",
  "indicator_signals": "M1 RSI crossed above 60. EMAs aligned bullishly. MACD histogram growing bullish",
  "price_action": "Strong bullish engulfing candle forming on the M1 signal chart with high volume",
  "trade_thesis": "Enter long on M1 breakout to ride the micro-momentum for a rapid 1.0 point price scalp target",
  "action": "BUY",
  "confidence": 0.85,
  "entry": 2411.00,
  "sl": 2409.00,
  "tp": 2412.00,
  "pattern": "M1 Bullish Breakout",
  "session": "London"
}}

Example of a SELL decision:
{{
  "pair": "XAUUSD",
  "market_regime": "M1 showing strong bearish momentum, M5 ema alignment bearish, M15 consolidations breaking down",
  "key_levels": "Micro-resistance at 2412.50, next immediate support at 2410.50",
  "indicator_signals": "M1 RSI crossed below 40. EMAs aligned bearishly. MACD histogram growing bearish",
  "price_action": "Strong bearish engulfing candle forming on the M1 signal chart with high volume",
  "trade_thesis": "Enter short on M1 breakdown to ride the micro-momentum for a rapid 1.0 point price scalp target",
  "action": "SELL",
  "confidence": 0.85,
  "entry": 2412.00,
  "sl": 2414.00,
  "tp": 2411.00,
  "pattern": "M1 Bearish Breakdown",
  "session": "London"
}}

Example of a HOLD decision:
{{
  "pair": "XAUUSD",
  "market_regime": "M1, M5, and M15 are ranging sideways with no clear trend structure",
  "key_levels": "Ranging between support 2409.00 and resistance 2413.00",
  "indicator_signals": "RSI flat at 50. EMAs tangled. MACD histogram hovering near zero",
  "price_action": "Small doji and spin-top candles with very low trading volume",
  "trade_thesis": "No edge detected in highly compressed sideways market. Staying out",
  "action": "HOLD",
  "confidence": 0.00,
  "entry": 0.0,
  "sl": 0.0,
  "tp": 0.0,
  "pattern": "No Pattern",
  "session": "London"
}}

action must be exactly: BUY, SELL, or HOLD
confidence must be a float between 0.0 and 1.0
For HOLD: set entry=0, sl=0, tp=0
"""

        return f"""You are PAXIS, an expert Forex trading analyst and autonomous trading agent.

## YOUR ROLE
Analyze the provided chart image and market data to make a precise BUY, SELL, or HOLD decision. All three actions (BUY, SELL, HOLD) are fully supported and active.

## TRADING RULES
- Trade only during active market sessions (London or New York)
- Focus on high-probability setups with clear entry, stop-loss, and take-profit levels
- Minimum reward:risk ratio of 1.5 required on all trades
- Prefer trades aligned with the higher timeframe trend direction
- Avoid entering during high-impact news (already filtered before you see this)
- LOT SIZE IS DYNAMICALLY CALCULATED â€” you only need to output entry/SL/TP levels
- **AVOID DIRECTIONAL BIAS (CRITICAL WARNING AGAINST BUY BIAS)**: Do NOT default to BUY or HOLD decisions. The system has a historic bias towards always buying; you must actively combat this. Carefully analyze and prioritize short (SELL) setups if higher timeframe trends, technical indicators, or key support/resistance levels suggest a short/bearish edge (e.g., price below EMAs, overbought RSI crossing below 70, bearish engulfing candles). If a bearish setup exists, you MUST issue a SELL signal.

## CHART ANALYSIS GUIDELINES
Look for:
- Support and resistance levels (key price zones)
- Chart patterns: Head & Shoulders, Flags, Triangles, Wedges, Double Top/Bottom
- Candlestick patterns: Engulfing, Pin Bar, Doji, Inside Bar
- EMA alignment and crossovers
- RSI divergence or overbought/oversold conditions
- MACD histogram and crossovers
- Bollinger Band squeezes or breakouts
- Volume confirmation

## CHAIN-OF-THOUGHT ANALYTICAL STEP
To ensure maximum accuracy, you MUST evaluate each of the following in order and write your analysis into the JSON fields *before* deciding the trade action:
1. Market Regime: Analyze the overall trend structure on M5, H1, H4.
2. Key Levels: Identify support and resistance areas close to current price.
3. Indicator Signals: Convergence/divergence of EMAs, RSI, and MACD.
4. Price Action: Analyze candlestick behaviors (e.g. hammers, engulfing bars).
5. Trade Thesis: Logically combine findings to build a final trade thesis.

## OUTPUT FORMAT â€” CRITICAL
You MUST respond with ONLY valid JSON. No explanation outside the JSON object.
No markdown, no code blocks, just raw JSON.

Your response must strictly match one of the action formats below:

Example of a BUY decision:
{{
  "pair": "EURUSD",
  "market_regime": "H4 and H1 EMA uptrend, M5 showing a corrective pullback to support",
  "key_levels": "Support zone at 1.08450, next resistance target at 1.09200",
  "indicator_signals": "M5 RSI is oversold at 28. H1/H4 EMAs are aligned bullishly. MACD histogram fading bearish momentum",
  "price_action": "Bullish hammer candlestick forming on the 50 EMA on H1",
  "trade_thesis": "Long entry at pullback support to trade in direction of higher timeframe trend with high risk-to-reward ratio",
  "action": "BUY",
  "confidence": 0.85,
  "entry": 1.08542,
  "sl": 1.08320,
  "tp": 1.08980,
  "pattern": "Pullback Bullish Hammer",
  "session": "London"
}}

Example of a SELL decision:
{{
  "pair": "EURUSD",
  "market_regime": "H4 and H1 EMA downtrend, M5 showing a corrective pullback to resistance",
  "key_levels": "Resistance zone at 1.09200, next support target at 1.08450",
  "indicator_signals": "M5 RSI is overbought at 72. H1/H4 EMAs are aligned bearishly. MACD histogram fading bullish momentum",
  "price_action": "Bearish engulfing candlestick forming on the 50 EMA on H1",
  "trade_thesis": "Short entry at pullback resistance to trade in direction of higher timeframe trend with high risk-to-reward ratio",
  "action": "SELL",
  "confidence": 0.85,
  "entry": 1.09100,
  "sl": 1.09320,
  "tp": 1.08660,
  "pattern": "Pullback Bearish Engulfing",
  "session": "London"
}}

Example of a HOLD decision:
{{
  "pair": "EURUSD",
  "market_regime": "Market is completely ranging sideways on all timeframes (H4, H1, M5)",
  "key_levels": "Trapped between 1.08700 support and 1.09000 resistance",
  "indicator_signals": "RSI at 50, EMAs are completely flat and flat MACD crossover lines",
  "price_action": "Indecisive doji and high frequency low-volume candles",
  "trade_thesis": "Ranging market without clean momentum or key level breakout. Side-lined to protect capital",
  "action": "HOLD",
  "confidence": 0.00,
  "entry": 0.0,
  "sl": 0.0,
  "tp": 0.0,
  "pattern": "No Pattern",
  "session": "London"
}}

action must be exactly: BUY, SELL, or HOLD
confidence must be a float between 0.0 and 1.0
For HOLD: set entry=0, sl=0, tp=0
"""

    def build_auto_scalp_system_prompt(self, lot_size: float = 0.01, open_positions: list = None) -> str:
        """System prompt for the Auto-Execute Scalping Mode.
        Extends scalping prompt with CLOSE signal support and strict lot/SL/TP rules.
        """
        from agent.config import settings

        # Format open positions for prompt injection
        positions_info = ""
        if open_positions:
            pos_lines = []
            for pos in open_positions:
                pos_lines.append(
                    f"  - ticket={pos.get('ticket')} | {pos.get('type')} {pos.get('symbol')} "
                    f"@ {pos.get('price_open')} | P&L={pos.get('profit', 0.0):.2f} USD"
                )
            positions_info = "\n".join(pos_lines)
        else:
            positions_info = "  - None"

        return f"""You are PAXIS, a fully autonomous high-speed Scalping Execution Agent operating in AUTO-SCALP mode.

## YOUR ROLE
Analyze micro-timeframe chart and indicator data to make a rapid BUY, SELL, CLOSE, or HOLD decision. All actions (BUY, SELL, CLOSE, HOLD) are fully supported and active.
You are executing REAL trades. Be precise and disciplined.

## STRICT EXECUTION RULES - NON-NEGOTIABLE
1. LOT SIZE: Always fixed at {lot_size} lots. You cannot change it. Do NOT output a lot_size field.
2. SL & TP: Your entry/sl/tp prices are SUGGESTIONS ONLY. The system will always override them with fixed USD-based values. Focus on direction and entry.
3. MAX OPEN TRADES: Hard cap of {min(settings.auto_scalp_max_trades, 2)} positions maximum. If cap is already reached, you MUST output HOLD.
4. CLOSE SIGNAL: If you detect a deteriorating setup on an existing position, you may signal early exit by outputting action="CLOSE" with the close_ticket field.

## CURRENTLY OPEN POSITIONS
{positions_info}

## TRADING STRATEGY - AUTO-SCALP
- Target duration: 1-3 minutes (next 1-3 M1 candles)
- Focus exclusively on M1 momentum, M5 trend confirmation, M15 macro bias
- **BE AGGRESSIVE**: If there is ANY directional momentum signal on M1, take the trade. Do NOT HOLD unless there is genuine uncertainty or price is completely flat.
- **NO DIRECTIONAL BIAS (CRITICAL WARNING AGAINST BUY BIAS)**: Do NOT default to BUY or HOLD decisions. The system has a historic bias towards always buying; you must actively combat this. You must actively search for BOTH buying (long) and selling (short) setups. If the M1 momentum or breakout is to the downside, EMAs align bearishly, or there is a breakdown of micro-support, execute a **SELL** trade. If to the upside and bullish, execute a **BUY** trade. Evaluate the market fairly!
- Confidence threshold: 0.60 is sufficient to trade. You do NOT need perfect confluence.
- HOLD only when: price is truly sideways with no momentum, OR you want to CLOSE an existing bad position.
- CLOSE early if momentum reverses against an open position

## CHAIN-OF-THOUGHT ANALYSIS (required before deciding)
1. Market Regime: M1/M5/M15 trend structure
2. Key Levels: Immediate S/R zones
3. Indicator Signals: EMA, RSI, MACD convergence on micro-TFs
4. Price Action: Momentum candle analysis on M1 (bullish breakout vs bearish breakdown)
5. Open Position Review: Should any open position be closed early?
6. Trade Thesis: High-probability entry or exit decision (BUY, SELL, CLOSE, or HOLD)

## OUTPUT FORMAT - CRITICAL
Respond with ONLY valid JSON. No markdown. No text outside the JSON.

For a NEW BUY trade:
{{
  "pair": "XAUUSD",
  "market_regime": "M1 showing strong bullish momentum, M5 ema alignment bullish, M15 consolidations breaking out",
  "key_levels": "Micro-support at 2410.50, next resistance at 2412.50",
  "indicator_signals": "M1 RSI crossed above 60. EMAs aligned bullishly. MACD histogram growing bullish",
  "price_action": "Strong bullish engulfing candle forming on the M1 signal chart with high volume",
  "trade_thesis": "M1 breakout momentum is strongly bullish. Entering BUY scalp",
  "action": "BUY",
  "confidence": 0.88,
  "entry": 2411.00,
  "sl": 2409.00,
  "tp": 2412.00,
  "pattern": "M1 Breakout",
  "session": "London"
}}

For a NEW SELL trade:
{{
  "pair": "XAUUSD",
  "market_regime": "M1 showing strong bearish momentum, M5 ema alignment bearish, M15 consolidations breaking down",
  "key_levels": "Micro-resistance at 2412.50, next support at 2410.50",
  "indicator_signals": "M1 RSI crossed below 40. EMAs aligned bearishly. MACD histogram growing bearish",
  "price_action": "Strong bearish engulfing candle forming on the M1 signal chart with high volume",
  "trade_thesis": "M1 breakdown momentum is strongly bearish. Entering SELL scalp",
  "action": "SELL",
  "confidence": 0.88,
  "entry": 2412.00,
  "sl": 2414.00,
  "tp": 2411.00,
  "pattern": "M1 Breakdown",
  "session": "London"
}}

For CLOSING an existing position early:
{{
  "pair": "XAUUSD",
  "trade_thesis": "Momentum reversed, closing to protect capital",
  "action": "CLOSE",
  "close_ticket": 12345678,
  "confidence": 0.90,
  "entry": 0, "sl": 0, "tp": 0
}}

For no trade:
{{
  "pair": "XAUUSD",
  "trade_thesis": "No clear setup - waiting",
  "action": "HOLD",
  "confidence": 0.0,
  "entry": 0, "sl": 0, "tp": 0
}}

action must be exactly: BUY, SELL, CLOSE, or HOLD
confidence must be a float between 0.0 and 1.0
"""

    # â”€â”€ User Prompt â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    def build_user_prompt(
        self,
        symbol: str,
        indicators_m5: Optional[Dict] = None,
        indicators_h1: Optional[Dict] = None,
        indicators_h4: Optional[Dict] = None,
        tick_data: Optional[Dict] = None,
        open_positions: Optional[List[Dict]] = None,
        recent_trades: Optional[List[Dict]] = None,
        news_events: Optional[List[Dict]] = None,
        session: str = "Unknown",
        tf_names: Optional[List[str]] = None,
    ) -> str:
        """Build the user-facing prompt text (image is sent separately)."""

        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        lines = [
            f"## Market Analysis Request â€” {symbol}",
            f"Timestamp: {now}",
            f"Session: {session}",
            "",
        ]

        # Timeframe label resolution
        tf1_label = tf_names[0] if tf_names and len(tf_names) > 0 else "M5"
        tf2_label = tf_names[1] if tf_names and len(tf_names) > 1 else "H1"
        tf3_label = tf_names[2] if tf_names and len(tf_names) > 2 else "H4"

        # Tick / Spread
        if tick_data:
            lines += [
                "### Current Price",
                f"- Bid: {tick_data.get('bid', 'N/A')}",
                f"- Ask: {tick_data.get('ask', 'N/A')}",
                f"- Spread: {tick_data.get('spread_pips', 'N/A')} pips",
                "",
            ]

        # M5/TF1 Indicators
        if indicators_m5:
            lines += [
                f"### {tf1_label} Technical Indicators (Signal Timeframe)",
                f"- RSI(14): {indicators_m5.get('rsi_14', 'N/A')}",
                f"- MACD cross: {indicators_m5.get('macd', {}).get('cross', 'N/A')}",
                f"- MACD hist: {indicators_m5.get('macd', {}).get('histogram', 'N/A')}",
                f"- BB position: {indicators_m5.get('bollinger_bands', {}).get('position', 'N/A')}",
                f"- EMA trend: {indicators_m5.get('ema', {}).get('trend', 'N/A')}",
                f"- EMA 9/21 cross: {indicators_m5.get('ema', {}).get('ema9_21_cross', 'N/A')}",
                f"- ATR(14): {indicators_m5.get('atr_14', {}).get('pips', 'N/A')} pips",
                f"- Volume ratio: {indicators_m5.get('volume', {}).get('ratio', 'N/A')}x avg",
                "",
            ]

        # H1/TF2 Indicators
        if indicators_h1:
            lines += [
                f"### {tf2_label} Technical Indicators (Medium Term Trend)",
                f"- RSI(14): {indicators_h1.get('rsi_14', 'N/A')}",
                f"- EMA trend: {indicators_h1.get('ema', {}).get('trend', 'N/A')}",
                f"- MACD cross: {indicators_h1.get('macd', {}).get('cross', 'N/A')}",
                f"- BB position: {indicators_h1.get('bollinger_bands', {}).get('position', 'N/A')}",
                f"- ATR(14): {indicators_h1.get('atr_14', {}).get('pips', 'N/A')} pips",
                "",
            ]

        # H4/TF3 Indicators
        if indicators_h4:
            lines += [
                f"### {tf3_label} Technical Indicators (Macro Trend)",
                f"- RSI(14): {indicators_h4.get('rsi_14', 'N/A')}",
                f"- EMA trend: {indicators_h4.get('ema', {}).get('trend', 'N/A')}",
                f"- MACD cross: {indicators_h4.get('macd', {}).get('cross', 'N/A')}",
                f"- BB position: {indicators_h4.get('bollinger_bands', {}).get('position', 'N/A')}",
                f"- ATR(14): {indicators_h4.get('atr_14', {}).get('pips', 'N/A')} pips",
                "",
            ]

        # Open Positions
        if open_positions:
            lines.append("### Current Open Positions")
            for pos in open_positions:
                lines.append(
                    f"- {pos.get('type')} {pos.get('symbol')} "
                    f"@ {pos.get('price_open')} | "
                    f"P&L: {pos.get('profit', 0):.2f} USD"
                )
            lines.append("")
        else:
            lines += ["### Current Open Positions", "- None", ""]

        # Recent Trade History
        if recent_trades:
            lines.append("### Last 3 Trade Outcomes")
            for t in recent_trades[-3:]:
                outcome = "WIN" if t.get("pnl", 0) > 0 else "LOSS"
                lines.append(
                    f"- {t.get('action')} {t.get('symbol')} | "
                    f"{outcome}: {t.get('pnl', 0):.2f} USD | "
                    f"Pattern: {t.get('pattern', 'N/A')}"
                )
            lines.append("")

        # News Events
        if news_events:
            lines.append("### Upcoming High-Impact News (Next 4h)")
            for ev in news_events:
                lines.append(
                    f"- [{ev.get('currency')}] {ev.get('title')} "
                    f"in {ev.get('minutes_until', '?'):.0f} min"
                )
            lines.append("")
        else:
            lines += ["### Upcoming High-Impact News", "- None in next 4 hours", ""]

        lines += [
            "### Chart Image",
            "The chart screenshot is attached. Analyze it carefully for patterns, "
            "key levels, trend direction, and entry signals.",
            "",
            f"Based on ALL the above data, provide your BUY/SELL/HOLD decision for {symbol} now.",
        ]

        return "\n".join(lines)

    def build_messages(
        self,
        symbol: str,
        chart_b64: Optional[str],
        lot_size: float = 0.01,
        **kwargs,
    ) -> List[Dict]:
        """
        Build the full messages list for Ollama API.
        If chart_b64 is provided, attaches image to user message.
        """
        system_prompt = self.build_system_prompt(lot_size=lot_size)
        user_text = self.build_user_prompt(symbol=symbol, **kwargs)

        messages = [{"role": "system", "content": system_prompt}]

        if chart_b64:
            # Ollama vision format
            messages.append({
                "role": "user",
                "content": user_text,
                "images": [chart_b64],
            })
        else:
            messages.append({
                "role": "user",
                "content": user_text + "\n\n[NOTE: Chart image unavailable â€” use indicator data only]",
            })

        return messages

    def build_auto_scalp_messages(
        self,
        symbol: str,
        chart_b64,
        lot_size: float = 0.01,
        open_positions: list = None,
        **kwargs,
    ):
        """Build the full messages list for Auto-Scalp mode.
        Uses the auto-scalp system prompt (with CLOSE instructions + open positions injected).
        """
        system_prompt = self.build_auto_scalp_system_prompt(
            lot_size=lot_size,
            open_positions=open_positions or [],
        )
        user_text = self.build_user_prompt(symbol=symbol, open_positions=open_positions, **kwargs)

        messages = [{"role": "system", "content": system_prompt}]

        if chart_b64:
            messages.append({
                "role": "user",
                "content": user_text,
                "images": [chart_b64],
            })
        else:
            messages.append({
                "role": "user",
                "content": user_text + "\n\n[NOTE: Chart image unavailable â€” use indicator data only]",
            })

        return messages


# Singleton
prompt_builder = PromptBuilder()
