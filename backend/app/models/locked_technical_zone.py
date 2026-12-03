from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Text
from app.core.database import Base


class LockedTechnicalZone(Base):
    """
    Persistent PATEN technical zone & setup tracker per (symbol, timeframe).

    Every analyzed technical zone is immutably locked (Entry, Zone Low/High, SL, TP1, TP2)
    until it hits SL_HIT, completes TP2_HIT, or exits at BEP after TP1. While RUNNING,
    it continuously tracks live floating pips and peak favorable pips (MFE).
    """

    __tablename__ = "locked_technical_zones"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(20), index=True, nullable=False, default="XAUUSD")
    timeframe = Column(String(10), index=True, nullable=False, default="15m")

    action = Column(String(10), nullable=False)  # BUY | SELL
    execution_type = Column(String(16), nullable=False, default="LIMIT")  # LIMIT | INSTANT
    zone_role = Column(String(20), nullable=False, default="SIAP LIMIT")  # ENTRY NOW | SIAP LIMIT | PANTAU
    # Lifecycle status: PENDING_LIMIT | PANTAU | RUNNING | RUNNING_TP1_HIT | TP2_HIT | BEP_EXIT | SL_HIT
    status = Column(String(24), nullable=False, default="PENDING_LIMIT", index=True)
    is_active = Column(Boolean, nullable=False, default=True, index=True)

    price = Column(Float, nullable=False)
    zone_low = Column(Float, nullable=False)
    zone_high = Column(Float, nullable=False)
    entry_price = Column(Float, nullable=False)
    stop_loss = Column(Float, nullable=False)
    take_profit_1 = Column(Float, nullable=False)
    take_profit_2 = Column(Float, nullable=False)

    risk_pips = Column(Float, nullable=False, default=40.0)
    reward_tp1_pips = Column(Float, nullable=False, default=55.0)
    reward_tp2_pips = Column(Float, nullable=False, default=110.0)
    rrr = Column(String(24), nullable=False, default="1 : 2.8")
    score = Column(Integer, nullable=False, default=78)

    methods_json = Column(Text, nullable=False, default="[]")
    confirmations_json = Column(Text, nullable=False, default="[]")
    technical_analysis = Column(Text, nullable=False, default="")
    start_ts = Column(Integer, nullable=True)

    floating_pips = Column(Float, nullable=False, default=0.0)
    max_favorable_pips = Column(Float, nullable=False, default=0.0)
    max_adverse_pips = Column(Float, nullable=False, default=0.0)
    realized_pips = Column(Float, nullable=False, default=0.0)

    locked_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    filled_at = Column(DateTime, nullable=True)
    tp1_hit_at = Column(DateTime, nullable=True)
    closed_at = Column(DateTime, nullable=True)
