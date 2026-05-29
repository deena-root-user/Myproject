"""
PAXIS Dashboard — FastAPI Backend
REST API + WebSocket server for the trading dashboard.
Run: uvicorn dashboard.backend.app:app --reload --port 8000
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone, date
from typing import List, Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func, and_
import os

from loguru import logger
from agent.config import settings
from agent.execution.mt5_bridge import mt5_bridge
from agent.execution.order_tracker import order_tracker
from agent.data.mt5_feed import mt5_feed
from agent.risk.gate import risk_gate
from agent.notify.telegram_bot import telegram_bot
from dashboard.backend.database import init_db, get_db, AsyncSessionLocal
from dashboard.backend.models import Trade, LLMDecision, EquitySnapshot, AgentConfig
from dashboard.backend.ws_manager import ws_manager

app = FastAPI(
    title="PAXIS Trading Agent Dashboard",
    version="1.0.0",
    description="Autonomous LLM Forex Trading Agent — Control Panel",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Startup ───────────────────────────────────────────────────────────────────

async def equity_logger_loop():
    logger.info("Starting background equity logger loop...")
    while True:
        try:
            await asyncio.sleep(30)
            if not mt5_feed.is_connected():
                mt5_feed.connect()
                
            balance = mt5_feed.get_account_balance()
            equity = mt5_feed.get_account_equity()
            if balance is not None and equity is not None:
                floating_pnl = round(equity - balance, 2)
                async with AsyncSessionLocal() as db:
                    snapshot = EquitySnapshot(
                        balance=balance,
                        equity=equity,
                        floating_pnl=floating_pnl,
                        timestamp=datetime.now(timezone.utc)
                    )
                    db.add(snapshot)
                    await db.commit()
                    # broadcast
                    await ws_manager.broadcast_equity(snapshot.to_dict())
                    logger.debug(f"[EQUITY LOGGER] Saved and broadcasted snapshot: balance={balance}, equity={equity}")
        except Exception as e:
            logger.error(f"Error in equity logger loop: {e}")

@app.on_event("startup")
async def on_startup():
    await init_db()
    
    # Connect MT5 feed (or simulator) for this backend process
    mt5_feed.connect()
    
    # Start equity logging task
    asyncio.create_task(equity_logger_loop())
    
    # Load settings from agent_config table into memory on startup
    try:
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(AgentConfig))
            configs = result.scalars().all()
            for cfg in configs:
                if cfg.key == "lot_size":
                    try:
                        settings.lot_size = round(float(cfg.value), 2)
                        logger.info(f"Loaded lot_size from DB on startup: {settings.lot_size}")
                    except ValueError:
                        pass
                elif cfg.key == "trading_pairs":
                    settings.trading_pairs = cfg.value
                    logger.info(f"Loaded trading_pairs from DB on startup: {settings.trading_pairs}")
                elif cfg.key == "paused":
                    is_p = cfg.value.lower() == "true"
                    risk_gate.set_paused(is_p)
                    logger.info(f"Loaded paused status from DB on startup: {is_p}")
                elif cfg.key == "disable_risk_gate":
                    settings.disable_risk_gate = cfg.value.lower() == "true"
                    logger.info(f"Loaded disable_risk_gate from DB on startup: {settings.disable_risk_gate}")
                elif cfg.key == "auto_scalp_mode":
                    settings.auto_scalp_mode = cfg.value.lower() == "true"
                    logger.info(f"Loaded auto_scalp_mode from DB on startup: {settings.auto_scalp_mode}")
                elif cfg.key == "auto_scalp_sl_usd":
                    try:
                        settings.auto_scalp_sl_usd = float(cfg.value)
                    except ValueError:
                        pass
                elif cfg.key == "auto_scalp_tp_usd":
                    try:
                        settings.auto_scalp_tp_usd = float(cfg.value)
                    except ValueError:
                        pass
                elif cfg.key == "auto_scalp_cycle_minutes":
                    try:
                        settings.auto_scalp_cycle_minutes = int(cfg.value)
                    except ValueError:
                        pass
    except Exception as e:
        logger.error(f"Error loading config on startup: {e}")



# ── Pydantic Schemas ──────────────────────────────────────────────────────────

class LotUpdateRequest(BaseModel):
    lot_size: float

class PairsUpdateRequest(BaseModel):
    trading_pairs: str

class TradeResponse(BaseModel):
    trades: List[dict]
    total: int

class PnlSummary(BaseModel):
    today_pnl: float
    today_wins: int
    today_losses: int
    total_trades: int
    win_rate: float
    balance: Optional[float]
    equity: Optional[float]

class DecisionLogRequest(BaseModel):
    symbol: str
    action: str
    confidence: float
    entry: float
    sl: float
    tp: float
    rr_ratio: float
    pattern: Optional[str] = ""
    session: Optional[str] = ""
    reasoning: Optional[str] = ""
    risk_passed: bool
    block_reason: Optional[str] = ""
    executed: bool
    ticket: Optional[int] = None

class TradeOpenRequest(BaseModel):
    ticket: int
    symbol: str
    action: str
    lot_size: float
    entry_price: float
    sl: float
    tp: float
    pattern: Optional[str] = ""
    confidence: Optional[float] = 0.0
    reasoning: Optional[str] = ""
    dry_run: bool

class TradeCloseRequest(BaseModel):
    ticket: int
    close_price: float
    pnl: float
    outcome: str


# ── Agent Status ──────────────────────────────────────────────────────────────

@app.get("/api/status")
async def get_status():
    """Agent health and status."""
    mt5_connected = mt5_feed.is_connected()
    in_session, session_name = risk_gate.check_session()
    return {
        "agent_running":   True,
        "dry_run":         settings.dry_run,
        "paused":          risk_gate.is_paused,
        "mt5_connected":   mt5_connected,
        "in_session":      in_session,
        "session":         session_name,
        "model":           settings.ollama_model,
        "lot_size":        settings.lot_size,
        "pairs":           settings.pairs_list,
        "ws_clients":      ws_manager.connection_count,
        "auto_scalp_mode": settings.auto_scalp_mode,
        "auto_scalp_sl":   settings.auto_scalp_sl_usd,
        "auto_scalp_tp":   settings.auto_scalp_tp_usd,
        "auto_scalp_cycle": settings.auto_scalp_cycle_minutes,
        "auto_scalp_max":  min(settings.auto_scalp_max_trades, 2),
        "disable_risk_gate": settings.disable_risk_gate,
        "timestamp":       datetime.now(timezone.utc).isoformat(),
    }



# ── Trades ────────────────────────────────────────────────────────────────────

@app.get("/api/trades")
async def get_trades(
    status: Optional[str] = None,
    symbol: Optional[str] = None,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
):
    """Get all trades, optionally filtered."""
    q = select(Trade).order_by(desc(Trade.open_time)).limit(limit)
    if status:
        q = q.where(Trade.status == status.upper())
    if symbol:
        q = q.where(Trade.symbol == symbol.upper())
    result = await db.execute(q)
    trades = result.scalars().all()
    return {"trades": [t.to_dict() for t in trades], "total": len(trades)}


@app.get("/api/trades/open")
async def get_open_trades(db: AsyncSession = Depends(get_db)):
    """Live open positions from MT5 + DB combined."""
    is_simulated = settings.dry_run or (not mt5_feed._remote_active and not MT5_AVAILABLE)
    if is_simulated:
        result = await db.execute(select(Trade).where(Trade.status == "OPEN"))
        db_trades = result.scalars().all()
        positions = []
        for trade in db_trades:
            tick = mt5_feed.get_tick(trade.symbol)
            price_current = trade.entry_price
            profit = 0.0
            if tick:
                price_current = tick.ask if trade.action == "SELL" else tick.bid
                contract_size = 100.0 if "XAU" in trade.symbol.upper() or "GOLD" in trade.symbol.upper() else 100000.0
                if trade.action == "BUY":
                    profit = round((price_current - trade.entry_price) * contract_size * trade.lot_size, 2)
                else:
                    profit = round((trade.entry_price - price_current) * contract_size * trade.lot_size, 2)
            
            positions.append({
                "ticket": trade.ticket,
                "symbol": trade.symbol,
                "type": trade.action,
                "volume": trade.lot_size,
                "price_open": trade.entry_price,
                "price_current": price_current,
                "sl": trade.sl,
                "tp": trade.tp,
                "profit": profit,
                "time_open": trade.open_time.isoformat() if trade.open_time else None
            })
        return {"positions": positions, "count": len(positions)}

    live = mt5_feed.get_open_positions()
    # Normalize live timestamps to ISO strings for frontend JSON serialization
    positions = []
    for pos in live:
        time_val = pos.get("time_open")
        if hasattr(time_val, "isoformat"):
            time_str = time_val.isoformat()
        else:
            time_str = str(time_val)
        pos_copy = dict(pos)
        pos_copy["time_open"] = time_str
        positions.append(pos_copy)
    return {"positions": positions, "count": len(positions)}


# ── Equity Curve ──────────────────────────────────────────────────────────────

@app.get("/api/equity")
async def get_equity(limit: int = 500, db: AsyncSession = Depends(get_db)):
    """Equity curve data points for chart."""
    q = select(EquitySnapshot).order_by(EquitySnapshot.timestamp).limit(limit)
    result = await db.execute(q)
    snapshots = result.scalars().all()
    return {"snapshots": [s.to_dict() for s in snapshots]}


# ── LLM Decisions ─────────────────────────────────────────────────────────────

@app.get("/api/decisions")
async def get_decisions(limit: int = 50, db: AsyncSession = Depends(get_db)):
    """Recent LLM trade decisions."""
    q = select(LLMDecision).order_by(desc(LLMDecision.timestamp)).limit(limit)
    result = await db.execute(q)
    decisions = result.scalars().all()
    return {"decisions": [d.to_dict() for d in decisions]}


# ── P&L Summary ───────────────────────────────────────────────────────────────

@app.get("/api/pnl/today", response_model=PnlSummary)
async def get_today_pnl(db: AsyncSession = Depends(get_db)):
    """Today's P&L summary."""
    today = date.today()
    q = select(Trade).where(
        and_(
            Trade.status == "CLOSED",
            func.date(Trade.close_time) == today,
        )
    )
    result = await db.execute(q)
    trades = result.scalars().all()

    total_pnl = sum(t.pnl or 0 for t in trades)
    wins = sum(1 for t in trades if (t.pnl or 0) > 0)
    losses = sum(1 for t in trades if (t.pnl or 0) <= 0)
    win_rate = (wins / len(trades) * 100) if trades else 0.0

    balance = mt5_feed.get_account_balance()
    equity = mt5_feed.get_account_equity()

    return PnlSummary(
        today_pnl=round(total_pnl, 2),
        today_wins=wins,
        today_losses=losses,
        total_trades=len(trades),
        win_rate=round(win_rate, 1),
        balance=balance,
        equity=equity,
    )


