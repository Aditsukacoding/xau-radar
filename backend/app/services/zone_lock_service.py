"""
Persistent PATEN Locked Technical Zone & Live Running Pips Service.

Locks each validated multi-technical zone per (symbol, timeframe) in DB so Entry, Zone Bounds,
SL (30-50p MM cap), TP1, and TP2 stay 100% immutable across reloads.
A locked zone ONLY retires/swaps when it hits SL_HIT, completes TP2_HIT, or closes at BEP
after TP1. While RUNNING, live floating pips & MFE update continuously.
"""

import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.models.locked_technical_zone import LockedTechnicalZone
from app.services.macro_intelligence import MacroIntelligenceService

logger = logging.getLogger(__name__)

MAX_PER_SIDE = 3
MAX_TOTAL_ZONES = 6
DUPLICATE_BAND_USD = 3.50
SL_COOLDOWN_BAND_USD = 2.00
SL_COOLDOWN_MINUTES = 60
FILL_SPREAD_USD = 0.0


def _to_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _norm_candle_ts(raw: Any) -> Optional[datetime]:
    if isinstance(raw, datetime):
        return _to_utc(raw)
    if isinstance(raw, (int, float)):
        try:
            return datetime.fromtimestamp(float(raw), tz=timezone.utc)
        except Exception:
            return None
    if isinstance(raw, str):
        try:
            return _to_utc(datetime.fromisoformat(raw.replace("Z", "+00:00")))
        except Exception:
            return None
    return None


def _parse_bars(candles: List[Dict[str, Any]]) -> List[Tuple[datetime, float, float, float, float]]:
    bars: List[Tuple[datetime, float, float, float, float]] = []
    for c in candles or []:
        ts = _norm_candle_ts(c.get("timestamp"))
        if ts is None:
            continue
        bars.append((
            ts,
            float(c["open"]),
            float(c["high"]),
            float(c["low"]),
            float(c["close"]),
        ))
    bars.sort(key=lambda x: x[0])
    return bars


