import asyncio
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Tuple
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import desc

from app.core.database import get_db
from app.models.price_candle import PriceCandle
from app.schemas.price_candle import PriceCandleResponse, TechnicalIndicatorsResponse
from app.services.technical_calc import TechnicalCalculator
from app.services.zone_lock_service import ZoneLockService
from app.providers import get_data_provider

router = APIRouter()


def _anchor_live_spot(candles_list: List[Dict[str, Any]], curr_p: float) -> List[Dict[str, Any]]:
    if candles_list and curr_p > 500.0:
        last_c = dict(candles_list[-1])
        last_c["close"] = curr_p
        last_c["high"] = max(float(last_c["high"]), curr_p)
        last_c["low"] = min(float(last_c["low"]), curr_p)
        return list(candles_list[:-1]) + [last_c]
    return candles_list


def _fallback_db_candles(db: Session, symbol: str, tf: str, count: int) -> List[Dict[str, Any]]:
    db_rows = (
        db.query(PriceCandle)
        .filter(PriceCandle.symbol == symbol, PriceCandle.timeframe == tf)
        .order_by(desc(PriceCandle.timestamp))
        .limit(count)
        .all()
    )
    if db_rows:
        newest_ts = db_rows[0].timestamp
        if newest_ts.tzinfo is None:
            newest_ts = newest_ts.replace(tzinfo=timezone.utc)
        if (datetime.now(timezone.utc) - newest_ts).total_seconds() > 48 * 3600:
            db_rows = []
    return [
        {
            "id": c.id,
            "symbol": c.symbol,
            "timeframe": c.timeframe,
            "timestamp": c.timestamp,
            "open": float(c.open),
            "high": float(c.high),
            "low": float(c.low),
            "close": float(c.close),
            "volume": float(c.volume or 0.0),
        }
        for c in reversed(db_rows)
    ]


async def _load_live_or_db_candles(
    db: Session,
    symbol: str,
    tf: str,
    count: int,
) -> List[Dict[str, Any]]:
    """
    Loads candles directly from the fast in-memory-cached LiveDataProvider (Yahoo/TwelveData)
    concurrently with live spot price (TradingView FOREX.com) and falls back to a single
    bounded DB query only if the external feed is unavailable. Avoids N+1 per-candle SQL
    writes inside GET endpoints so remote Neon PostgreSQL never bottlenecks serverless requests.
    """
    provider = get_data_provider()
    raw_res, price_res = await asyncio.gather(
        asyncio.wait_for(provider.get_price_candles(symbol=symbol, timeframe=tf, count=count), timeout=11.0),
        asyncio.wait_for(provider.get_latest_price(symbol), timeout=4.0),
        return_exceptions=True,
    )

    curr_p = 0.0
    if isinstance(price_res, dict):
        try:
            curr_p = float(price_res.get("current_price") or 0.0)
        except Exception:
            curr_p = 0.0

    if isinstance(raw_res, list) and len(raw_res) >= min(10, count):
        candles_list = [dict(c) for c in sorted(raw_res, key=lambda c: c["timestamp"])]
    else:
        candles_list = _fallback_db_candles(db, symbol, tf, count)

    return _anchor_live_spot(candles_list, curr_p)