# ── Lot Size (editable from dashboard) ───────────────────────────────────────

@app.get("/api/config/lot-size")
async def get_lot_size():
    return {"lot_size": settings.lot_size}


@app.post("/api/config/lot-size")
async def update_lot_size(
    body: LotUpdateRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Update lot size from dashboard.
    Shows popup confirmation on frontend — backend persists the change.
    """
    if body.lot_size <= 0 or body.lot_size > 100:
        raise HTTPException(400, "Lot size must be between 0.01 and 100")

    old_lot = settings.lot_size
    settings.lot_size = round(body.lot_size, 2)

    # Persist to DB config table
    result = await db.execute(
        select(AgentConfig).where(AgentConfig.key == "lot_size")
    )
    row = result.scalar_one_or_none()
    if row:
        row.value = str(settings.lot_size)
    else:
        db.add(AgentConfig(key="lot_size", value=str(settings.lot_size)))
    await db.commit()

    # Notify via WebSocket and Telegram
    await ws_manager.broadcast_lot_update(old_lot, settings.lot_size)
    telegram_bot.send_lot_updated(old_lot, settings.lot_size)

    return {
        "success": True,
        "old_lot_size": old_lot,
        "new_lot_size": settings.lot_size,
        "message": f"Lot size updated: {old_lot} → {settings.lot_size}. Next trades will use new size.",
    }


# ── Pairs Config ──────────────────────────────────────────────────────────────

@app.get("/api/config/pairs")
async def get_pairs():
    return {"trading_pairs": settings.trading_pairs, "pairs_list": settings.pairs_list}


@app.post("/api/config/pairs")
async def update_pairs(
    body: PairsUpdateRequest,
    db: AsyncSession = Depends(get_db),
):
    """Update active trading pairs from dashboard."""
    pairs = [p.strip().upper() for p in body.trading_pairs.split(",") if p.strip()]
    if not pairs:
        raise HTTPException(400, "At least one trading pair must be specified")
    
    clean_pairs_str = ",".join(pairs)
    old_pairs = settings.trading_pairs
    settings.trading_pairs = clean_pairs_str

    # Persist to DB config table
    result = await db.execute(
        select(AgentConfig).where(AgentConfig.key == "trading_pairs")
    )
    row = result.scalar_one_or_none()
    if row:
        row.value = clean_pairs_str
    else:
        db.add(AgentConfig(key="trading_pairs", value=clean_pairs_str))
    await db.commit()

    # Notify via WebSocket
    await ws_manager.broadcast_agent_status({
        "trading_pairs": clean_pairs_str,
        "pairs": settings.pairs_list
    })

    return {
        "success": True,
        "old_trading_pairs": old_pairs,
        "new_trading_pairs": clean_pairs_str,
        "message": f"Trading pairs updated: {old_pairs} → {clean_pairs_str}.",
    }


# ── Agent Controls ────────────────────────────────────────────────────────────

@app.post("/api/control/pause")
async def pause_agent(db: AsyncSession = Depends(get_db)):
    risk_gate.set_paused(True)
    
    # Persist to DB config table
    result = await db.execute(
        select(AgentConfig).where(AgentConfig.key == "paused")
    )
    row = result.scalar_one_or_none()
    if row:
        row.value = "true"
    else:
        db.add(AgentConfig(key="paused", value="true"))
    await db.commit()
    
    await ws_manager.broadcast_agent_status({"paused": True})
    return {"success": True, "message": "Agent paused"}


@app.post("/api/control/resume")
async def resume_agent(db: AsyncSession = Depends(get_db)):
    risk_gate.set_paused(False)
    
    # Persist to DB config table
    result = await db.execute(
        select(AgentConfig).where(AgentConfig.key == "paused")
    )
    row = result.scalar_one_or_none()
    if row:
        row.value = "false"
    else:
        db.add(AgentConfig(key="paused", value="false"))
    await db.commit()
    
    await ws_manager.broadcast_agent_status({"paused": False})
    return {"success": True, "message": "Agent resumed"}


@app.post("/api/control/risk-gate/disable")
async def disable_risk_gate(db: AsyncSession = Depends(get_db)):
    """Completely disable the risk gate blocker (allow all trades)."""
    settings.disable_risk_gate = True
    
    # Persist to DB config table
    result = await db.execute(
        select(AgentConfig).where(AgentConfig.key == "disable_risk_gate")
    )
    row = result.scalar_one_or_none()
    if row:
        row.value = "true"
    else:
        db.add(AgentConfig(key="disable_risk_gate", value="true"))
    await db.commit()
    
    await ws_manager.broadcast_agent_status({"disable_risk_gate": True})
    telegram_bot.send_error("⚠️ RISK GATE BLOCKER DISABLED (TOTAL BYPASS ACTIVE)")
    return {"success": True, "message": "Risk gate blocker disabled"}


@app.post("/api/control/risk-gate/enable")
async def enable_risk_gate(db: AsyncSession = Depends(get_db)):
    """Enable the risk gate blocker (enforce all safety rules)."""
    settings.disable_risk_gate = False
    
    # Persist to DB config table
    result = await db.execute(
        select(AgentConfig).where(AgentConfig.key == "disable_risk_gate")
    )
    row = result.scalar_one_or_none()
    if row:
        row.value = "false"
    else:
        db.add(AgentConfig(key="disable_risk_gate", value="false"))
    await db.commit()
    
    await ws_manager.broadcast_agent_status({"disable_risk_gate": False})
    telegram_bot.send_error("🛡️ RISK GATE BLOCKER ENABLED (SAFETY RULES ENFORCED)")
    return {"success": True, "message": "Risk gate blocker enabled"}


@app.post("/api/control/kill")
async def kill_all(db: AsyncSession = Depends(get_db)):
    """Emergency kill switch — close ALL open positions and pause agent."""
    risk_gate.set_paused(True)
    
    # Persist paused configuration
    result = await db.execute(
        select(AgentConfig).where(AgentConfig.key == "paused")
    )
    row = result.scalar_one_or_none()
    if row:
        row.value = "true"
    else:
        db.add(AgentConfig(key="paused", value="true"))
    await db.commit()

    closed = mt5_bridge.close_all_positions()
    await ws_manager.broadcast_agent_status({"emergency_close": True, "closed": closed, "paused": True})
    telegram_bot.send_error(f"🔴 KILL SWITCH triggered from dashboard — {closed} positions closed and agent PAUSED")
    return {"success": True, "closed": closed, "message": f"Closed {closed} positions"}


# ── Auto-Scalp Mode Controls ──────────────────────────────────────────────────

@app.get("/api/config/auto-scalp")
async def get_auto_scalp_config():
    """Get current Auto-Scalp mode configuration."""
    return {
        "auto_scalp_mode":     settings.auto_scalp_mode,
        "cycle_minutes":       settings.auto_scalp_cycle_minutes,
        "max_trades":          min(settings.auto_scalp_max_trades, 2),
        "sl_usd":              settings.auto_scalp_sl_usd,
        "tp_usd":              settings.auto_scalp_tp_usd,
        "current_lot_size":    settings.lot_size,  # Locked lot size for reference
    }


class AutoScalpConfigRequest(BaseModel):
    sl_usd: Optional[float] = None
    tp_usd: Optional[float] = None
    cycle_minutes: Optional[int] = None


@app.post("/api/control/auto-scalp/enable")
async def enable_auto_scalp(
    body: AutoScalpConfigRequest = None,
    db: AsyncSession = Depends(get_db),
):
    """Enable Auto-Scalp Mode. Optionally update SL/TP/cycle settings.
    Registers the auto-scalp scheduler job immediately (no restart required).
    """
    # Apply optional config overrides
    if body:
        if body.sl_usd is not None and body.sl_usd > 0:
            settings.auto_scalp_sl_usd = round(body.sl_usd, 2)
        if body.tp_usd is not None and body.tp_usd > 0:
            settings.auto_scalp_tp_usd = round(body.tp_usd, 2)
        if body.cycle_minutes is not None and body.cycle_minutes >= 1:
            settings.auto_scalp_cycle_minutes = body.cycle_minutes

    settings.auto_scalp_mode = True

    # Persist to DB
    for key, val in [
        ("auto_scalp_mode", "true"),
        ("auto_scalp_sl_usd", str(settings.auto_scalp_sl_usd)),
        ("auto_scalp_tp_usd", str(settings.auto_scalp_tp_usd)),
        ("auto_scalp_cycle_minutes", str(settings.auto_scalp_cycle_minutes)),
    ]:
        res = await db.execute(select(AgentConfig).where(AgentConfig.key == key))
        row = res.scalar_one_or_none()
        if row:
            row.value = val
        else:
            db.add(AgentConfig(key=key, value=val))
    await db.commit()

    await ws_manager.broadcast_agent_status({
        "auto_scalp_mode": True,
        "auto_scalp_sl": settings.auto_scalp_sl_usd,
        "auto_scalp_tp": settings.auto_scalp_tp_usd,
    })
    telegram_bot.send_error(f"🤖 AUTO-SCALP MODE ENABLED | cycle={settings.auto_scalp_cycle_minutes}min | SL=${settings.auto_scalp_sl_usd} | TP=${settings.auto_scalp_tp_usd} | lot={settings.lot_size} (locked)")

    return {
        "success": True,
        "message": f"Auto-Scalp Mode ENABLED — cycle={settings.auto_scalp_cycle_minutes}min | SL=${settings.auto_scalp_sl_usd} | TP=${settings.auto_scalp_tp_usd}",
        "note": "Dynamic hot-swap active. The agent will dynamically resume scalping on the next scheduler interval.",
        "auto_scalp_mode": True,
        "sl_usd": settings.auto_scalp_sl_usd,
        "tp_usd": settings.auto_scalp_tp_usd,
        "lot_size_locked": settings.lot_size,
    }


@app.post("/api/control/auto-scalp/disable")
async def disable_auto_scalp(db: AsyncSession = Depends(get_db)):
    """Disable Auto-Scalp Mode. Persists to DB."""
    settings.auto_scalp_mode = False

    # Persist to DB
    res = await db.execute(select(AgentConfig).where(AgentConfig.key == "auto_scalp_mode"))
    row = res.scalar_one_or_none()
    if row:
      row.value = "false"
    else:
      db.add(AgentConfig(key="auto_scalp_mode", value="false"))
    await db.commit()

    await ws_manager.broadcast_agent_status({"auto_scalp_mode": False})
    telegram_bot.send_error("⏸ AUTO-SCALP MODE DISABLED")

    return {
        "success": True,
        "message": "Auto-Scalp Mode DISABLED.",
        "note": "Dynamic hot-swap active. The agent will dynamically pause scalping immediately.",
        "auto_scalp_mode": False,
    }


# ── Internal Integration Endpoints ───────────────────────────────────────────

@app.post("/api/internal/decision")
async def log_decision(body: DecisionLogRequest, db: AsyncSession = Depends(get_db)):
    decision = LLMDecision(
        symbol=body.symbol,
        action=body.action,
        confidence=body.confidence,
        entry=body.entry,
        sl=body.sl,
        tp=body.tp,
        rr_ratio=body.rr_ratio,
        pattern=body.pattern,
        session=body.session,
        reasoning=body.reasoning,
        risk_passed=body.risk_passed,
        block_reason=body.block_reason,
        executed=body.executed,
        ticket=body.ticket,
        timestamp=datetime.now(timezone.utc),
    )
    db.add(decision)
    await db.commit()
    await ws_manager.broadcast_decision(decision.to_dict())
    return {"success": True}

@app.post("/api/internal/trade/open")
async def log_trade_open(body: TradeOpenRequest, db: AsyncSession = Depends(get_db)):
    trade = Trade(
        ticket=body.ticket,
        symbol=body.symbol,
        action=body.action,
        lot_size=body.lot_size,
        entry_price=body.entry_price,
        sl=body.sl,
        tp=body.tp,
        status="OPEN",
        pattern=body.pattern,
        confidence=body.confidence,
        reasoning=body.reasoning,
        dry_run=body.dry_run,
        open_time=datetime.now(timezone.utc),
    )
    db.add(trade)
    try:
        await db.commit()
        await ws_manager.broadcast_trade_open(trade.to_dict())
        return {"success": True}
    except Exception as exc:
        await db.rollback()
        logger.error(f"Failed to commit open trade to DB for ticket {body.ticket}: {exc}")
        return {"success": False, "error": str(exc)}

@app.post("/api/internal/trade/close")
async def log_trade_close(body: TradeCloseRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Trade).where(Trade.ticket == body.ticket))
    trade = result.scalar_one_or_none()
    if not trade:
        logger.warning(f"Trade close request received for unknown ticket {body.ticket}. Creating placeholder closed trade.")
        trade = Trade(
            ticket=body.ticket,
            symbol="UNKNOWN",
            action="BUY",
            lot_size=0.01,
            entry_price=body.close_price - (body.pnl / 1000.0),
            sl=0.0,
            tp=0.0,
            status="CLOSED",
            pnl=body.pnl,
            close_price=body.close_price,
            close_time=datetime.now(timezone.utc),
            outcome=body.outcome,
            dry_run=settings.dry_run,
        )
        db.add(trade)
    else:
        trade.status = "CLOSED"
        trade.close_price = body.close_price
        trade.close_time = datetime.now(timezone.utc)
        trade.pnl = body.pnl
        trade.outcome = body.outcome
    
    await db.commit()
    await ws_manager.broadcast_trade_close(trade.to_dict())
    return {"success": True}


# ── WebSocket ─────────────────────────────────────────────────────────────────

@app.websocket("/ws/live")
async def websocket_endpoint(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        # Send initial status on connect
        in_session, session_name = risk_gate.check_session()
        await ws.send_text(
            __import__("json").dumps({
                "type": "CONNECTED",
                "data": {
                    "dry_run":   settings.dry_run,
                    "paused":    risk_gate.is_paused,
                    "lot_size":  settings.lot_size,
                    "session":   session_name,
                    "model":     settings.ollama_model,
                }
            })
        )
        while True:
            # Keep connection alive — client can send pings
            data = await ws.receive_text()
            if data == "ping":
                await ws.send_text('{"type":"pong"}')
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)


# ── Serve React Frontend ───────────────────────────────────────────────────────

frontend_dist = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")
if os.path.exists(frontend_dist):
    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_dist, "assets")), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        index_path = os.path.join(frontend_dist, "index.html")
        if os.path.exists(index_path):
            return FileResponse(index_path)
        return {"detail": "Frontend not built. Run: cd dashboard/frontend && npm run build"}