class ZoneLockService:
    """Manages immutable PATEN locked technical zones and live running pip progression."""

    _table_ensured: bool = False

    @classmethod
    def _ensure_table(cls, db: Session) -> None:
        if cls._table_ensured:
            return
        try:
            bind = db.get_bind()
            if bind is not None:
                LockedTechnicalZone.__table__.create(bind=bind, checkfirst=True)
            cls._table_ensured = True
        except Exception as err:
            logger.debug(f"[ZoneLockService] Table ensure note: {err}")

    @staticmethod
    def _evaluate_zone_lifecycle(
        row: LockedTechnicalZone,
        bars: List[Tuple[datetime, float, float, float, float]],
        curr_price: float,
        now_dt: datetime,
    ) -> bool:
        """
        Evaluates a single active LockedTechnicalZone chronologically against candles strictly
        after its lock/fill timestamp plus live spot price.
        Returns True if a significant DB-worthy state change occurred (requiring commit).
        """
        dirty = False
        is_buy = str(row.action or "BUY").upper() == "BUY"
        entry_p = float(row.entry_price or 0.0)
        sl = float(row.stop_loss or 0.0)
        tp1 = float(row.take_profit_1 or 0.0)
        tp2 = float(row.take_profit_2 or 0.0)
        risk_p = float(row.risk_pips or round(abs(entry_p - sl) * 10.0, 1))
        r1_p = float(row.reward_tp1_pips or round(abs(tp1 - entry_p) * 10.0, 1))
        r2_p = float(row.reward_tp2_pips or round(abs(tp2 - entry_p) * 10.0, 1))

        # Guard against legacy/corrupted MM bounds
        if entry_p <= 0 or sl <= 0 or risk_p < 29.5 or risk_p > 50.5:
            row.status = "SL_HIT"
            row.is_active = False
            row.closed_at = now_dt
            return True

        # Self-heal legacy pre-fix bugs:
        # 1. Watch-only PANTAU zones must NEVER become RUNNING
        if str(row.zone_role or "").upper() == "PANTAU" and row.status in ("RUNNING", "RUNNING_TP1_HIT"):
            row.status = "PANTAU"
            row.filled_at = None
            row.tp1_hit_at = None
            row.floating_pips = 0.0
            row.max_favorable_pips = 0.0
            row.max_adverse_pips = 0.0
            dirty = True

        # 2. Outside-box INSTANT glitches (triggered outside [zone_low, zone_high]) retire cleanly
        if (
            str(row.execution_type or "").upper() == "INSTANT"
            and row.status in ("RUNNING", "RUNNING_TP1_HIT")
            and (entry_p < float(row.zone_low or entry_p) - 0.05 or entry_p > float(row.zone_high or entry_p) + 0.05)
        ):
            row.status = "INVALIDATED"
            row.is_active = False
            row.filled_at = None
            row.tp1_hit_at = None
            row.floating_pips = 0.0
            row.realized_pips = 0.0
            row.closed_at = now_dt
            return True

        locked_utc = _to_utc(row.locked_at) or now_dt
        filled_utc = _to_utc(row.filled_at)
        tp1_utc = _to_utc(row.tp1_hit_at)
        prev_mfe = float(row.max_favorable_pips or 0.0)

        # Phase 0: PANTAU is watch-only (NEVER auto-fills into RUNNING); retire only if SL structure breaks
        if row.status == "PANTAU":
            for ts, _, h, l, _ in bars:
                if ts <= locked_utc:
                    continue
                if (l <= sl) if is_buy else (h >= sl):
                    row.status = "INVALIDATED"
                    row.is_active = False
                    row.filled_at = None
                    row.realized_pips = 0.0
                    row.floating_pips = 0.0
                    row.closed_at = ts
                    return True
            if curr_price > 500.0 and ((curr_price <= sl) if is_buy else (curr_price >= sl)):
                row.status = "INVALIDATED"
                row.is_active = False
                row.filled_at = None
                row.realized_pips = 0.0
                row.floating_pips = 0.0
                row.closed_at = now_dt
                return True
            return dirty

        # Phase 1: PENDING_LIMIT -> watch for EXACT touch fill or pre-fill SL invalidation
        if row.status == "PENDING_LIMIT":
            for ts, _, h, l, _ in bars:
                if ts <= locked_utc:
                    continue
                touched_sl = (l <= sl) if is_buy else (h >= sl)
                touched_entry = (l <= entry_p + FILL_SPREAD_USD) if is_buy else (h >= entry_p - FILL_SPREAD_USD)
                if touched_sl:
                    row.status = "SL_HIT"
                    row.is_active = False
                    if touched_entry and row.filled_at is None:
                        row.filled_at = ts
                        row.realized_pips = round(-abs(risk_p), 1)
                        row.floating_pips = round(-abs(risk_p), 1)
                        row.max_adverse_pips = max(float(row.max_adverse_pips or 0.0), round(abs(risk_p), 1))
                    else:
                        row.realized_pips = 0.0
                        row.floating_pips = 0.0
                    row.closed_at = ts
                    return True
                if touched_entry:
                    row.status = "RUNNING"
                    row.filled_at = ts
                    filled_utc = ts
                    dirty = True
                    break

            # Live spot check if still pending after historical bars
            if row.status == "PENDING_LIMIT" and curr_price > 500.0:
                spot_sl = (curr_price <= sl) if is_buy else (curr_price >= sl)
                spot_entry = (
                    (curr_price <= entry_p + FILL_SPREAD_USD)
                    if is_buy
                    else (curr_price >= entry_p - FILL_SPREAD_USD)
                )
                if spot_sl:
                    row.status = "SL_HIT"
                    row.is_active = False
                    row.closed_at = now_dt
                    if spot_entry and row.filled_at is None:
                        row.filled_at = now_dt
                        row.realized_pips = round(-abs(risk_p), 1)
                        row.floating_pips = round(-abs(risk_p), 1)
                        row.max_adverse_pips = max(float(row.max_adverse_pips or 0.0), round(abs(risk_p), 1))
                    else:
                        row.realized_pips = 0.0
                        row.floating_pips = 0.0
                    return True
                if spot_entry:
                    row.status = "RUNNING"
                    row.filled_at = now_dt
                    filled_utc = now_dt
                    dirty = True

        # Phase 2: RUNNING -> track MFE/MAE, SL_HIT, TP1 -> RUNNING_TP1_HIT, or TP2_HIT
        if row.status == "RUNNING":
            ref_fill = filled_utc or locked_utc
            for ts, _, h, l, _ in bars:
                if ts <= ref_fill:
                    continue
                fav = max(0.0, ((h - entry_p) if is_buy else (entry_p - l)) * 10.0)
                adv = max(0.0, ((entry_p - l) if is_buy else (h - entry_p)) * 10.0)
                row.max_favorable_pips = max(float(row.max_favorable_pips or 0.0), round(fav, 1))
                row.max_adverse_pips = max(float(row.max_adverse_pips or 0.0), round(adv, 1))

                sl_hit = (l <= sl) if is_buy else (h >= sl)
                tp1_hit = (h >= tp1) if (is_buy and tp1 > 0) else ((l <= tp1) if (not is_buy and tp1 > 0) else False)
                tp2_hit = (h >= tp2) if (is_buy and tp2 > 0) else ((l <= tp2) if (not is_buy and tp2 > 0) else False)

                # Conservative SL-first tie-breaker
                if sl_hit:
                    row.status = "SL_HIT"
                    row.is_active = False
                    row.closed_at = ts
                    row.realized_pips = round(-abs(risk_p), 1)
                    row.floating_pips = round(-abs(risk_p), 1)
                    return True
                if tp2_hit:
                    row.status = "TP2_HIT"
                    row.is_active = False
                    row.tp1_hit_at = row.tp1_hit_at or ts
                    row.closed_at = ts
                    row.realized_pips = round(abs(r2_p), 1)
                    row.floating_pips = round(abs(r2_p), 1)
                    return True
                if tp1_hit:
                    row.status = "RUNNING_TP1_HIT"
                    row.tp1_hit_at = ts
                    tp1_utc = ts
                    dirty = True
                    break

            if row.status == "RUNNING" and curr_price > 500.0:
                if (is_buy and curr_price <= sl) or ((not is_buy) and curr_price >= sl):
                    row.status = "SL_HIT"
                    row.is_active = False
                    row.closed_at = now_dt
                    row.realized_pips = round(-abs(risk_p), 1)
                    row.floating_pips = round(-abs(risk_p), 1)
                    row.max_adverse_pips = max(float(row.max_adverse_pips or 0.0), round(abs(risk_p), 1))
                    return True
                if tp2 > 0 and ((is_buy and curr_price >= tp2) or ((not is_buy) and curr_price <= tp2)):
                    row.status = "TP2_HIT"
                    row.is_active = False
                    row.tp1_hit_at = row.tp1_hit_at or now_dt
                    row.closed_at = now_dt
                    row.realized_pips = round(abs(r2_p), 1)
                    row.floating_pips = round(abs(r2_p), 1)
                    row.max_favorable_pips = max(float(row.max_favorable_pips or 0.0), round(abs(r2_p), 1))
                    return True
                if tp1 > 0 and ((is_buy and curr_price >= tp1) or ((not is_buy) and curr_price <= tp1)):
                    row.status = "RUNNING_TP1_HIT"
                    row.tp1_hit_at = now_dt
                    tp1_utc = now_dt
                    dirty = True

        # Phase 3: RUNNING_TP1_HIT (SL shifted to BEP = entry_p) -> watch for TP2_HIT or BEP_EXIT
        if row.status == "RUNNING_TP1_HIT":
            ref_tp1 = tp1_utc or filled_utc or locked_utc
            for ts, _, h, l, _ in bars:
                if ts <= ref_tp1:
                    continue
                fav = max(0.0, ((h - entry_p) if is_buy else (entry_p - l)) * 10.0)
                row.max_favorable_pips = max(float(row.max_favorable_pips or 0.0), round(fav, 1))

                bep_hit = (l <= entry_p) if is_buy else (h >= entry_p)
                tp2_hit = (h >= tp2) if (is_buy and tp2 > 0) else ((l <= tp2) if (not is_buy and tp2 > 0) else False)

                # Conservative BEP-first tie-breaker
                if bep_hit:
                    row.status = "BEP_EXIT"
                    row.is_active = False
                    row.closed_at = ts
                    row.realized_pips = round(0.40 * abs(r1_p), 1)
                    row.floating_pips = 0.0
                    return True
                if tp2_hit:
                    row.status = "TP2_HIT"
                    row.is_active = False
                    row.closed_at = ts
                    row.realized_pips = round(abs(r2_p), 1)
                    row.floating_pips = round(abs(r2_p), 1)
                    return True

            if row.status == "RUNNING_TP1_HIT" and curr_price > 500.0:
                if (is_buy and curr_price <= entry_p) or ((not is_buy) and curr_price >= entry_p):
                    row.status = "BEP_EXIT"
                    row.is_active = False
                    row.closed_at = now_dt
                    row.realized_pips = round(0.40 * abs(r1_p), 1)
                    row.floating_pips = 0.0
                    return True
                if tp2 > 0 and ((is_buy and curr_price >= tp2) or ((not is_buy) and curr_price <= tp2)):
                    row.status = "TP2_HIT"
                    row.is_active = False
                    row.closed_at = now_dt
                    row.realized_pips = round(abs(r2_p), 1)
                    row.floating_pips = round(abs(r2_p), 1)
                    row.max_favorable_pips = max(float(row.max_favorable_pips or 0.0), round(abs(r2_p), 1))
                    return True

        # Update live floating pips & MFE in memory for still-running zones
        if row.is_active and row.status in ("RUNNING", "RUNNING_TP1_HIT") and curr_price > 500.0:
            live_fp = round(((curr_price - entry_p) if is_buy else (entry_p - curr_price)) * 10.0, 1)
            row.floating_pips = live_fp
            row.max_favorable_pips = max(float(row.max_favorable_pips or 0.0), max(0.0, live_fp))
            if (float(row.max_favorable_pips or 0.0) - prev_mfe) >= 5.0:
                dirty = True

        return dirty

    @staticmethod
    def _serialize_zone(row: LockedTechnicalZone, curr_price: float) -> Dict[str, Any]:
        lock_st = str(row.status or "PENDING_LIMIT").upper()
        if lock_st == "RUNNING_TP1_HIT":
            disp_status = "RUNNING TP1"
        elif lock_st == "RUNNING":
            disp_status = "RUNNING"
        elif lock_st == "PANTAU":
            disp_status = "PANTAU"
        else:
            disp_status = "SIAP LIMIT"

        entry_p = float(row.entry_price)
        is_buy = str(row.action or "BUY").upper() == "BUY"
        if lock_st in ("RUNNING", "RUNNING_TP1_HIT") and curr_price > 500.0:
            fp = round(((curr_price - entry_p) if is_buy else (entry_p - curr_price)) * 10.0, 1)
            mfe = max(float(row.max_favorable_pips or 0.0), max(0.0, fp))
        else:
            fp = float(row.floating_pips or 0.0)
            mfe = float(row.max_favorable_pips or 0.0)

        dist_pips = round(abs(entry_p - curr_price) * 10.0, 1) if curr_price > 500.0 else 0.0

        try:
            methods = json.loads(row.methods_json or "[]")
            if not isinstance(methods, list):
                methods = []
        except Exception:
            methods = []

        try:
            confirmations = json.loads(row.confirmations_json or "[]")
            if not isinstance(confirmations, list):
                confirmations = []
        except Exception:
            confirmations = []

        locked_dt = _to_utc(row.locked_at)
        filled_dt = _to_utc(row.filled_at)

        return {
            "id": row.id,
            "is_locked": True,
            "lock_status": lock_st,
            "action": str(row.action).upper(),
            "execution_type": str(row.execution_type).upper(),
            "status": disp_status,
            "price": round(float(row.price), 2),
            "low": round(float(row.zone_low), 2),
            "high": round(float(row.zone_high), 2),
            "entry_price": round(entry_p, 2),
            "stop_loss": round(float(row.stop_loss), 2),
            "take_profit_1": round(float(row.take_profit_1), 2),
            "take_profit_2": round(float(row.take_profit_2), 2),
            "risk_pips": round(float(row.risk_pips), 1),
            "reward_tp1_pips": round(float(row.reward_tp1_pips), 1),
            "reward_tp2_pips": round(float(row.reward_tp2_pips), 1),
            "rrr": row.rrr or "1 : 2.8",
            "distance_pips": dist_pips,
            "score": int(row.score or 75),
            "methods": methods,
            "confirmations": confirmations,
            "technical_analysis": row.technical_analysis or "",
            "start_ts": row.start_ts,
            "floating_pips": fp,
            "max_favorable_pips": round(mfe, 1),
            "locked_at": locked_dt.isoformat() if locked_dt else None,
            "locked_at_wib": MacroIntelligenceService.format_wib_id(locked_dt) if locked_dt else None,
            "filled_at": filled_dt.isoformat() if filled_dt else None,
            "filled_at_wib": MacroIntelligenceService.format_wib_id(filled_dt) if filled_dt else None,
        }

    @classmethod
    def sync_and_get_zones(
        cls,
        db: Session,
        symbol: str,
        timeframe: str,
        candles: List[Dict[str, Any]],
        curr_price: float,
        fresh_analyzed_zones: List[Dict[str, Any]],
        now_utc: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        """
        Synchronizes active locked technical zones for (symbol, timeframe), evaluates fills,
        SL/TP hits, and floating running pips, retires completed/SL zones, and fills ONLY
        vacant slots from fresh_analyzed_zones without mutating existing locked zones.
        """
        sym = symbol.upper()
        tf = timeframe.lower()
        now_dt = _to_utc(now_utc) or datetime.now(timezone.utc)
        bars = _parse_bars(candles)

        cls._ensure_table(db)

        active_rows = (
            db.query(LockedTechnicalZone)
            .filter(
                LockedTechnicalZone.symbol == sym,
                LockedTechnicalZone.timeframe == tf,
                LockedTechnicalZone.is_active == True,
            )
            .order_by(LockedTechnicalZone.locked_at.asc(), LockedTechnicalZone.id.asc())
            .all()
        )

        sl_cutoff = now_dt - timedelta(minutes=SL_COOLDOWN_MINUTES)
        recent_sl_rows = (
            db.query(LockedTechnicalZone)
            .filter(
                LockedTechnicalZone.symbol == sym,
                LockedTechnicalZone.timeframe == tf,
                LockedTechnicalZone.status.in_(["SL_HIT", "INVALIDATED"]),
                LockedTechnicalZone.closed_at >= sl_cutoff,
            )
            .all()
        )

        dirty_db = False
        surviving: List[LockedTechnicalZone] = []

        for row in active_rows:
            if cls._evaluate_zone_lifecycle(row, bars, curr_price, now_dt):
                dirty_db = True
            if row.is_active:
                surviving.append(row)
            elif row.status in ("SL_HIT", "INVALIDATED"):
                recent_sl_rows.append(row)

        # Count surviving active slots per side and fill ONLY vacant slots
        buy_count = sum(1 for r in surviving if str(r.action).upper() == "BUY")
        sell_count = sum(1 for r in surviving if str(r.action).upper() == "SELL")

        candidates = sorted(
            [dict(z) for z in (fresh_analyzed_zones or []) if float(z.get("entry_price") or 0) > 0 and float(z.get("stop_loss") or 0) > 0],
            key=lambda z: (
                str(z.get("status", "")).upper() == "ENTRY NOW",
                str(z.get("status", "")).upper() != "PANTAU",
                int(z.get("score") or 0),
                -float(z.get("distance_pips") or 999.0),
            ),
            reverse=True,
        )

        for cand in candidates:
            if len(surviving) >= MAX_TOTAL_ZONES:
                break
            c_act = str(cand.get("action") or "BUY").upper()
            if c_act not in ("BUY", "SELL"):
                continue
            if c_act == "BUY" and buy_count >= MAX_PER_SIDE:
                continue
            if c_act == "SELL" and sell_count >= MAX_PER_SIDE:
                continue

            c_entry = round(float(cand["entry_price"]), 2)
            c_sl = round(float(cand["stop_loss"]), 2)
            c_risk = round(abs(c_entry - c_sl) * 10.0, 1)
            if c_risk < 29.5 or c_risk > 50.5:
                continue

            # Never stack within DUPLICATE_BAND_USD of an active same-side locked zone
            if any(
                str(r.action).upper() == c_act and abs(float(r.entry_price) - c_entry) <= DUPLICATE_BAND_USD
                for r in surviving
            ):
                continue

            # Avoid immediately re-locking a zone that JUST hit SL within the cooldown window
            if any(
                str(r.action).upper() == c_act and abs(float(r.entry_price) - c_entry) <= SL_COOLDOWN_BAND_USD
                for r in recent_sl_rows
            ):
                continue

            raw_status = str(cand.get("status") or "SIAP LIMIT").upper()
            raw_exec = str(cand.get("execution_type") or "LIMIT").upper()
            if raw_status == "ENTRY NOW" and raw_exec == "INSTANT":
                init_status = "RUNNING"
                filled_ts = now_dt
            elif raw_status == "PANTAU":
                init_status = "PANTAU"
                filled_ts = None
            else:
                if curr_price > 500.0:
                    if (c_act == "BUY" and c_entry >= curr_price - 0.50) or (c_act == "SELL" and c_entry <= curr_price + 0.50):
                        continue
                init_status = "PENDING_LIMIT"
                filled_ts = None

            new_row = LockedTechnicalZone(
                symbol=sym,
                timeframe=tf,
                action=c_act,
                execution_type=raw_exec if raw_exec in ("INSTANT", "LIMIT") else "LIMIT",
                zone_role=raw_status,
                status=init_status,
                is_active=True,
                price=round(float(cand.get("price") or c_entry), 2),
                zone_low=round(float(cand.get("low") or (c_entry - 0.55)), 2),
                zone_high=round(float(cand.get("high") or (c_entry + 0.55)), 2),
                entry_price=c_entry,
                stop_loss=c_sl,
                take_profit_1=round(float(cand["take_profit_1"]), 2),
                take_profit_2=round(float(cand["take_profit_2"]), 2),
                risk_pips=round(float(cand.get("risk_pips") or c_risk), 1),
                reward_tp1_pips=round(float(cand.get("reward_tp1_pips") or abs(float(cand["take_profit_1"]) - c_entry) * 10.0), 1),
                reward_tp2_pips=round(float(cand.get("reward_tp2_pips") or abs(float(cand["take_profit_2"]) - c_entry) * 10.0), 1),
                rrr=str(cand.get("rrr") or "1 : 2.8"),
                score=int(cand.get("score") or 75),
                methods_json=json.dumps(cand.get("methods") or [], ensure_ascii=False),
                confirmations_json=json.dumps(cand.get("confirmations") or [], ensure_ascii=False),
                technical_analysis=str(cand.get("technical_analysis") or ""),
                start_ts=int(cand["start_ts"]) if cand.get("start_ts") else None,
                floating_pips=0.0,
                max_favorable_pips=0.0,
                max_adverse_pips=0.0,
                realized_pips=0.0,
                locked_at=now_dt,
                filled_at=filled_ts,
            )
            db.add(new_row)
            surviving.append(new_row)
            if c_act == "BUY":
                buy_count += 1
            else:
                sell_count += 1
            dirty_db = True

        if dirty_db:
            db.commit()
            for r in surviving:
                if r.id is None:
                    db.refresh(r)

        serialized = [cls._serialize_zone(r, curr_price) for r in surviving]
        serialized.sort(
            key=lambda z: (
                2 if z["lock_status"] == "RUNNING_TP1_HIT" else (1 if z["lock_status"] == "RUNNING" else 0),
                1 if z["lock_status"] == "PENDING_LIMIT" else 0,
                z["floating_pips"] if z["lock_status"].startswith("RUNNING") else 0.0,
                z["score"],
                -z["distance_pips"],
            ),
            reverse=True,
        )
        return serialized
