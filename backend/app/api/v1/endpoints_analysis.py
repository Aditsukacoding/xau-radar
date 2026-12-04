import asyncio
import json
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.core.database import get_db
from app.models.analysis_report import AnalysisReport
from app.schemas.analysis_report import AnalysisReportResponse, KeyLevels, TradeSetup
from app.services.analysis_service import AnalysisService
from app.services.ingestion_service import IngestionService
from app.services.tradingview_calendar_service import TradingViewCalendarService
from app.services.signal_history_service import SignalHistoryService
from app.services.macro_intelligence import MacroIntelligenceService
from app.services.technical_calc import TechnicalCalculator
from app.services.zone_lock_service import ZoneLockService
from app.providers import get_data_provider

router = APIRouter()


def _format_report_response(report: AnalysisReport) -> AnalysisReportResponse:
    key_levels_raw = json.loads(report.key_levels_json) if report.key_levels_json else {}
    risk_factors_raw = json.loads(report.risk_factors_json) if report.risk_factors_json else []
    sources_raw = json.loads(report.sources_json) if report.sources_json else []
    trade_setup_raw = json.loads(report.trade_setup_json) if getattr(report, 'trade_setup_json', None) else None
    trade_setup_obj = TradeSetup(**trade_setup_raw) if trade_setup_raw else None

    return AnalysisReportResponse(
        id=report.id,
        symbol=report.symbol,
        timeframe=report.timeframe,
        bias=report.bias,
        confidence_score=report.confidence_score,
        summary=report.summary,
        fundamental_notes=report.fundamental_notes,
        geopolitical_notes=report.geopolitical_notes,
        technical_notes=report.technical_notes,
        key_levels=KeyLevels(
            support=key_levels_raw.get("support", []),
            resistance=key_levels_raw.get("resistance", []),
        ),
        trade_setup=trade_setup_obj,
        risk_factors=risk_factors_raw,
        sources=sources_raw,
        disclaimer=report.disclaimer,
        created_at=report.created_at,
    )


@router.get("/latest/{symbol}", response_model=AnalysisReportResponse)
async def get_latest_analysis_report(symbol: str = "XAUUSD", db: Session = Depends(get_db)):
    """
    Get the active locked setup & market bias report for an instrument (strictly locked until SL/TP).
    """
    symbol = symbol.upper()
    report = await AnalysisService.get_or_generate_analysis(db, symbol=symbol, force_refresh=False)
    return _format_report_response(report)


@router.post("/generate/{symbol}", response_model=AnalysisReportResponse)
async def trigger_fresh_analysis(
    symbol: str = "XAUUSD",
    force: bool = Query(False, description="Set true only to manually override a locked setup"),
    db: Session = Depends(get_db),
):
    """
    Checks live SL/TP progression on the locked setup. Only generates a brand-new setup if
    the locked setup has hit SL/TP/Expired, or if force=true is explicitly requested.
    """
    symbol = symbol.upper()
    report = await AnalysisService.get_or_generate_analysis(db, symbol=symbol, force_refresh=force)
    return _format_report_response(report)


@router.api_route("/autonomous-tick", methods=["GET", "POST"])
@router.api_route("/autonomous-tick/{symbol}", methods=["GET", "POST"])
async def autonomous_signal_tick(symbol: str = "XAUUSD", db: Session = Depends(get_db)):
    """
    Headless 24/7 autonomous signal tick (called by cloud cron / scheduler even when nobody opens the web):
    1. Refreshes stale news & released TradingView calendar actuals.
    2. Verifies open signal SL/TP/Expired status against live spot & M15 candles.
    3. Automatically generates & records the next strict 30–50p signal if idle/closed/out-of-spec.
    """
    sym = symbol.upper()
    news_ingested = 0
    calendar_synced = 0

    try:
        news_ingested = await asyncio.wait_for(
            IngestionService.auto_refresh_if_stale(db, symbol=sym, max_age_seconds=300),
            timeout=5.0,
        ) or 0
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass

    try:
        calendar_synced = await asyncio.wait_for(
            TradingViewCalendarService.sync_actuals_to_db(db),
            timeout=4.0,
        ) or 0
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass

    provider = get_data_provider()
    curr_price = 0.0
    try:
        snap = await asyncio.wait_for(provider.get_latest_price(sym, force_refresh=True), timeout=4.0)
        curr_price = float(snap.get("current_price") or 0.0)
    except Exception:
        curr_price = 0.0

    try:
        await SignalHistoryService.evaluate_open_signals(db, sym, curr_price=curr_price, force=True)
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass

    report = await AnalysisService.get_or_generate_analysis(db, symbol=sym, force_refresh=False)
    try:
        setup = json.loads(report.trade_setup_json or "{}")
    except Exception:
        setup = {}

    zones_synced = 0
    try:
        m15_raw, h1_raw = await asyncio.gather(
            asyncio.wait_for(provider.get_price_candles(symbol=sym, timeframe="15m", count=220), timeout=5.0),
            asyncio.wait_for(provider.get_price_candles(symbol=sym, timeframe="1h", count=220), timeout=5.0),
            return_exceptions=True,
        )

        def _prep(raw_c):
            if isinstance(raw_c, list) and len(raw_c) >= 20:
                cs = [dict(c) for c in sorted(raw_c, key=lambda c: c["timestamp"])]
                if curr_price > 500.0:
                    last_c = dict(cs[-1])
                    last_c["close"] = curr_price
                    last_c["high"] = max(float(last_c["high"]), curr_price)
                    last_c["low"] = min(float(last_c["low"]), curr_price)
                    cs[-1] = last_c
                return cs
            return []

        m15_candles = _prep(m15_raw)
        h1_candles = _prep(h1_raw)
        h1_calc = TechnicalCalculator.calculate_indicators(h1_candles) if len(h1_candles) >= 20 else {}
        h1_trend = str(h1_calc.get("trend_direction") or "").upper() if h1_calc else None

        if len(m15_candles) >= 20:
            m15_calc = TechnicalCalculator.calculate_indicators(m15_candles, htf_trend=h1_trend)
            res_m15 = ZoneLockService.sync_and_get_zones(
                db=db,
                symbol=sym,
                timeframe="15m",
                candles=m15_candles,
                curr_price=float(m15_calc["latest_price"]),
                fresh_analyzed_zones=m15_calc.get("analyzed_zones") or [],
                htf_trend=h1_trend,
            )
            zones_synced += len(res_m15)

        if len(h1_candles) >= 20:
            res_h1 = ZoneLockService.sync_and_get_zones(
                db=db,
                symbol=sym,
                timeframe="1h",
                candles=h1_candles,
                curr_price=float(h1_calc["latest_price"]),
                fresh_analyzed_zones=h1_calc.get("analyzed_zones") or [],
                htf_trend=h1_trend,
                exec_candles=m15_candles if len(m15_candles) >= 20 else None,
            )
            zones_synced += len(res_h1)
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass

    return {
        "status": "ok",
        "symbol": sym,
        "timestamp_wib": MacroIntelligenceService.format_wib_id(datetime.now(timezone.utc), with_day=True, with_year=True),
        "current_price": round(curr_price, 2),
        "report_id": report.id,
        "action": setup.get("action"),
        "execution_type": setup.get("execution_type"),
        "setup_status": setup.get("status"),
        "entry_price": setup.get("entry_price"),
        "stop_loss": setup.get("stop_loss"),
        "risk_pips": setup.get("risk_pips"),
        "take_profit_1": setup.get("take_profit_1"),
        "zones_synced": zones_synced,
        "news_ingested": news_ingested,
        "calendar_synced": calendar_synced,
    }