async def _load_tf_with_mtf_context(
    db: Session,
    symbol: str,
    tf: str,
) -> Tuple[List[Dict[str, Any]], Optional[str], Optional[List[Dict[str, Any]]]]:
    """
    Concurrently fetches primary `tf` candles + live spot + auxiliary MTF context
    (`htf_trend` and `M15` execution candles for higher timeframes) in one parallel gather.
    """
    provider = get_data_provider()
    aux_specs: List[Tuple[str, int]] = []
    if tf == "5m":
        aux_specs = [("15m", 80), ("1h", 80)]
    elif tf == "15m":
        aux_specs = [("1h", 80)]
    elif tf in ("30m", "1h", "4h"):
        aux_specs = [("15m", 180)]

    tasks = [
        asyncio.wait_for(provider.get_price_candles(symbol=symbol, timeframe=tf, count=220), timeout=11.0),
        asyncio.wait_for(provider.get_latest_price(symbol), timeout=4.0),
    ] + [
        asyncio.wait_for(provider.get_price_candles(symbol=symbol, timeframe=atf, count=acnt), timeout=6.0)
        for atf, acnt in aux_specs
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    raw_main, price_res = results[0], results[1]
    curr_p = 0.0
    if isinstance(price_res, dict):
        try:
            curr_p = float(price_res.get("current_price") or 0.0)
        except Exception:
            curr_p = 0.0

    if isinstance(raw_main, list) and len(raw_main) >= 10:
        candles_list = [dict(c) for c in sorted(raw_main, key=lambda c: c["timestamp"])]
    else:
        candles_list = _fallback_db_candles(db, symbol, tf, 220)
    candles_list = _anchor_live_spot(candles_list, curr_p)

    aux_map: Dict[str, List[Dict[str, Any]]] = {}
    for (atf, acnt), ares in zip(aux_specs, results[2:]):
        if isinstance(ares, list) and len(ares) >= 20:
            ac = [dict(c) for c in sorted(ares, key=lambda c: c["timestamp"])]
        else:
            ac = _fallback_db_candles(db, symbol, atf, acnt)
        aux_map[atf] = _anchor_live_spot(ac, curr_p)

    htf_trend: Optional[str] = None
    exec_candles: Optional[List[Dict[str, Any]]] = None
    if tf == "5m":
        m15_list = aux_map.get("15m") or []
        h1_list = aux_map.get("1h") or []
        m15_tr = str(TechnicalCalculator.calculate_indicators(m15_list)["trend_direction"]).upper() if len(m15_list) >= 20 else "SIDEWAYS"
        h1_tr = str(TechnicalCalculator.calculate_indicators(h1_list)["trend_direction"]).upper() if len(h1_list) >= 20 else "SIDEWAYS"
        htf_trend = m15_tr if (m15_tr == h1_tr and m15_tr in ("BULLISH", "BEARISH")) else "SIDEWAYS"
    elif tf == "15m":
        h1_list = aux_map.get("1h") or []
        if len(h1_list) >= 20:
            htf_trend = str(TechnicalCalculator.calculate_indicators(h1_list)["trend_direction"]).upper()
    elif tf in ("30m", "1h", "4h"):
        m15_list = aux_map.get("15m") or []
        if len(m15_list) >= 20:
            exec_candles = m15_list

    return candles_list, htf_trend, exec_candles


@router.get("/candles/{symbol}", response_model=List[PriceCandleResponse])
async def get_candlestick_chart_data(
    symbol: str = "XAUUSD",
    timeframe: str = Query("1h", description="Timeframe: 5m, 15m, 1h, 4h, 1d"),
    limit: int = Query(100, ge=10, le=500),
    db: Session = Depends(get_db),
):
    """
    Get OHLCV candlestick records for charting on mobile.
    Sorted chronologically (ascending timestamp).
    """
    symbol = symbol.upper()
    tf = timeframe.lower()

    candles_list = await _load_live_or_db_candles(db, symbol, tf, limit)
    if not candles_list:
        raise HTTPException(
            status_code=404,
            detail=f"No candlestick data available for symbol '{symbol}' on timeframe '{timeframe}'",
        )

    return [
        PriceCandleResponse(
            id=int(c.get("id") or (i + 1)),
            symbol=symbol,
            timeframe=tf,
            timestamp=c["timestamp"],
            open=float(c["open"]),
            high=float(c["high"]),
            low=float(c["low"]),
            close=float(c["close"]),
            volume=float(c.get("volume") or 0.0),
        )
        for i, c in enumerate(candles_list[-limit:])
    ]


@router.get("/live-price/{symbol}")
async def get_live_price_tick(symbol: str = "XAUUSD"):
    """
    High-frequency real-time price tick endpoint for dynamic candle updating.
    """
    provider = get_data_provider()
    return await provider.get_latest_price(symbol=symbol.upper())


@router.get("/indicators/{symbol}", response_model=TechnicalIndicatorsResponse)
async def get_technical_indicators(
    symbol: str = "XAUUSD",
    timeframe: str = Query("1h", description="Timeframe: 5m, 15m, 1h, 4h, 1d"),
    db: Session = Depends(get_db),
):
    """
    Get calculated technical indicators:
    - RSI (14) & Overbought/Oversold condition
    - Moving averages: SMA 20, 50, 200 and EMA 9, 21
    - Automatically detected Support and Resistance levels
    - Trend direction (BULLISH, BEARISH, SIDEWAYS)
    """
    symbol = symbol.upper()
    tf = timeframe.lower()

    candles_list, htf_trend, exec_candles = await _load_tf_with_mtf_context(db, symbol, tf)
    if not candles_list or len(candles_list) < 20:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient candle history for '{symbol}' to calculate technical indicators.",
        )

    calc_res = TechnicalCalculator.calculate_indicators(candles_list, htf_trend=htf_trend)
    sync_htf_trend = htf_trend if htf_trend is not None else (
        str(calc_res.get("trend_direction") or "").upper() if tf in ("30m", "1h", "4h") else None
    )
    try:
        locked_zones = ZoneLockService.sync_and_get_zones(
            db=db,
            symbol=symbol,
            timeframe=tf,
            candles=candles_list,
            curr_price=float(calc_res["latest_price"]),
            fresh_analyzed_zones=calc_res.get("analyzed_zones") or [],
            htf_trend=sync_htf_trend,
            exec_candles=exec_candles,
        )
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        locked_zones = calc_res.get("analyzed_zones") or []

    return TechnicalIndicatorsResponse(
        symbol=symbol,
        timeframe=timeframe,
        latest_price=calc_res["latest_price"],
        rsi_14=calc_res.get("rsi_14"),
        rsi_condition=calc_res.get("rsi_condition"),
        sma_20=calc_res.get("sma_20"),
        sma_50=calc_res.get("sma_50"),
        sma_200=calc_res.get("sma_200"),
        ema_9=calc_res.get("ema_9"),
        ema_21=calc_res.get("ema_21"),
        trend_direction=calc_res["trend_direction"],
        support_levels=calc_res["support_levels"],
        resistance_levels=calc_res["resistance_levels"],
        summary=calc_res["summary"],
        smc_structure=calc_res.get("smc_structure"),
        order_blocks=calc_res.get("order_blocks"),
        fair_value_gaps=calc_res.get("fair_value_gaps"),
        liquidity=calc_res.get("liquidity"),
        premium_discount_ote=calc_res.get("premium_discount_ote"),
        mmxm=calc_res.get("mmxm"),
        macd_vwap_div=calc_res.get("macd_vwap_div"),
        structural_demand_zones=calc_res.get("structural_demand_zones") or [],
        structural_supply_zones=calc_res.get("structural_supply_zones") or [],
        pivot_points=calc_res.get("pivot_points"),
        bollinger_bands=calc_res.get("bollinger_bands"),
        stochastic=calc_res.get("stochastic"),
        chart_pattern=calc_res.get("chart_pattern"),
        analyzed_zones=locked_zones,
    )
