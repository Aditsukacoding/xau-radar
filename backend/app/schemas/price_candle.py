from pydantic import BaseModel, ConfigDict, field_serializer
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any


class PriceCandleBase(BaseModel):
    symbol: str = "XAUUSD"
    timeframe: str = "1h"
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0


class PriceCandleCreate(PriceCandleBase):
    pass


class PriceCandleResponse(PriceCandleBase):
    id: int

    @field_serializer("timestamp")
    def serialize_timestamp_utc(self, dt: datetime) -> str:
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()

    model_config = ConfigDict(from_attributes=True)


class TechnicalIndicatorsResponse(BaseModel):
    symbol: str
    timeframe: str
    latest_price: float
    rsi_14: Optional[float] = None
    rsi_condition: Optional[str] = None  # OVERBOUGHT, OVERSOLD, NEUTRAL
    sma_20: Optional[float] = None
    sma_50: Optional[float] = None
    sma_200: Optional[float] = None
    ema_9: Optional[float] = None
    ema_21: Optional[float] = None
    trend_direction: str  # BULLISH, BEARISH, SIDEWAYS
    support_levels: List[float] = []
    resistance_levels: List[float] = []
    summary: str
    smc_structure: Optional[Dict[str, Any]] = None
    order_blocks: Optional[Dict[str, Any]] = None
    fair_value_gaps: Optional[Dict[str, Any]] = None
    liquidity: Optional[Dict[str, Any]] = None
    premium_discount_ote: Optional[Dict[str, Any]] = None
    mmxm: Optional[Dict[str, Any]] = None
    macd_vwap_div: Optional[Dict[str, Any]] = None
    structural_demand_zones: List[Dict[str, Any]] = []
    structural_supply_zones: List[Dict[str, Any]] = []
    pivot_points: Optional[Dict[str, Any]] = None
    bollinger_bands: Optional[Dict[str, Any]] = None
    stochastic: Optional[Dict[str, Any]] = None
    chart_pattern: Optional[Dict[str, Any]] = None
    analyzed_zones: List[Dict[str, Any]] = []
