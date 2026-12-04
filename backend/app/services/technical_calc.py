from datetime import datetime, timezone
import math
from typing import List, Dict, Any, Optional, Tuple


class TechnicalCalculator:
    """
    Pure Python institutional technical & scalping indicator calculator.
    Calculates RSI (14), ATR (14), SMA (20, 50, 200), EMA (9, 21),
    fractal Swing High/Low structure, price-action momentum, active market session,
    and dynamic Support & Resistance levels.
    """

    @staticmethod
    def detect_active_session(now_utc: Optional[datetime] = None) -> Dict[str, Any]:
        """Detects active global XAU/USD trading session and typical volatility profile."""
        dt = now_utc or datetime.now(timezone.utc)
        hour_utc = dt.hour

        if 12 <= hour_utc < 16:
            return {
                "name": "London-NY Killzone",
                "volatility": "HIGH",
                "wib_window": "19:00 - 23:00 WIB",
                "atr_sl_mult": 1.35,
            }
        if 7 <= hour_utc < 12:
            return {
                "name": "London Session",
                "volatility": "MEDIUM_HIGH",
                "wib_window": "14:00 - 19:00 WIB",
                "atr_sl_mult": 1.25,
            }
        if 16 <= hour_utc < 21:
            return {
                "name": "New York Session",
                "volatility": "MEDIUM_HIGH",
                "wib_window": "23:00 - 04:00 WIB",
                "atr_sl_mult": 1.25,
            }
        if 0 <= hour_utc < 7:
            return {
                "name": "Asian Session",
                "volatility": "LOW_MEDIUM",
                "wib_window": "07:00 - 14:00 WIB",
                "atr_sl_mult": 1.10,
            }
        return {
            "name": "NY Rollover / Thin Liquidity",
            "volatility": "LOW",
            "wib_window": "04:00 - 07:00 WIB",
            "atr_sl_mult": 1.15,
        }

    @staticmethod
    def calculate_indicators(
        candles: List[Dict[str, Any]],
        htf_trend: Optional[str] = None,
    ) -> Dict[str, Any]:
        session_info = TechnicalCalculator.detect_active_session()

        if not candles or len(candles) < 15:
            latest = round(float(candles[-1]["close"]), 2) if candles else 0.0
            return {
                "latest_price": latest,
                "atr_14": 3.5,
                "atr_pips": 35.0,
                "trend_direction": "NEUTRAL",
                "price_action": "INSUFFICIENT_DATA",
                "session_name": session_info["name"],
                "session_volatility": session_info["volatility"],
                "swing_highs": [],
                "swing_lows": [],
                "summary": "Data candle tidak cukup untuk kalkulasi teknikal lengkap (minimal 15 candle).",
                "support_levels": [],
                "resistance_levels": [],
                "pivot_points": {},
                "bollinger_bands": {},
                "stochastic": {},
                "chart_pattern": {},
                "analyzed_zones": [],
            }

        # Sort chronologically by timestamp
        sorted_candles = sorted(candles, key=lambda c: c["timestamp"])
        closes = [float(c["close"]) for c in sorted_candles]
        latest_price = round(closes[-1], 2)
        n = len(closes)

        # 1. Simple Moving Averages (SMA)
        sma_20 = round(sum(closes[-20:]) / 20, 2) if n >= 20 else None
        sma_50 = round(sum(closes[-50:]) / 50, 2) if n >= 50 else None
        sma_200 = round(sum(closes[-200:]) / 200, 2) if n >= 200 else None

        # 2. Exponential Moving Averages (EMA)
        ema_9 = TechnicalCalculator._calculate_ema(closes, 9)
        ema_21 = TechnicalCalculator._calculate_ema(closes, 21)

        # 3. Relative Strength Index (RSI 14)
        rsi_14, rsi_condition = TechnicalCalculator._calculate_rsi(closes, period=14)

        # 4. Average True Range (ATR 14) for dynamic volatility-calibrated SL/TP
        atr_14 = TechnicalCalculator._calculate_atr(sorted_candles, period=14)
        atr_pips = round(atr_14 * 10.0, 1)

        # 5. Fractal Swing Highs & Swing Lows
        swing_lows, swing_highs = TechnicalCalculator._detect_swing_points(sorted_candles, latest_price)

        # 6. Dynamic Support and Resistance Levels (pure market structure, zero hardcoded legacy levels)
        supports, resistances = TechnicalCalculator._detect_key_levels(
            sorted_candles, latest_price, swing_lows, swing_highs, atr_14
        )

        # 6b. Authentic Structural Supply/Demand & Flip Zones (SNR + SBR/RBS)
        structural_demands, structural_supplies = TechnicalCalculator._detect_structural_zones(
            sorted_candles, latest_price, atr_14
        )

        # 6c. Full Institutional Technical Suite: SMC (BOS/CHoCH, OB, FVG, Liquidity/Sweeps),
        #     Premium/Discount + Fib OTE (0.618-0.786), MMXM (MMBM/MMSM), & MACD/VWAP/RSI Divergence
        smc_structure = TechnicalCalculator._detect_smc_structure(sorted_candles, atr_14)
        order_blocks = TechnicalCalculator._detect_order_blocks(sorted_candles, latest_price, atr_14)
        fair_value_gaps = TechnicalCalculator._detect_fvg(sorted_candles, latest_price, atr_14)
        liquidity = TechnicalCalculator._detect_liquidity_and_sweeps(sorted_candles, latest_price, atr_14)
        pd_ote = TechnicalCalculator._detect_premium_discount_ote(sorted_candles, latest_price)
        mmxm = TechnicalCalculator._detect_mmxm_model(
            sorted_candles, smc_structure, liquidity, pd_ote, order_blocks, fair_value_gaps
        )
        macd_vwap_div = TechnicalCalculator._calculate_macd_vwap_divergence(sorted_candles, closes, latest_price)
        pivot_points = TechnicalCalculator._calculate_pivot_points(sorted_candles)
        bollinger_bands, stochastic = TechnicalCalculator._calculate_bollinger_and_stochastic(
            sorted_candles, closes, latest_price
        )

        # 7. Micro Price Action Signal (last 3 candles)
        price_action, pa_note = TechnicalCalculator._detect_price_action(sorted_candles, ema_9, ema_21)
        chart_pattern = TechnicalCalculator._detect_chart_pattern(sorted_candles, atr_14, price_action)

        # 8. Trend Direction Analysis
        trend_direction, trend_summary = TechnicalCalculator._determine_trend(
            latest_price, ema_9, ema_21, sma_20, sma_50, rsi_14, pa_note
        )

        # 9. Universal Per-Zone Technical Evaluation -> Ready ENTRY / SL (30-50p) / TP1 / TP2
        analyzed_zones = TechnicalCalculator._analyze_all_zones_for_entry(
            candles=sorted_candles,
            latest_price=latest_price,
            atr_14=atr_14,
            ema_9=ema_9,
            ema_21=ema_21,
            sma_20=sma_20,
            sma_50=sma_50,
            rsi_14=rsi_14,
            trend_direction=trend_direction,
            price_action=price_action,
            structural_demands=structural_demands,
            structural_supplies=structural_supplies,
            order_blocks=order_blocks,
            fair_value_gaps=fair_value_gaps,
            pd_ote=pd_ote,
            smc_structure=smc_structure,
            liquidity=liquidity,
            mmxm=mmxm,
            macd_vwap_div=macd_vwap_div,
            pivot_points=pivot_points,
            bollinger_bands=bollinger_bands,
            stochastic=stochastic,
            chart_pattern=chart_pattern,
            htf_trend=htf_trend,
        )

        inst_bits = [
            f"SMC: {smc_structure.get('event', 'CONSOLIDATION')}",
            f"MMXM: {mmxm.get('model', 'NEUTRAL')}",
            f"Range: {pd_ote.get('zone', 'EQUILIBRIUM')} ({pd_ote.get('range_pct', 50):.0f}%)",
            f"BB: {bollinger_bands.get('position', 'MIDDLE')}",
            f"Stoch: {stochastic.get('k', 50):.0f}/{stochastic.get('d', 50):.0f}",
            f"MACD: {macd_vwap_div.get('macd_bias', 'NEUTRAL')}",
            f"VWAP: {macd_vwap_div.get('price_vs_vwap', 'AT')}",
        ]
        if chart_pattern.get("pattern") and chart_pattern.get("pattern") != "CONSOLIDATION":
            inst_bits.append(f"Pattern: {chart_pattern['pattern']}")
        if liquidity.get("sweep_signal") and liquidity.get("sweep_signal") != "NONE":
            inst_bits.append(f"Sweep: {liquidity['sweep_signal']}")
        if macd_vwap_div.get("rsi_divergence") and macd_vwap_div.get("rsi_divergence") != "NONE":
            inst_bits.append(macd_vwap_div["rsi_divergence"])
        enriched_summary = f"{trend_summary} [{' | '.join(inst_bits)}]"

        return {
            "latest_price": latest_price,
            "rsi_14": rsi_14,
            "rsi_condition": rsi_condition,
            "atr_14": atr_14,
            "atr_pips": atr_pips,
            "sma_20": sma_20,
            "sma_50": sma_50,
            "sma_200": sma_200,
            "ema_9": ema_9,
            "ema_21": ema_21,
            "trend_direction": trend_direction,
            "price_action": price_action,
            "price_action_note": pa_note,
            "session_name": session_info["name"],
            "session_volatility": session_info["volatility"],
            "swing_lows": swing_lows,
            "swing_highs": swing_highs,
            "support_levels": supports,
            "resistance_levels": resistances,
            "structural_demand_zones": structural_demands,
            "structural_supply_zones": structural_supplies,
            "smc_structure": smc_structure,
            "order_blocks": order_blocks,
            "fair_value_gaps": fair_value_gaps,
            "liquidity": liquidity,
            "premium_discount_ote": pd_ote,
            "mmxm": mmxm,
            "macd_vwap_div": macd_vwap_div,
            "pivot_points": pivot_points,
            "bollinger_bands": bollinger_bands,
            "stochastic": stochastic,
            "chart_pattern": chart_pattern,
            "analyzed_zones": analyzed_zones,
            "summary": enriched_summary,
        }

    @staticmethod
    def _to_unix_sec(ts: Any) -> int:
        if isinstance(ts, datetime):
            dt = ts if ts.tzinfo is not None else ts.replace(tzinfo=timezone.utc)
            return int(dt.timestamp())
        if isinstance(ts, str):
            try:
                dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return int(dt.timestamp())
            except Exception:
                return 0
        return 0

    @staticmethod
    def _calculate_ema(values: List[float], span: int) -> Optional[float]:
        if len(values) < span:
            return None
        k = 2.0 / (span + 1.0)
        ema = sum(values[:span]) / span
        for val in values[span:]:
            ema = (val * k) + (ema * (1.0 - k))
        return round(ema, 2)

    @staticmethod
    def _calculate_atr(candles: List[Dict[str, Any]], period: int = 14) -> float:
        if len(candles) < 2:
            return 3.50
        true_ranges: List[float] = []
        for i in range(1, len(candles)):
            high = float(candles[i]["high"])
            low = float(candles[i]["low"])
            prev_close = float(candles[i - 1]["close"])
            tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
            true_ranges.append(tr)

        if not true_ranges:
            return 3.50

        if len(true_ranges) < period:
            atr = sum(true_ranges) / len(true_ranges)
        else:
            atr = sum(true_ranges[:period]) / period
            for tr in true_ranges[period:]:
                atr = ((atr * (period - 1)) + tr) / period

        return round(max(1.20, atr), 2)

    @staticmethod
    def _calculate_rsi(closes: List[float], period: int = 14) -> Tuple[Optional[float], str]:
        if len(closes) < period + 1:
            return None, "NEUTRAL"

        deltas = [closes[i] - closes[i - 1] for i in range(1, len(closes))]
        gains = [d if d > 0 else 0.0 for d in deltas]
        losses = [abs(d) if d < 0 else 0.0 for d in deltas]

        avg_gain = sum(gains[:period]) / period
        avg_loss = sum(losses[:period]) / period

        for i in range(period, len(deltas)):
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period

        if avg_loss == 0:
            rsi = 100.0
        else:
            rs = avg_gain / avg_loss
            rsi = 100.0 - (100.0 / (1.0 + rs))

        rsi_val = round(rsi, 2)
        if rsi_val >= 70:
            cond = "OVERBOUGHT"
        elif rsi_val <= 30:
            cond = "OVERSOLD"
        else:
            cond = "NEUTRAL"

        return rsi_val, cond

    @staticmethod
    def _detect_swing_points(
        candles: List[Dict[str, Any]],
        current_price: float,
        window: int = 2,
    ) -> Tuple[List[float], List[float]]:
        """Detects authentic local fractal swing lows and swing highs from OHLCV candles."""
        recent = candles[-50:] if len(candles) > 50 else candles
        n = len(recent)
        lows: List[float] = []
        highs: List[float] = []

        if n >= (window * 2 + 1):
            for i in range(window, n - window):
                c_low = float(recent[i]["low"])
                c_high = float(recent[i]["high"])
                if all(c_low <= float(recent[j]["low"]) for j in range(i - window, i + window + 1) if j != i):
                    if c_low < current_price:
                        lows.append(round(c_low, 2))
                if all(c_high >= float(recent[j]["high"]) for j in range(i - window, i + window + 1) if j != i):
                    if c_high > current_price:
                        highs.append(round(c_high, 2))

        # Deduplicate close clusters (within $1.20) keeping nearest structural swings
        def cluster_levels(levels: List[float], reverse: bool) -> List[float]:
            ordered = sorted(set(levels), reverse=reverse)
            clustered: List[float] = []
            for lv in ordered:
                if not clustered or abs(lv - clustered[-1]) >= 1.20:
                    clustered.append(lv)
            return clustered[:4]

        return cluster_levels(lows, reverse=True), cluster_levels(highs, reverse=False)

    @staticmethod
    def _detect_key_levels(
        candles: List[Dict[str, Any]],
        current_price: float,
        swing_lows: List[float],
        swing_highs: List[float],
        atr_14: float,
    ) -> Tuple[List[float], List[float]]:
        """Combines authentic fractal swings, recent range boundaries, and classical floor pivots."""
        prev = candles[-2] if len(candles) >= 2 else candles[-1]
        p_high = float(prev["high"])
        p_low = float(prev["low"])
        p_close = float(prev["close"])

        pivot = (p_high + p_low + p_close) / 3.0
        r1 = (2.0 * pivot) - p_low
        s1 = (2.0 * pivot) - p_high
        r2 = pivot + (p_high - p_low)
        s2 = pivot - (p_high - p_low)

        recent = candles[-30:]
        recent_low = min(float(c["low"]) for c in recent)
        recent_high = max(float(c["high"]) for c in recent)

        potential_supports = set(swing_lows) | {round(s1, 2), round(s2, 2), round(recent_low, 2)}
        potential_resistances = set(swing_highs) | {round(r1, 2), round(r2, 2), round(recent_high, 2)}

        # Keep levels strictly below/above current_price within sensible intraday range
        supports = sorted([s for s in potential_supports if (current_price - atr_14 * 12) <= s < current_price - 0.30], reverse=True)
        resistances = sorted([r for r in potential_resistances if current_price + 0.30 < r <= (current_price + atr_14 * 12)])

        # Deduplicate tightly packed levels (< $1.50 apart)
        def dedup(lvls: List[float]) -> List[float]:
            out: List[float] = []
            for v in lvls:
                if not out or abs(v - out[-1]) >= 1.50:
                    out.append(v)
            return out[:4]

        supports = dedup(supports)
        resistances = dedup(resistances)

        if not supports:
            supports = [round(current_price - max(3.5, atr_14 * 1.4), 2), round(current_price - max(8.0, atr_14 * 2.8), 2)]
        if not resistances:
            resistances = [round(current_price + max(3.5, atr_14 * 1.4), 2), round(current_price + max(8.0, atr_14 * 2.8), 2)]

        return supports, resistances

    @staticmethod
    def _detect_price_action(
        candles: List[Dict[str, Any]],
        ema9: Optional[float],
        ema21: Optional[float],
    ) -> Tuple[str, str]:
        """Reads the latest 3 candles for scalping price-action confirmation (rejection, engulfing, impulse)."""
        if len(candles) < 3:
            return "CONSOLIDATION", "Aksi harga konsolidasi ketat"

        c_prev = candles[-2]
        c_last = candles[-1]

        o1, h1, l1, cl1 = float(c_prev["open"]), float(c_prev["high"]), float(c_prev["low"]), float(c_prev["close"])
        o2, h2, l2, cl2 = float(c_last["open"]), float(c_last["high"]), float(c_last["low"]), float(c_last["close"])

        body2 = abs(cl2 - o2)
        range2 = max(h2 - l2, 0.01)
        upper_wick = h2 - max(o2, cl2)
        lower_wick = min(o2, cl2) - l2

        # Bullish Pinbar / Demand Sweep
        if lower_wick >= range2 * 0.50 and cl2 >= o2 - (range2 * 0.15):
            return "BULLISH_REJECTION", "Ekor bawah panjang (rejection buyer / sweep likuiditas demand)"

        # Bearish Pinbar / Supply Sweep
        if upper_wick >= range2 * 0.50 and cl2 <= o2 + (range2 * 0.15):
            return "BEARISH_REJECTION", "Ekor atas panjang (rejection seller / sweep likuiditas supply)"

        # Bullish Engulfing / Strong Impulse
        if cl2 > o2 and cl1 < o1 and cl2 > o1 and body2 >= abs(cl1 - o1):
            return "BULLISH_ENGULFING", "Pola Bullish Engulfing aktif mengonfirmasi dorongan buyer"

        # Bearish Engulfing / Strong Impulse
        if cl2 < o2 and cl1 > o1 and cl2 < o1 and body2 >= abs(cl1 - o1):
            return "BEARISH_ENGULFING", "Pola Bearish Engulfing aktif mengonfirmasi tekanan seller"

        # Momentum displacement
        if cl2 > o2 and body2 >= range2 * 0.60:
            return "BULLISH_IMPULSE", "Candle dorongan bullish kuat (momentum buyer dominan)"
        if cl2 < o2 and body2 >= range2 * 0.60:
            return "BEARISH_IMPULSE", "Candle tekanan bearish kuat (momentum seller dominan)"

        # Pullback to EMA zone
        if ema9 is not None and ema21 is not None:
            if min(ema9, ema21) - 1.5 <= cl2 <= max(ema9, ema21) + 1.5:
                return "EMA_PULLBACK", "Harga sedang retest zona dinamis EMA 9/21 (area entry pullback ideal)"

        return "CONSOLIDATION", "Pergerakan kompresi menyempit menunggu ekspansi candle berikutnya"

    @staticmethod
    def _determine_trend(
        price: float,
        ema9: Optional[float],
        ema21: Optional[float],
        sma20: Optional[float],
        sma50: Optional[float],
        rsi: Optional[float],
        pa_note: str = "",
    ) -> Tuple[str, str]:
        score = 0
        reasons = []

        if ema9 is not None and ema21 is not None:
            if ema9 > ema21:
                score += 2
                reasons.append("EMA 9 di atas EMA 21 (struktur naik)")
            else:
                score -= 2
                reasons.append("EMA 9 di bawah EMA 21 (struktur turun)")

        if sma20 is not None:
            if price > sma20:
                score += 1
                reasons.append("harga bertahan di atas SMA 20")
            else:
                score -= 1
                reasons.append("harga tertahan di bawah SMA 20")

        if rsi is not None:
            if 52 <= rsi < 70:
                score += 1
                reasons.append(f"RSI {rsi} di zona momentum bullish")
            elif 30 < rsi <= 48:
                score -= 1
                reasons.append(f"RSI {rsi} di zona tekanan bearish")
            elif rsi >= 70:
                reasons.append(f"RSI {rsi} overbought (waspada pullback)")
            elif rsi <= 30:
                reasons.append(f"RSI {rsi} oversold (potensi pantulan cepat)")

        if pa_note:
            reasons.append(pa_note)

        if score >= 2:
            direction = "BULLISH"
            summary = "Struktur teknikal Bullish: " + "; ".join(reasons) + "."
        elif score <= -2:
            direction = "BEARISH"
            summary = "Struktur teknikal Bearish: " + "; ".join(reasons) + "."
        else:
            direction = "SIDEWAYS"
            summary = "Struktur teknikal Sideways/Range: " + "; ".join(reasons) + "."

        return direction, summary

    @staticmethod
    def _detect_structural_zones(
        candles: List[Dict[str, Any]],
        current_price: float,
        atr_14: float,
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Detects authentic structural Supply/Demand and Flip (SBR/RBS) zones across up to 120 candles,
        counting real historical candle touches & rejections as concrete zone proof.
        """
        recent = candles[-120:] if len(candles) > 120 else candles
        n = len(recent)
        if n < 9:
            return [], []

        win = 3
        band = max(1.60, min(3.20, atr_14 * 0.42))

        # Collect structural swing highs, swing lows, and Flip levels (broken S->R or R->S) with origin timestamp
        raw_supply: List[Tuple[float, str, int]] = []
        raw_demand: List[Tuple[float, str, int]] = []

        for i in range(win, n - win):
            h = float(recent[i]["high"])
            l = float(recent[i]["low"])
            ts_i = TechnicalCalculator._to_unix_sec(recent[i]["timestamp"])
            is_peak = all(h >= float(recent[j]["high"]) for j in range(i - win, i + win + 1) if j != i)
            is_valley = all(l <= float(recent[j]["low"]) for j in range(i - win, i + win + 1) if j != i)

            if is_peak:
                if h > current_price + 1.00:
                    raw_supply.append((round(h, 2), "SUPPLY", ts_i))
                elif h < current_price - 1.00:
                    # Broken resistance -> Resistance Become Support (Flip RBS)
                    raw_demand.append((round(h, 2), "FLIP_RBS", ts_i))

            if is_valley:
                if l < current_price - 1.00:
                    raw_demand.append((round(l, 2), "DEMAND", ts_i))
                elif l > current_price + 1.00:
                    # Broken support -> Support Become Resistance (Flip SBR)
                    raw_supply.append((round(l, 2), "FLIP_SBR", ts_i))

        def build_proven_zones(
            candidates: List[Tuple[float, str, int]],
            is_supply: bool,
        ) -> List[Dict[str, Any]]:
            if not candidates:
                return []
            ordered = sorted(candidates, key=lambda x: x[0], reverse=(not is_supply))
            clusters: List[List[Tuple[float, str, int]]] = []
            for pt in ordered:
                placed = False
                for cl in clusters:
                    avg_p = sum(x[0] for x in cl) / len(cl)
                    if abs(pt[0] - avg_p) <= band:
                        cl.append(pt)
                        placed = True
                        break
                if not placed:
                    clusters.append([pt])

            zones: List[Dict[str, Any]] = []
            for cl in clusters:
                z_low = round(min(x[0] for x in cl), 2)
                z_high = round(max(x[0] for x in cl), 2)
                z_mid = round(sum(x[0] for x in cl) / len(cl), 2)
                # Keep compact realistic zone edges around midpoint
                if (z_high - z_low) < 0.80:
                    z_low = round(z_mid - 0.55, 2)
                    z_high = round(z_mid + 0.55, 2)
                elif (z_high - z_low) > 2.60:
                    z_low = round(z_mid - 1.10, 2)
                    z_high = round(z_mid + 1.10, 2)

                types = {x[1] for x in cl}
                if is_supply:
                    z_type = "FLIP_SBR" if "FLIP_SBR" in types else "SUPPLY"
                else:
                    z_type = "FLIP_RBS" if "FLIP_RBS" in types else "DEMAND"

                # Count authentic touches & rejections across the 120-candle history (spaced by >= 2 bars)
                touches = 0
                rejections = 0
                last_touch_idx = -5
                for idx, bar in enumerate(recent[:-1]):
                    bh = float(bar["high"])
                    bl = float(bar["low"])
                    bc = float(bar["close"])
                    bo = float(bar["open"])
                    if bh >= (z_low - 0.45) and bl <= (z_high + 0.45):
                        if idx - last_touch_idx >= 2:
                            touches += 1
                            last_touch_idx = idx
                            if is_supply and bc < z_high and (bh - max(bo, bc)) >= 0.35:
                                rejections += 1
                            elif (not is_supply) and bc > z_low and (min(bo, bc) - bl) >= 0.35:
                                rejections += 1
                            elif is_supply and bc <= z_low:
                                rejections += 1
                            elif (not is_supply) and bc >= z_high:
                                rejections += 1

                dist_pips = round(abs(z_mid - current_price) * 10.0, 1)
                if dist_pips < 12.0 or dist_pips > 600.0:
                    continue

                eff_touches = max(touches, len(cl))
                eff_rej = max(rejections, 1 if len(cl) >= 2 else 0)
                # Penalize over-tested exhausted liquidity shelves (>= 7 touches = EQH/EQL trap awaiting sweep!)
                is_exhausted = eff_touches >= 7 and ("FLIP" not in z_type)

                zones.append({
                    "price": z_mid,
                    "low": z_low,
                    "high": z_high,
                    "touches": eff_touches,
                    "rejections": eff_rej,
                    "zone_type": z_type,
                    "is_exhausted": is_exhausted,
                    "distance_pips": dist_pips,
                    "start_ts": min(x[2] for x in cl),
                })

            # Reward fresh/clean SNR & Flip zones (1-5 touches with rejections); penalize >= 7-touch liquidity traps
            def _snr_score(z: Dict[str, Any]) -> float:
                t = int(z["touches"])
                r = int(z["rejections"])
                fresh_bonus = 2.6 if (1 <= t <= 5 and r >= 1) else (0.4 if t <= 6 else -5.0)
                flip_bonus = 2.2 if "FLIP" in z["zone_type"] else 0.0
                return min(r, 4) * 2.0 + min(t, 5) * 0.9 + fresh_bonus + flip_bonus

            zones.sort(key=_snr_score, reverse=True)
            return zones[:5]

        return build_proven_zones(raw_demand, is_supply=False), build_proven_zones(raw_supply, is_supply=True)

    @staticmethod
    def _detect_smc_structure(
        candles: List[Dict[str, Any]],
        atr_14: float,
    ) -> Dict[str, Any]:
        """Detects chronological Smart Money Concepts structure: HH/HL vs LH/LL, BOS, MSS/CHoCH, and IDM brackets."""
        recent_all = candles[-110:] if len(candles) > 110 else candles
        recent = recent_all[-80:] if len(recent_all) > 80 else recent_all
        n = len(recent)
        if n < 12:
            return {
                "event": "CONSOLIDATION",
                "structure_bias": "SIDEWAYS",
                "last_swing_high": None,
                "last_swing_low": None,
                "break_level": None,
                "events": [],
                "summary": "Struktur SMC masih konsolidasi.",
            }

        win = 2
        swing_highs: List[Tuple[int, float]] = []
        swing_lows: List[Tuple[int, float]] = []
        for i in range(win, n - win):
            h = float(recent[i]["high"])
            l = float(recent[i]["low"])
            if all(h >= float(recent[j]["high"]) for j in range(i - win, i + win + 1) if j != i):
                swing_highs.append((i, round(h, 2)))
            if all(l <= float(recent[j]["low"]) for j in range(i - win, i + win + 1) if j != i):
                swing_lows.append((i, round(l, 2)))

        # Infer prior macro swing trend before the final few bars
        prior_bias = "SIDEWAYS"
        if len(swing_highs) >= 2 and len(swing_lows) >= 2:
            hh = swing_highs[-1][1] > swing_highs[-2][1]
            hl = swing_lows[-1][1] > swing_lows[-2][1]
            lh = swing_highs[-1][1] < swing_highs[-2][1]
            ll = swing_lows[-1][1] < swing_lows[-2][1]
            if hh and hl:
                prior_bias = "BULLISH"
            elif lh and ll:
                prior_bias = "BEARISH"
            elif swing_highs[-1][1] > swing_highs[-2][1] or swing_lows[-1][1] > swing_lows[-2][1]:
                prior_bias = "BULLISH"
            elif swing_highs[-1][1] < swing_highs[-2][1] or swing_lows[-1][1] < swing_lows[-2][1]:
                prior_bias = "BEARISH"

        ref_sh = swing_highs[-1][1] if swing_highs else round(max(float(c["high"]) for c in recent[:-3]), 2)
        ref_sl = swing_lows[-1][1] if swing_lows else round(min(float(c["low"]) for c in recent[:-3]), 2)
        ref_sh_idx = swing_highs[-1][0] if swing_highs else 0
        ref_sl_idx = swing_lows[-1][0] if swing_lows else 0

        # Check recent bar closes breaking protected swing levels
        event = "CONSOLIDATION"
        struct_bias = prior_bias
        break_level: Optional[float] = None
        buf = max(0.25, atr_14 * 0.08)

        bull_broke = any(float(recent[k]["close"]) > (ref_sh + buf) for k in range(max(ref_sh_idx + 1, n - 10), n))
        bear_broke = any(float(recent[k]["close"]) < (ref_sl - buf) for k in range(max(ref_sl_idx + 1, n - 10), n))

        if bull_broke and not bear_broke:
            break_level = ref_sh
            struct_bias = "BULLISH"
            event = "BULLISH_CHOCH" if prior_bias == "BEARISH" else "BULLISH_BOS"
        elif bear_broke and not bull_broke:
            break_level = ref_sl
            struct_bias = "BEARISH"
            event = "BEARISH_CHOCH" if prior_bias == "BULLISH" else "BEARISH_BOS"
        elif bull_broke and bear_broke:
            last_close = float(recent[-1]["close"])
            if last_close >= ref_sh:
                event, struct_bias, break_level = "BULLISH_CHOCH", "BULLISH", ref_sh
            else:
                event, struct_bias, break_level = "BEARISH_CHOCH", "BEARISH", ref_sl

        # Chronological BOS / MSS / IDM bracket walker across recent_all (up to 110 bars)
        events_out: List[Dict[str, Any]] = []
        n_all = len(recent_all)
        all_sh: Dict[int, Tuple[int, float, int]] = {}
        all_sl: Dict[int, Tuple[int, float, int]] = {}
        for i in range(win, n_all - win):
            h = float(recent_all[i]["high"])
            l = float(recent_all[i]["low"])
            ts_i = TechnicalCalculator._to_unix_sec(recent_all[i]["timestamp"])
            if all(h >= float(recent_all[j]["high"]) for j in range(i - win, i + win + 1) if j != i):
                all_sh[i] = (i, round(h, 2), ts_i)
            if all(l <= float(recent_all[j]["low"]) for j in range(i - win, i + win + 1) if j != i):
                all_sl[i] = (i, round(l, 2), ts_i)

        sorted_sh = sorted(all_sh.values(), key=lambda x: x[0])
        sorted_sl = sorted(all_sl.values(), key=lambda x: x[0])
        if sorted_sh and sorted_sl:
            act_sh: Optional[Tuple[int, float, int]] = sorted_sh[0]
            act_sl: Optional[Tuple[int, float, int]] = sorted_sl[0]
            walk_trend = "SIDEWAYS"
            leg_start = max(act_sh[0], act_sl[0])
            internal_idm: Optional[Tuple[int, float, int]] = None
            idm_done = False

            for k in range(leg_start + 1, n_all):
                confirmed_idx = k - win
                if confirmed_idx in all_sh:
                    cand_sh = all_sh[confirmed_idx]
                    if cand_sh[0] > leg_start:
                        if walk_trend == "BEARISH" and act_sh is not None and cand_sh[1] < act_sh[1] - buf:
                            internal_idm = cand_sh
                        if act_sh is None or (cand_sh[0] > act_sh[0] and (walk_trend != "BEARISH" or cand_sh[1] < act_sh[1])):
                            act_sh = cand_sh
                if confirmed_idx in all_sl:
                    cand_sl = all_sl[confirmed_idx]
                    if cand_sl[0] > leg_start:
                        if walk_trend == "BULLISH" and act_sl is not None and cand_sl[1] > act_sl[1] + buf:
                            internal_idm = cand_sl
                        if act_sl is None or (cand_sl[0] > act_sl[0] and (walk_trend != "BULLISH" or cand_sl[1] > act_sl[1])):
                            act_sl = cand_sl

                bar_close = float(recent_all[k]["close"])
                bar_high = float(recent_all[k]["high"])
                bar_low = float(recent_all[k]["low"])
                bar_ts = TechnicalCalculator._to_unix_sec(recent_all[k]["timestamp"])

                # Detect Inducement (IDM) sweep against minor internal swing before protected structural break
                if not idm_done and internal_idm is not None and k > internal_idm[0] + 1:
                    if walk_trend == "BULLISH" and act_sl is not None:
                        if bar_low < internal_idm[1] - 0.15 and bar_low >= act_sl[1] - buf and k - internal_idm[0] <= 35:
                            events_out.append({
                                "type": "IDM",
                                "bias": "BULLISH",
                                "price": internal_idm[1],
                                "from_ts": internal_idm[2],
                                "to_ts": bar_ts,
                                "side": "below",
                            })
                            idm_done = True
                    elif walk_trend == "BEARISH" and act_sh is not None:
                        if bar_high > internal_idm[1] + 0.15 and bar_high <= act_sh[1] + buf and k - internal_idm[0] <= 35:
                            events_out.append({
                                "type": "IDM",
                                "bias": "BEARISH",
                                "price": internal_idm[1],
                                "from_ts": internal_idm[2],
                                "to_ts": bar_ts,
                                "side": "above",
                            })
                            idm_done = True

                # Bullish structural break (BOS / MSS)
                if act_sh is not None and k >= act_sh[0] + 3 and bar_close > act_sh[1] + buf:
                    if k - act_sh[0] <= 55:
                        ev_t = "MSS" if walk_trend == "BEARISH" else "BOS"
                        events_out.append({
                            "type": ev_t,
                            "bias": "BULLISH",
                            "price": act_sh[1],
                            "from_ts": act_sh[2],
                            "to_ts": bar_ts,
                            "side": "above",
                        })
                    # Update protected SL to lowest low between old swing high and break candle
                    seg_start = max(0, act_sh[0])
                    trough_idx = min(range(seg_start, k + 1), key=lambda idx: float(recent_all[idx]["low"]))
                    act_sl = (
                        trough_idx,
                        round(float(recent_all[trough_idx]["low"]), 2),
                        TechnicalCalculator._to_unix_sec(recent_all[trough_idx]["timestamp"]),
                    )
                    act_sh = None
                    walk_trend = "BULLISH"
                    leg_start = k
                    internal_idm = None
                    idm_done = False
                    continue

                # Bearish structural break (BOS / MSS)
                if act_sl is not None and k >= act_sl[0] + 3 and bar_close < act_sl[1] - buf:
                    if k - act_sl[0] <= 55:
                        ev_t = "MSS" if walk_trend == "BULLISH" else "BOS"
                        events_out.append({
                            "type": ev_t,
                            "bias": "BEARISH",
                            "price": act_sl[1],
                            "from_ts": act_sl[2],
                            "to_ts": bar_ts,
                            "side": "below",
                        })
                    # Update protected SH to highest high between old swing low and break candle
                    seg_start = max(0, act_sl[0])
                    peak_idx = max(range(seg_start, k + 1), key=lambda idx: float(recent_all[idx]["high"]))
                    act_sh = (
                        peak_idx,
                        round(float(recent_all[peak_idx]["high"]), 2),
                        TechnicalCalculator._to_unix_sec(recent_all[peak_idx]["timestamp"]),
                    )
                    act_sl = None
                    walk_trend = "BEARISH"
                    leg_start = k
                    internal_idm = None
                    idm_done = False

        bos_mss = [e for e in events_out if e["type"] in ("BOS", "MSS")][-6:]
        idms = [e for e in events_out if e["type"] == "IDM"][-2:]
        filtered_events = sorted(bos_mss + idms, key=lambda e: e["from_ts"])

        summary_map = {
            "BULLISH_BOS": f"Bullish BOS terkonfirmasi di atas swing high ${ref_sh:.2f} (kelanjutan struktur naik).",
            "BULLISH_CHOCH": f"Bullish CHoCH menembus LH ${ref_sh:.2f} (perubahan karakter struktur ke naik).",
            "BEARISH_BOS": f"Bearish BOS terkonfirmasi di bawah swing low ${ref_sl:.2f} (kelanjutan struktur turun).",
            "BEARISH_CHOCH": f"Bearish CHoCH menembus HL ${ref_sl:.2f} (perubahan karakter struktur ke turun).",
            "CONSOLIDATION": f"Struktur SMC {struct_bias} bergerak di antara SL ${ref_sl:.2f} dan SH ${ref_sh:.2f}.",
        }
        return {
            "event": event,
            "structure_bias": struct_bias,
            "last_swing_high": ref_sh,
            "last_swing_low": ref_sl,
            "break_level": break_level,
            "events": filtered_events,
            "summary": summary_map.get(event, ""),
        }

    @staticmethod
    def _detect_order_blocks(
        candles: List[Dict[str, Any]],
        current_price: float,
        atr_14: float,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Detects unmitigated Bullish & Bearish Institutional Order Blocks backed by ATR displacement."""
        recent = candles[-90:] if len(candles) > 90 else candles
        n = len(recent)
        bullish_obs: List[Dict[str, Any]] = []
        bearish_obs: List[Dict[str, Any]] = []
        if n < 6:
            return {"bullish_obs": bullish_obs, "bearish_obs": bearish_obs}

        disp_min = max(1.20, atr_14 * 1.05)

        for i in range(1, n - 3):
            o_i, h_i, l_i, c_i = float(recent[i]["open"]), float(recent[i]["high"]), float(recent[i]["low"]), float(recent[i]["close"])
            body_i = abs(c_i - o_i)
            loc_hi = max(float(recent[m]["high"]) for m in range(max(0, i - 2), i + 1))
            loc_lo = min(float(recent[m]["low"]) for m in range(max(0, i - 2), i + 1))

            # Candidate Bullish OB: bearish/small base candle right before strong bullish displacement
            if c_i < o_i or body_i <= max(0.35, atr_14 * 0.25):
                for j in range(i + 1, min(i + 3, n)):
                    disp = float(recent[j]["close"]) - float(recent[j]["open"])
                    if disp >= disp_min and float(recent[j]["close"]) > max(h_i, loc_hi - 0.15):
                        mid = round((l_i + h_i) / 2.0, 2)
                        half_sp = min(2.40, max(0.55, (h_i - l_i) * 0.5), max(0.95, atr_14 * 0.22))
                        z_low = round(max(l_i, mid - half_sp), 2)
                        z_high = round(min(h_i, mid + half_sp), 2)
                        if z_high <= z_low:
                            z_low, z_high = round(mid - 0.55, 2), round(mid + 0.55, 2)
                        z_mid = round((z_low + z_high) / 2.0, 2)

                        # Check strictly through live bar n-1: no close break, no stop-hunt wick below l_i, <2 deep mid mitigations
                        later = recent[j + 1 : n]
                        broken = any(
                            float(b["close"]) < z_low or float(b["low"]) < l_i - 0.25
                            for b in later
                        )
                        deep_mit = sum(1 for b in later if float(b["low"]) <= z_mid)
                        dist_p = round(abs(current_price - z_mid) * 10.0, 1)
                        if not broken and deep_mit < 2 and z_high < current_price - 0.20 and 15.0 <= dist_p <= 520.0:
                            bullish_obs.append({
                                "price": z_mid,
                                "low": z_low,
                                "high": z_high,
                                "displacement_atr": round(disp / max(0.5, atr_14), 2),
                                "distance_pips": dist_p,
                                "zone_type": "SMC_OB",
                                "start_ts": TechnicalCalculator._to_unix_sec(recent[i]["timestamp"]),
                            })
                        break

            # Candidate Bearish OB: bullish/small base candle right before strong bearish displacement
            if c_i > o_i or body_i <= max(0.35, atr_14 * 0.25):
                for j in range(i + 1, min(i + 3, n)):
                    disp = float(recent[j]["open"]) - float(recent[j]["close"])
                    if disp >= disp_min and float(recent[j]["close"]) < min(l_i, loc_lo + 0.15):
                        mid = round((l_i + h_i) / 2.0, 2)
                        half_sp = min(2.40, max(0.55, (h_i - l_i) * 0.5), max(0.95, atr_14 * 0.22))
                        z_low = round(max(l_i, mid - half_sp), 2)
                        z_high = round(min(h_i, mid + half_sp), 2)
                        if z_high <= z_low:
                            z_low, z_high = round(mid - 0.55, 2), round(mid + 0.55, 2)
                        z_mid = round((z_low + z_high) / 2.0, 2)

                        later = recent[j + 1 : n]
                        broken = any(
                            float(b["close"]) > z_high or float(b["high"]) > h_i + 0.25
                            for b in later
                        )
                        deep_mit = sum(1 for b in later if float(b["high"]) >= z_mid)
                        dist_p = round(abs(z_mid - current_price) * 10.0, 1)
                        if not broken and deep_mit < 2 and z_low > current_price + 0.20 and 15.0 <= dist_p <= 520.0:
                            bearish_obs.append({
                                "price": z_mid,
                                "low": z_low,
                                "high": z_high,
                                "displacement_atr": round(disp / max(0.5, atr_14), 2),
                                "distance_pips": dist_p,
                                "zone_type": "SMC_OB",
                                "start_ts": TechnicalCalculator._to_unix_sec(recent[i]["timestamp"]),
                            })
                        break

        def _dedup_obs(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            items.sort(key=lambda z: (-z["start_ts"], -z["displacement_atr"]))
            kept: List[Dict[str, Any]] = []
            for item in items:
                if all(abs(item["price"] - k["price"]) >= 2.00 for k in kept):
                    kept.append(item)
            kept.sort(key=lambda z: (z["distance_pips"] < 35.0, -z["displacement_atr"], z["distance_pips"]))
            return kept[:4]

        return {"bullish_obs": _dedup_obs(bullish_obs), "bearish_obs": _dedup_obs(bearish_obs)}

    @staticmethod
    def _detect_fvg(
        candles: List[Dict[str, Any]],
        current_price: float,
        atr_14: float,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Detects genuinely unfilled 3-candle ICT Fair Value Gaps (imbalance zones)."""
        recent = candles[-80:] if len(candles) > 80 else candles
        n = len(recent)
        bullish_fvgs: List[Dict[str, Any]] = []
        bearish_fvgs: List[Dict[str, Any]] = []
        if n < 5:
            return {"bullish_fvgs": bullish_fvgs, "bearish_fvgs": bearish_fvgs}

        min_gap = max(0.40, atr_14 * 0.14)
        for i in range(2, n):
            c0_h = float(recent[i - 2]["high"])
            c0_l = float(recent[i - 2]["low"])
            c2_h = float(recent[i]["high"])
            c2_l = float(recent[i]["low"])

            # Bullish FVG: unfilled gap between candle[i-2].high and candle[i].low
            if c2_l - c0_h >= min_gap:
                gap = c2_l - c0_h
                mid = round((c0_h + c2_l) / 2.0, 2)
                later = recent[i + 1 : n]
                filled = any(
                    float(b["low"]) <= c0_h + gap * 0.25 or float(b["close"]) < mid
                    for b in later
                )
                dist_p = round(abs(current_price - mid) * 10.0, 1)
                if not filled and c2_l < current_price - 0.10 and 15.0 <= dist_p <= 520.0:
                    bullish_fvgs.append({
                        "price": mid,
                        "low": round(c0_h, 2),
                        "high": round(c2_l, 2),
                        "gap_pips": round(gap * 10.0, 1),
                        "distance_pips": dist_p,
                        "zone_type": "SMC_FVG",
                        "start_ts": TechnicalCalculator._to_unix_sec(recent[i - 2]["timestamp"]),
                    })

            # Bearish FVG: unfilled gap between candle[i].high and candle[i-2].low
            if c0_l - c2_h >= min_gap:
                gap = c0_l - c2_h
                mid = round((c2_h + c0_l) / 2.0, 2)
                later = recent[i + 1 : n]
                filled = any(
                    float(b["high"]) >= c0_l - gap * 0.25 or float(b["close"]) > mid
                    for b in later
                )
                dist_p = round(abs(mid - current_price) * 10.0, 1)
                if not filled and c2_h > current_price + 0.10 and 15.0 <= dist_p <= 520.0:
                    bearish_fvgs.append({
                        "price": mid,
                        "low": round(c2_h, 2),
                        "high": round(c0_l, 2),
                        "gap_pips": round(gap * 10.0, 1),
                        "distance_pips": dist_p,
                        "zone_type": "SMC_FVG",
                        "start_ts": TechnicalCalculator._to_unix_sec(recent[i - 2]["timestamp"]),
                    })

        bullish_fvgs.sort(key=lambda z: z["distance_pips"])
        bearish_fvgs.sort(key=lambda z: z["distance_pips"])
        return {"bullish_fvgs": bullish_fvgs[:4], "bearish_fvgs": bearish_fvgs[:4]}

    @staticmethod
    def _detect_liquidity_and_sweeps(
        candles: List[Dict[str, Any]],
        current_price: float,
        atr_14: float,
    ) -> Dict[str, Any]:
        """Detects Buy-Side (EQH/BSL) & Sell-Side (EQL/SSL) Liquidity Pools, EQL/EQH/BSL/SSL brackets & Liquidity Sweeps."""
        recent_all = candles[-110:] if len(candles) > 110 else candles
        recent = recent_all[-80:] if len(recent_all) > 80 else recent_all
        n = len(recent)
        if n < 12:
            return {
                "bsl_pools": [],
                "ssl_pools": [],
                "sweep_signal": "NONE",
                "sweep_price": None,
                "brackets": [],
            }

        tol = max(0.75, atr_14 * 0.22)
        hi_pts: List[float] = []
        lo_pts: List[float] = []
        for i in range(2, n - 4):
            h = float(recent[i]["high"])
            l = float(recent[i]["low"])
            if h >= float(recent[i - 1]["high"]) and h >= float(recent[i + 1]["high"]) and h > current_price:
                hi_pts.append(round(h, 2))
            if l <= float(recent[i - 1]["low"]) and l <= float(recent[i + 1]["low"]) and l < current_price:
                lo_pts.append(round(l, 2))

        def _find_eq_pools(pts: List[float]) -> List[float]:
            pts_s = sorted(pts)
            pools: List[float] = []
            for idx, p in enumerate(pts_s):
                cluster = [q for q in pts_s if abs(q - p) <= tol]
                if len(cluster) >= 2:
                    avg = round(sum(cluster) / len(cluster), 2)
                    if not pools or all(abs(avg - ex) > tol for ex in pools):
                        pools.append(avg)
            return pools

        bsl_pools = sorted([p for p in _find_eq_pools(hi_pts) if p > current_price])[:3]
        ssl_pools = sorted([p for p in _find_eq_pools(lo_pts) if p < current_price], reverse=True)[:3]

        # Build time-anchored liquidity brackets (EQL, EQH, BUY SIDE LIQUIDITY, SELL SIDE LIQUIDITY)
        brackets: List[Dict[str, Any]] = []
        n_all = len(recent_all)
        win_l = 2
        swing_hi_pts: List[Tuple[int, float, int]] = []
        swing_lo_pts: List[Tuple[int, float, int]] = []
        for i in range(win_l, n_all - win_l):
            h = float(recent_all[i]["high"])
            l = float(recent_all[i]["low"])
            ts_i = TechnicalCalculator._to_unix_sec(recent_all[i]["timestamp"])
            if all(h >= float(recent_all[j]["high"]) for j in range(i - win_l, i + win_l + 1) if j != i):
                swing_hi_pts.append((i, round(h, 2), ts_i))
            if all(l <= float(recent_all[j]["low"]) for j in range(i - win_l, i + win_l + 1) if j != i):
                swing_lo_pts.append((i, round(l, 2), ts_i))

        eq_tol = max(0.85, atr_14 * 0.25)
        eql_price: Optional[float] = None
        for idx2 in range(len(swing_lo_pts) - 1, 0, -1):
            i2, p2, ts2 = swing_lo_pts[idx2]
            found_pair = False
            for idx1 in range(idx2 - 1, -1, -1):
                i1, p1, ts1 = swing_lo_pts[idx1]
                span_b = i2 - i1
                if span_b < 4:
                    continue
                if span_b > 45:
                    break
                if abs(p1 - p2) <= eq_tol:
                    min_between = min(float(recent_all[m]["close"]) for m in range(i1 + 1, i2))
                    if min_between >= min(p1, p2) - atr_14 * 0.6:
                        eql_price = round(min(p1, p2), 2)
                        brackets.append({
                            "type": "EQL",
                            "bias": "BULLISH",
                            "price": eql_price,
                            "from_ts": ts1,
                            "to_ts": ts2,
                            "side": "below",
                            "extend_right": False,
                        })
                        found_pair = True
                        break
            if found_pair:
                break

        eqh_price: Optional[float] = None
        for idx2 in range(len(swing_hi_pts) - 1, 0, -1):
            i2, p2, ts2 = swing_hi_pts[idx2]
            found_pair = False
            for idx1 in range(idx2 - 1, -1, -1):
                i1, p1, ts1 = swing_hi_pts[idx1]
                span_b = i2 - i1
                if span_b < 4:
                    continue
                if span_b > 45:
                    break
                if abs(p1 - p2) <= eq_tol:
                    max_between = max(float(recent_all[m]["close"]) for m in range(i1 + 1, i2))
                    if max_between <= max(p1, p2) + atr_14 * 0.6:
                        eqh_price = round(max(p1, p2), 2)
                        brackets.append({
                            "type": "EQH",
                            "bias": "BEARISH",
                            "price": eqh_price,
                            "from_ts": ts1,
                            "to_ts": ts2,
                            "side": "above",
                            "extend_right": False,
                        })
                        found_pair = True
                        break
            if found_pair:
                break

        look_start = max(0, n_all - 75)
        look_end = max(look_start + 3, n_all - 5)
        last_ts = TechnicalCalculator._to_unix_sec(recent_all[-1]["timestamp"])

        hi_cands = [pt for pt in swing_hi_pts if look_start <= pt[0] < look_end]
        if not hi_cands and look_end > look_start:
            best_hi_i = max(range(look_start, look_end), key=lambda idx: float(recent_all[idx]["high"]))
            hi_cands = [(best_hi_i, round(float(recent_all[best_hi_i]["high"]), 2), TechnicalCalculator._to_unix_sec(recent_all[best_hi_i]["timestamp"]))]
        if hi_cands:
            bsl_idx, bsl_p, bsl_ts = max(hi_cands, key=lambda x: x[1])
            if eqh_price is None or abs(bsl_p - eqh_price) > 0.35:
                to_ts_bsl = last_ts
                ext_bsl = True
                for k in range(bsl_idx + 2, n_all):
                    if float(recent_all[k]["high"]) > bsl_p + 0.10:
                        to_ts_bsl = TechnicalCalculator._to_unix_sec(recent_all[k]["timestamp"])
                        ext_bsl = False
                        break
                brackets.append({
                    "type": "BUY SIDE LIQUIDITY",
                    "bias": "BEARISH",
                    "price": bsl_p,
                    "from_ts": bsl_ts,
                    "to_ts": to_ts_bsl,
                    "side": "above",
                    "extend_right": ext_bsl,
                })

        lo_cands = [pt for pt in swing_lo_pts if look_start <= pt[0] < look_end]
        if not lo_cands and look_end > look_start:
            best_lo_i = min(range(look_start, look_end), key=lambda idx: float(recent_all[idx]["low"]))
            lo_cands = [(best_lo_i, round(float(recent_all[best_lo_i]["low"]), 2), TechnicalCalculator._to_unix_sec(recent_all[best_lo_i]["timestamp"]))]
        if lo_cands:
            ssl_idx, ssl_p, ssl_ts = min(lo_cands, key=lambda x: x[1])
            if eql_price is None or abs(ssl_p - eql_price) > 0.35:
                to_ts_ssl = last_ts
                ext_ssl = True
                for k in range(ssl_idx + 2, n_all):
                    if float(recent_all[k]["low"]) < ssl_p - 0.10:
                        to_ts_ssl = TechnicalCalculator._to_unix_sec(recent_all[k]["timestamp"])
                        ext_ssl = False
                        break
                brackets.append({
                    "type": "SELL SIDE LIQUIDITY",
                    "bias": "BULLISH",
                    "price": ssl_p,
                    "from_ts": ssl_ts,
                    "to_ts": to_ts_ssl,
                    "side": "below",
                    "extend_right": ext_ssl,
                })

        # Check recent 6 bars for crisp liquidity sweep & reclaim
        sweep_signal = "NONE"
        sweep_price: Optional[float] = None
        for k in range(max(6, n - 6), n):
            lookback_bars = recent[max(0, k - 20):k]
            if not lookback_bars:
                continue
            prior_lo = min(float(b["low"]) for b in lookback_bars)
            prior_hi = max(float(b["high"]) for b in lookback_bars)
            bo, bh, bl, bc = float(recent[k]["open"]), float(recent[k]["high"]), float(recent[k]["low"]), float(recent[k]["close"])
            rng = max(0.01, bh - bl)
            lo_wick = min(bo, bc) - bl
            hi_wick = bh - max(bo, bc)
            if bl < prior_lo - 0.25 and bc > prior_lo and lo_wick >= rng * 0.35:
                sweep_signal = "BULLISH_SSL_SWEEP"
                sweep_price = round(bl, 2)
            elif bh > prior_hi + 0.25 and bc < prior_hi and hi_wick >= rng * 0.35:
                sweep_signal = "BEARISH_BSL_SWEEP"
                sweep_price = round(bh, 2)

        return {
            "bsl_pools": bsl_pools,
            "ssl_pools": ssl_pools,
            "sweep_signal": sweep_signal,
            "sweep_price": sweep_price,
            "brackets": brackets,
        }

    @staticmethod
    def _detect_premium_discount_ote(
        candles: List[Dict[str, Any]],
        current_price: float,
    ) -> Dict[str, Any]:
        """Computes Dealing Range Premium/Discount percentile and Fibonacci OTE (0.618-0.786) pullback zones."""
        recent = candles[-48:] if len(candles) > 48 else candles
        if not recent:
            return {"zone": "EQUILIBRIUM", "range_pct": 50.0, "bullish_ote": None, "bearish_ote": None}
        dr_high = round(max(float(c["high"]) for c in recent), 2)
        dr_low = round(min(float(c["low"]) for c in recent), 2)
        span = max(0.50, dr_high - dr_low)
        pct = round(max(0.0, min(100.0, ((current_price - dr_low) / span) * 100.0)), 1)
        zone = "DISCOUNT" if pct <= 45.0 else ("PREMIUM" if pct >= 55.0 else "EQUILIBRIUM")

        # Bullish OTE (discount pullback inside bull impulse: 0.618..0.786 down from dr_high)
        b_high = round(dr_high - 0.618 * span, 2)
        b_sweet = round(dr_high - 0.705 * span, 2)
        b_low = round(dr_high - 0.786 * span, 2)
        # Bearish OTE (premium pullback inside bear impulse: 0.618..0.786 up from dr_low)
        s_low = round(dr_low + 0.618 * span, 2)
        s_sweet = round(dr_low + 0.705 * span, 2)
        s_high = round(dr_low + 0.786 * span, 2)

        dr_start_ts = TechnicalCalculator._to_unix_sec(recent[0]["timestamp"])
        return {
            "dealing_high": dr_high,
            "dealing_low": dr_low,
            "range_pct": pct,
            "zone": zone,
            "bullish_ote": {"low": b_low, "price": b_sweet, "high": b_high, "zone_type": "FIB_OTE", "start_ts": dr_start_ts},
            "bearish_ote": {"low": s_low, "price": s_sweet, "high": s_high, "zone_type": "FIB_OTE", "start_ts": dr_start_ts},
        }

    @staticmethod
    def _detect_mmxm_model(
        candles: List[Dict[str, Any]],
        smc: Dict[str, Any],
        liquidity: Dict[str, Any],
        pd_zone: Dict[str, Any],
        obs: Dict[str, List[Dict[str, Any]]],
        fvgs: Dict[str, List[Dict[str, Any]]],
    ) -> Dict[str, Any]:
        """Classifies ICT Market Maker Buy Model (MMBM) vs Market Maker Sell Model (MMSM)."""
        smc_ev = str(smc.get("event", "CONSOLIDATION"))
        struct_bias = str(smc.get("structure_bias", "SIDEWAYS"))
        sweep = str(liquidity.get("sweep_signal", "NONE"))
        pd_label = str(pd_zone.get("zone", "EQUILIBRIUM"))
        bsl = liquidity.get("bsl_pools") or []
        ssl = liquidity.get("ssl_pools") or []

        model = "NEUTRAL"
        phase = "CONSOLIDATION_ORIGINAL"
        bias = "NEUTRAL"
        draw_target = pd_zone.get("dealing_high") if struct_bias == "BULLISH" else pd_zone.get("dealing_low")

        if sweep == "BULLISH_SSL_SWEEP" or (
            smc_ev in ("BULLISH_CHOCH", "BULLISH_BOS") and (pd_label in ("DISCOUNT", "EQUILIBRIUM") or bool(obs.get("bullish_obs")))
        ):
            model = "MMBM"
            bias = "BULLISH"
            phase = "MMBM_SMR_REVERSAL" if (sweep == "BULLISH_SSL_SWEEP" or smc_ev == "BULLISH_CHOCH") else "MMBM_EXPANSION"
            draw_target = bsl[0] if bsl else pd_zone.get("dealing_high")
            note = f"Market Maker Buy Model ({phase}): target likuiditas atas (BSL) ${draw_target:.2f}." if draw_target else f"MMBM ({phase}) aktif."
        elif sweep == "BEARISH_BSL_SWEEP" or (
            smc_ev in ("BEARISH_CHOCH", "BEARISH_BOS") and (pd_label in ("PREMIUM", "EQUILIBRIUM") or bool(obs.get("bearish_obs")))
        ):
            model = "MMSM"
            bias = "BEARISH"
            phase = "MMSM_SMR_REVERSAL" if (sweep == "BEARISH_BSL_SWEEP" or smc_ev == "BEARISH_CHOCH") else "MMSM_EXPANSION"
            draw_target = ssl[0] if ssl else pd_zone.get("dealing_low")
            note = f"Market Maker Sell Model ({phase}): target likuiditas bawah (SSL) ${draw_target:.2f}." if draw_target else f"MMSM ({phase}) aktif."
        elif struct_bias == "BULLISH" and len(obs.get("bullish_obs") or []) + len(fvgs.get("bullish_fvgs") or []) > 0:
            model, phase, bias = "MMBM", "MMBM_REACCUMULATION", "BULLISH"
            draw_target = bsl[0] if bsl else pd_zone.get("dealing_high")
            note = f"MMBM Re-Accumulation aktif menuju BSL ${draw_target:.2f}." if draw_target else "MMBM Re-Accumulation aktif."
        elif struct_bias == "BEARISH" and len(obs.get("bearish_obs") or []) + len(fvgs.get("bearish_fvgs") or []) > 0:
            model, phase, bias = "MMSM", "MMSM_REDISTRIBUTION", "BEARISH"
            draw_target = ssl[0] if ssl else pd_zone.get("dealing_low")
            note = f"MMSM Re-Distribution aktif menuju SSL ${draw_target:.2f}." if draw_target else "MMSM Re-Distribution aktif."
        else:
            note = "Fase akumulasi/konsolidasi original MMXM — menunggu Smart Money Reversal / sweep likuiditas."

        return {
            "model": model,
            "phase": phase,
            "bias": bias,
            "draw_on_liquidity": draw_target,
            "note": note,
        }

    @staticmethod
    def _calculate_macd_vwap_divergence(
        candles: List[Dict[str, Any]],
        closes: List[float],
        latest_price: float,
    ) -> Dict[str, Any]:
        """Computes MACD(12,26,9), Session VWAP, RSI(14) Regular Divergence & Psychological Round SNR."""
        # Psychological XAU $25/$50 round levels around live spot
        step = 25.0
        base_r = (latest_price // step) * step
        psych_sup = round(base_r if base_r < latest_price - 1.0 else base_r - step, 2)
        psych_res = round(base_r + step if (base_r + step) > latest_price + 1.0 else base_r + 2 * step, 2)

        # Session VWAP across latest 24 bars
        vwap_bars = candles[-24:] if len(candles) >= 24 else candles
        pv_sum = 0.0
        v_sum = 0.0
        for b in vwap_bars:
            tp = (float(b["high"]) + float(b["low"]) + float(b["close"])) / 3.0
            vol = max(1.0, float(b.get("volume") or 1.0))
            pv_sum += tp * vol
            v_sum += vol
        vwap = round(pv_sum / v_sum, 2) if v_sum > 0 else latest_price
        price_vs_vwap = "ABOVE" if latest_price > vwap + 0.30 else ("BELOW" if latest_price < vwap - 0.30 else "AT")

        # MACD (12, 26, 9)
        macd_val, sig_val, hist_val, macd_bias = 0.0, 0.0, 0.0, "NEUTRAL"
        if len(closes) >= 28:
            def _ema_series(vals: List[float], span: int) -> List[float]:
                k = 2.0 / (span + 1.0)
                cur = sum(vals[:span]) / span
                out = [cur] * span
                for v in vals[span:]:
                    cur = (v * k) + (cur * (1.0 - k))
                    out.append(cur)
                return out

            e12 = _ema_series(closes, 12)
            e26 = _ema_series(closes, 26)
            macd_line = [e12[i] - e26[i] for i in range(len(closes))]
            sig_line = _ema_series(macd_line[25:], 9)
            macd_val = round(macd_line[-1], 2)
            sig_val = round(sig_line[-1], 2)
            hist_val = round(macd_val - sig_val, 2)
            if macd_val > sig_val and hist_val > 0:
                macd_bias = "BULLISH"
            elif macd_val < sig_val and hist_val < 0:
                macd_bias = "BEARISH"

        # RSI(14) Regular Divergence over last 35 bars
        rsi_div = "NONE"
        if len(candles) >= 35 and len(closes) >= 35:
            rsi_series: List[Tuple[int, float, float, float]] = []
            start_idx = max(15, len(closes) - 35)
            for idx in range(start_idx, len(closes)):
                r_val, _ = TechnicalCalculator._calculate_rsi(closes[:idx + 1], period=14)
                if r_val is not None:
                    rsi_series.append((idx, float(candles[idx]["low"]), float(candles[idx]["high"]), r_val))
            if len(rsi_series) >= 12:
                half = len(rsi_series) // 2
                first_half, second_half = rsi_series[:half], rsi_series[half:]
                p_low1 = min(first_half, key=lambda x: x[1])
                p_low2 = min(second_half, key=lambda x: x[1])
                p_high1 = max(first_half, key=lambda x: x[2])
                p_high2 = max(second_half, key=lambda x: x[2])
                if p_low2[1] < p_low1[1] - 0.60 and p_low2[3] > p_low1[3] + 2.5 and p_low2[3] <= 44.0:
                    rsi_div = "BULLISH_DIVERGENCE"
                elif p_high2[2] > p_high1[2] + 0.60 and p_high2[3] < p_high1[3] - 2.5 and p_high2[3] >= 56.0:
                    rsi_div = "BEARISH_DIVERGENCE"

        return {
            "macd": macd_val,
            "macd_signal": sig_val,
            "macd_hist": hist_val,
            "macd_bias": macd_bias,
            "vwap": vwap,
            "price_vs_vwap": price_vs_vwap,
            "rsi_divergence": rsi_div,
            "psych_support": psych_sup,
            "psych_resistance": psych_res,
        }

    @staticmethod
    def _calculate_pivot_points(candles: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Computes authentic UTC Daily Classic Floor Pivot Points (P, R1, R2, S1, S2) from the prior completed UTC session."""
        if not candles:
            return {}
        if len(candles) == 1:
            ref = candles
        else:
            ts_last = TechnicalCalculator._to_unix_sec(candles[-1]["timestamp"])
            ts_prev = TechnicalCalculator._to_unix_sec(candles[-2]["timestamp"])
            dt_sec = max(60, ts_last - ts_prev)
            if dt_sec >= 43200:
                ref = [candles[-2]]
            else:
                latest_day = datetime.fromtimestamp(ts_last, tz=timezone.utc).date()
                by_day: Dict[Any, List[Dict[str, Any]]] = {}
                for c in candles[:-1]:
                    c_ts = TechnicalCalculator._to_unix_sec(c["timestamp"])
                    if c_ts <= 0:
                        continue
                    c_day = datetime.fromtimestamp(c_ts, tz=timezone.utc).date()
                    if c_day < latest_day:
                        by_day.setdefault(c_day, []).append(c)
                if by_day and len(by_day[max(by_day.keys())]) >= 2:
                    ref = by_day[max(by_day.keys())]
                else:
                    bars_per_day = min(len(candles) - 1, max(6, int(round(86400.0 / dt_sec))))
                    ref = candles[-bars_per_day - 1 : -1] or candles[:-1]

        p_high = max(float(c["high"]) for c in ref)
        p_low = min(float(c["low"]) for c in ref)
        p_close = float(ref[-1]["close"])
        pivot = (p_high + p_low + p_close) / 3.0
        r1 = (2.0 * pivot) - p_low
        s1 = (2.0 * pivot) - p_high
        r2 = pivot + (p_high - p_low)
        s2 = pivot - (p_high - p_low)
        return {
            "pivot": round(pivot, 2),
            "r1": round(r1, 2),
            "r2": round(r2, 2),
            "s1": round(s1, 2),
            "s2": round(s2, 2),
            "start_ts": TechnicalCalculator._to_unix_sec(ref[0]["timestamp"]),
        }

    @staticmethod
    def _calculate_bollinger_and_stochastic(
        candles: List[Dict[str, Any]],
        closes: List[float],
        latest_price: float,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Computes Bollinger Bands (20, 2.0) and Stochastic Oscillator (14, 3)."""
        bb_window = closes[-20:] if len(closes) >= 20 else closes
        mid = sum(bb_window) / max(1, len(bb_window))
        variance = sum((x - mid) ** 2 for x in bb_window) / max(1, len(bb_window))
        std = math.sqrt(variance)
        upper = round(mid + 2.0 * std, 2)
        lower = round(mid - 2.0 * std, 2)
        middle = round(mid, 2)
        bw_pct = round(((upper - lower) / mid) * 100.0, 2) if mid > 0 else 0.0

        if latest_price >= upper - 0.60:
            bb_pos = "UPPER_BAND"
        elif latest_price <= lower + 0.60:
            bb_pos = "LOWER_BAND"
        elif bw_pct <= 0.45:
            bb_pos = "SQUEEZE"
        else:
            bb_pos = "MIDDLE"

        bb_out = {
            "upper": upper,
            "middle": middle,
            "lower": lower,
            "bandwidth_pct": bw_pct,
            "position": bb_pos,
        }

        # Stochastic (14, 3)
        k_vals: List[float] = []
        if len(candles) >= 14:
            start_idx = max(13, len(candles) - 6)
            for idx in range(start_idx, len(candles)):
                sub = candles[idx - 13 : idx + 1]
                hh = max(float(b["high"]) for b in sub)
                ll = min(float(b["low"]) for b in sub)
                cl = float(sub[-1]["close"])
                span = max(0.01, hh - ll)
                k_vals.append(((cl - ll) / span) * 100.0)
        k = round(k_vals[-1], 1) if k_vals else 50.0
        d = round(sum(k_vals[-3:]) / len(k_vals[-3:]), 1) if k_vals else 50.0

        if k <= 26.0 and k > d:
            stoch_sig = "OVERSOLD_BULL_CROSS"
        elif k >= 74.0 and k < d:
            stoch_sig = "OVERBOUGHT_BEAR_CROSS"
        elif k <= 22.0:
            stoch_sig = "OVERSOLD"
        elif k >= 78.0:
            stoch_sig = "OVERBOUGHT"
        else:
            stoch_sig = "NEUTRAL"

        stoch_out = {"k": k, "d": d, "signal": stoch_sig}
        return bb_out, stoch_out

    @staticmethod
    def _detect_chart_pattern(
        candles: List[Dict[str, Any]],
        atr_14: float,
        price_action: str,
    ) -> Dict[str, Any]:
        """Detects classic price-action chart patterns: Double Bottom/Top, Break & Retest, Engulfing/Pinbar."""
        recent = candles[-65:] if len(candles) > 65 else candles
        n = len(recent)
        if n < 10:
            return {"pattern": "CONSOLIDATION", "bias": "NEUTRAL", "level": None, "note": "Belum ada pola dominan."}

        win = 2
        peaks: List[Tuple[int, float]] = []
        valleys: List[Tuple[int, float]] = []
        for i in range(win, n - win):
            h = float(recent[i]["high"])
            l = float(recent[i]["low"])
            if all(h >= float(recent[j]["high"]) for j in range(i - win, i + win + 1) if j != i):
                peaks.append((i, round(h, 2)))
            if all(l <= float(recent[j]["low"]) for j in range(i - win, i + win + 1) if j != i):
                valleys.append((i, round(l, 2)))

        last_c = float(recent[-1]["close"])
        tol = max(0.95, atr_14 * 0.28)

        # Double Bottom (W) — active only while actionable near base/neckline (not already extended 1.8*ATR past neckline)
        if len(valleys) >= 2:
            i1, l1 = valleys[-2]
            i2, l2 = valleys[-1]
            if 4 <= (i2 - i1) <= 40 and abs(l1 - l2) <= tol and n - 1 - i2 <= 16:
                mid_hi = max(float(recent[m]["high"]) for m in range(i1 + 1, i2))
                base_lo = min(l1, l2)
                if mid_hi - base_lo >= max(1.5, atr_14 * 0.65) and (base_lo - 0.5) <= last_c <= (mid_hi + atr_14 * 1.8):
                    return {
                        "pattern": "DOUBLE_BOTTOM",
                        "bias": "BULLISH",
                        "level": round(base_lo, 2),
                        "note": f"Pola Double Bottom (W) terbentuk di ${base_lo:.2f} dengan pantulan menuju neckline ${mid_hi:.2f}.",
                    }

        # Double Top (M) — active only while actionable near top/neckline
        if len(peaks) >= 2:
            i1, h1 = peaks[-2]
            i2, h2 = peaks[-1]
            if 4 <= (i2 - i1) <= 40 and abs(h1 - h2) <= tol and n - 1 - i2 <= 16:
                mid_lo = min(float(recent[m]["low"]) for m in range(i1 + 1, i2))
                top_hi = max(h1, h2)
                if top_hi - mid_lo >= max(1.5, atr_14 * 0.65) and (mid_lo - atr_14 * 1.8) <= last_c <= (top_hi + 0.5):
                    return {
                        "pattern": "DOUBLE_TOP",
                        "bias": "BEARISH",
                        "level": round(top_hi, 2),
                        "note": f"Pola Double Top (M) terbentuk di ${top_hi:.2f} dengan tekanan menuju neckline ${mid_lo:.2f}.",
                    }

        # Break & Retest (RBS / SBR)
        band = max(0.75, atr_14 * 0.42)
        for _, p_h in reversed(peaks[:-1]):
            if abs(last_c - p_h) <= band and float(recent[-1]["close"]) >= float(recent[-1]["open"]):
                return {
                    "pattern": "BREAK_AND_RETEST_BULL",
                    "bias": "BULLISH",
                    "level": p_h,
                    "note": f"Break & Retest Bullish: resistance lama ${p_h:.2f} kini diuji kembali sebagai Support (Flip RBS).",
                }
        for _, p_l in reversed(valleys[:-1]):
            if abs(last_c - p_l) <= band and float(recent[-1]["close"]) <= float(recent[-1]["open"]):
                return {
                    "pattern": "BREAK_AND_RETEST_BEAR",
                    "bias": "BEARISH",
                    "level": p_l,
                    "note": f"Break & Retest Bearish: support lama ${p_l:.2f} kini menjadi Resistance (Flip SBR).",
                }

        if price_action in ("BULLISH_ENGULFING", "BULLISH_REJECTION", "BULLISH_IMPULSE"):
            return {
                "pattern": price_action,
                "bias": "BULLISH",
                "level": round(last_c, 2),
                "note": f"Konfirmasi candlestick {price_action.replace('_', ' ').title()} aktif mendorong buyer.",
            }
        if price_action in ("BEARISH_ENGULFING", "BEARISH_REJECTION", "BEARISH_IMPULSE"):
            return {
                "pattern": price_action,
                "bias": "BEARISH",
                "level": round(last_c, 2),
                "note": f"Konfirmasi candlestick {price_action.replace('_', ' ').title()} aktif menekan seller.",
            }

        return {"pattern": "CONSOLIDATION", "bias": "NEUTRAL", "level": None, "note": "Harga berkonsolidasi di dalam range."}

    @staticmethod
    def _analyze_all_zones_for_entry(
        candles: List[Dict[str, Any]],
        latest_price: float,
        atr_14: float,
        ema_9: Optional[float],
        ema_21: Optional[float],
        sma_20: Optional[float],
        sma_50: Optional[float],
        rsi_14: Optional[float],
        trend_direction: str,
        price_action: str,
        structural_demands: List[Dict[str, Any]],
        structural_supplies: List[Dict[str, Any]],
        order_blocks: Dict[str, List[Dict[str, Any]]],
        fair_value_gaps: Dict[str, List[Dict[str, Any]]],
        pd_ote: Dict[str, Any],
        smc_structure: Dict[str, Any],
        liquidity: Dict[str, Any],
        mmxm: Dict[str, Any],
        macd_vwap_div: Dict[str, Any],
        pivot_points: Dict[str, Any],
        bollinger_bands: Dict[str, Any],
        stochastic: Dict[str, Any],
        chart_pattern: Dict[str, Any],
        htf_trend: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Evaluates EVERY detected zone across all methodologies (SNR/Flip, Classic Pivots, SMC OB/FVG,
        Fib OTE, Bollinger Bands, EMA/SMA dynamic pullbacks) and builds concrete multi-technical
        ENTRY / SL (locked 30-50p) / TP1 / TP2 plans aligned with HTF trend and closed-candle confirmation.
        """
        # (action, low, high, price, method_tag, base_w, start_ts)
        raw_cands: List[Tuple[str, float, float, float, str, float, int]] = []
        default_ts = TechnicalCalculator._to_unix_sec(candles[max(0, len(candles) - 30)]["timestamp"]) if candles else 0
        ema_ts = TechnicalCalculator._to_unix_sec(candles[max(0, len(candles) - 21)]["timestamp"]) if candles else default_ts

        for z in structural_demands[:4]:
            tag = "Flip RBS" if "FLIP" in str(z.get("zone_type", "")).upper() else "SNR Demand"
            raw_cands.append(("BUY", float(z["low"]), float(z["high"]), float(z["price"]), tag, 2.2, int(z.get("start_ts") or default_ts)))
        for z in structural_supplies[:4]:
            tag = "Flip SBR" if "FLIP" in str(z.get("zone_type", "")).upper() else "SNR Supply"
            raw_cands.append(("SELL", float(z["low"]), float(z["high"]), float(z["price"]), tag, 2.2, int(z.get("start_ts") or default_ts)))

        for z in (order_blocks.get("bullish_obs") or [])[:3]:
            raw_cands.append(("BUY", float(z["low"]), float(z["high"]), float(z["price"]), "SMC OB", 2.4, int(z.get("start_ts") or default_ts)))
        for z in (order_blocks.get("bearish_obs") or [])[:3]:
            raw_cands.append(("SELL", float(z["low"]), float(z["high"]), float(z["price"]), "SMC OB", 2.4, int(z.get("start_ts") or default_ts)))

        for z in (fair_value_gaps.get("bullish_fvgs") or [])[:2]:
            raw_cands.append(("BUY", float(z["low"]), float(z["high"]), float(z["price"]), "FVG", 1.9, int(z.get("start_ts") or default_ts)))
        for z in (fair_value_gaps.get("bearish_fvgs") or [])[:2]:
            raw_cands.append(("SELL", float(z["low"]), float(z["high"]), float(z["price"]), "FVG", 1.9, int(z.get("start_ts") or default_ts)))

        b_ote = pd_ote.get("bullish_ote")
        if isinstance(b_ote, dict) and float(b_ote.get("price", 0)) < latest_price + 1.50:
            raw_cands.append(("BUY", float(b_ote["low"]), float(b_ote["high"]), float(b_ote["price"]), "Fib OTE", 1.8, int(b_ote.get("start_ts") or default_ts)))
        s_ote = pd_ote.get("bearish_ote")
        if isinstance(s_ote, dict) and float(s_ote.get("price", 0)) > latest_price - 1.50:
            raw_cands.append(("SELL", float(s_ote["low"]), float(s_ote["high"]), float(s_ote["price"]), "Fib OTE", 1.8, int(s_ote.get("start_ts") or default_ts)))

        piv_ts = int(pivot_points.get("start_ts") or default_ts)
        for pk, label, side in (("s1", "Pivot S1", "BUY"), ("s2", "Pivot S2", "BUY"), ("r1", "Pivot R1", "SELL"), ("r2", "Pivot R2", "SELL")):
            pv = pivot_points.get(pk)
            if isinstance(pv, (int, float)) and pv > 0:
                if (side == "BUY" and pv <= latest_price + 1.20) or (side == "SELL" and pv >= latest_price - 1.20):
                    raw_cands.append((side, round(pv - 0.60, 2), round(pv + 0.60, 2), round(pv, 2), label, 1.85, piv_ts))

        bb_lo = bollinger_bands.get("lower")
        bb_hi = bollinger_bands.get("upper")
        if isinstance(bb_lo, (int, float)) and bb_lo <= latest_price + 1.20:
            raw_cands.append(("BUY", round(bb_lo - 0.55, 2), round(bb_lo + 0.55, 2), round(bb_lo, 2), "BB Lower", 1.7, default_ts))
        if isinstance(bb_hi, (int, float)) and bb_hi >= latest_price - 1.20:
            raw_cands.append(("SELL", round(bb_hi - 0.55, 2), round(bb_hi + 0.55, 2), round(bb_hi, 2), "BB Upper", 1.7, default_ts))

        ema_aligned_bull = bool(ema_9 and ema_21 and sma_50 and ema_9 > ema_21 > sma_50)
        ema_aligned_bear = bool(ema_9 and ema_21 and sma_50 and ema_9 < ema_21 < sma_50)
        if isinstance(ema_21, (int, float)):
            if ema_aligned_bull and ema_21 < latest_price + 1.00:
                raw_cands.append(("BUY", round(ema_21 - 0.70, 2), round(ema_21 + 0.70, 2), round(ema_21, 2), "EMA 21 Trend", 2.35, ema_ts))
            elif ema_aligned_bear and ema_21 > latest_price - 1.00:
                raw_cands.append(("SELL", round(ema_21 - 0.70, 2), round(ema_21 + 0.70, 2), round(ema_21, 2), "EMA 21 Trend", 2.35, ema_ts))
            elif ema_21 < latest_price - 1.20:
                raw_cands.append(("BUY", round(ema_21 - 0.55, 2), round(ema_21 + 0.55, 2), round(ema_21, 2), "EMA 21", 1.65, default_ts))
            elif ema_21 > latest_price + 1.20:
                raw_cands.append(("SELL", round(ema_21 - 0.55, 2), round(ema_21 + 0.55, 2), round(ema_21, 2), "EMA 21", 1.65, default_ts))
        if isinstance(sma_50, (int, float)):
            if sma_50 < latest_price - 1.50:
                raw_cands.append(("BUY", round(sma_50 - 0.60, 2), round(sma_50 + 0.60, 2), round(sma_50, 2), "SMA 50", 1.60, default_ts))
            elif sma_50 > latest_price + 1.50:
                raw_cands.append(("SELL", round(sma_50 - 0.60, 2), round(sma_50 + 0.60, 2), round(sma_50, 2), "SMA 50", 1.60, default_ts))

        htf_norm = str(htf_trend or "").upper().strip()
        if htf_norm in ("BULLISH", "BEARISH"):
            if htf_norm == trend_direction or trend_direction == "SIDEWAYS":
                eff_trend = htf_norm
            else:
                eff_trend = "CONFLICT"
        else:
            eff_trend = trend_direction if trend_direction in ("BULLISH", "BEARISH") else "SIDEWAYS"

        prev_closed_bar = candles[-2] if candles and len(candles) >= 3 else None

        # Cluster same-side candidates within $2.20 band
        clusters: List[Dict[str, Any]] = []
        for side, lo, hi, pr, tag, wt, st in raw_cands:
            placed = False
            for cl in clusters:
                if cl["action"] == side and abs(pr - cl["avg"]) <= 2.20:
                    cl["items"].append((lo, hi, pr, tag, wt, st))
                    cl["avg"] = sum(x[2] * x[4] for x in cl["items"]) / sum(x[4] for x in cl["items"])
                    placed = True
                    break
            if not placed:
                clusters.append({"action": side, "avg": pr, "items": [(lo, hi, pr, tag, wt, st)]})

        smc_bias = str(smc_structure.get("structure_bias", "SIDEWAYS"))
        mmxm_bias = str(mmxm.get("bias", "NEUTRAL"))
        macd_bias = str(macd_vwap_div.get("macd_bias", "NEUTRAL"))
        vwap_val = macd_vwap_div.get("vwap")
        rsi_div = str(macd_vwap_div.get("rsi_divergence", "NONE"))
        stoch_sig = str(stochastic.get("signal", "NEUTRAL"))
        stoch_k = float(stochastic.get("k", 50.0) or 50.0)
        bb_pos = str(bollinger_bands.get("position", "MIDDLE"))
        pat_name = str(chart_pattern.get("pattern", "CONSOLIDATION"))
        pat_bias = str(chart_pattern.get("bias", "NEUTRAL"))
        sweep_sig = str(liquidity.get("sweep_signal", "NONE"))

        analyzed_buy: List[Dict[str, Any]] = []
        analyzed_sell: List[Dict[str, Any]] = []

        dynamic_only_tags = {"BB Upper", "BB Lower", "EMA 21", "SMA 50"}
        eq_trap_prices: List[float] = (
            [float(p) for p in (liquidity.get("bsl_pools") or [])]
            + [float(p) for p in (liquidity.get("ssl_pools") or [])]
            + [
                float(b["price"])
                for b in (liquidity.get("brackets") or [])
                if b.get("type") in ("EQH", "EQL")
            ]
        )

        for cl in clusters:
            action = cl["action"]
            items = cl["items"]
            mid = round(cl["avg"], 2)
            # Rule A: Reject pure standalone dynamic indicator clusters (BB/EMA/SMA alone are NOT structural zones)
            methods = list(dict.fromkeys(x[3] for x in items))
            if all(m in dynamic_only_tags for m in methods):
                continue

            raw_lo = min(x[0] for x in items)
            raw_hi = max(x[1] for x in items)
            z_low = round(max(mid - 0.85, raw_lo), 2)
            z_high = round(min(mid + 0.85, raw_hi), 2)
            if z_high - z_low < 0.70:
                z_low = round(mid - 0.55, 2)
                z_high = round(mid + 0.55, 2)

            inside_zone = z_low <= latest_price <= z_high
            prev_closed_confirmed = False
            if prev_closed_bar is not None:
                po = float(prev_closed_bar["open"])
                ph = float(prev_closed_bar["high"])
                pl = float(prev_closed_bar["low"])
                pcl = float(prev_closed_bar["close"])
                prng = max(0.05, ph - pl)
                pcpos = (pcl - pl) / prng
                if action == "BUY":
                    prev_closed_confirmed = (
                        pl <= z_high + 0.20
                        and pl >= z_low - 2.80
                        and pcl >= z_low - 0.20
                        and pcl > po
                        and pcpos >= 0.50
                    )
                else:
                    prev_closed_confirmed = (
                        ph >= z_low - 0.20
                        and ph <= z_high + 2.80
                        and pcl <= z_high + 0.20
                        and pcl < po
                        and pcpos <= 0.50
                    )

            # Rule B: Strict directional separation — must either be inside/confirmed at zone or >= 15p away for LIMIT
            if action == "BUY" and (not inside_zone) and (not (prev_closed_confirmed and latest_price <= z_high + 1.20)) and mid > latest_price - 1.50:
                continue
            if action == "SELL" and (not inside_zone) and (not (prev_closed_confirmed and latest_price >= z_low - 1.20)) and mid < latest_price + 1.50:
                continue

            dist_pips = round(abs(mid - latest_price) * 10.0, 1)
            if dist_pips > 480.0:
                continue

            start_ts = min((x[5] for x in items if x[5] > 0), default=default_ts)
            method_w = sum(x[4] for x in items)

            has_inst_backing = any(m in ("SMC OB", "Flip RBS", "Flip SBR", "Fib OTE", "FVG", "EMA 21 Trend") for m in methods)
            aligned_with_trend = (
                (action == "BUY" and (eff_trend == "BULLISH" or (eff_trend not in ("BEARISH", "CONFLICT") and (trend_direction == "BULLISH" or smc_bias == "BULLISH"))))
                or (action == "SELL" and (eff_trend == "BEARISH" or (eff_trend not in ("BULLISH", "CONFLICT") and (trend_direction == "BEARISH" or smc_bias == "BEARISH"))))
            )
            aligned_eff = (action == "BUY" and eff_trend == "BULLISH") or (action == "SELL" and eff_trend == "BEARISH")
            near_eq_trap = any(abs(mid - lp) <= 1.20 for lp in eq_trap_prices) and not any(
                m in ("SMC OB", "Flip RBS", "Flip SBR", "Fib OTE", "EMA 21 Trend") for m in methods
            )

            # Evaluate full multi-technical confirmations for THIS specific zone
            confirmations: List[str] = []
            score = 54.0 + min(18.0, len(methods) * 5.2 + method_w * 0.8)

            if action == "BUY":
                if trend_direction == "BULLISH":
                    score += 7.0
                    confirmations.append("Tren EMA/SMA Bullish")
                elif trend_direction == "BEARISH":
                    score -= 4.0
                if isinstance(rsi_14, (int, float)) and rsi_14 <= 46:
                    score += 5.0
                    confirmations.append(f"RSI({rsi_14:.0f}) area diskon")
                if "OVERSOLD" in stoch_sig or stoch_k <= 32:
                    score += 5.5
                    confirmations.append(f"Stoch({stoch_k:.0f}) Oversold/Cross")
                if macd_bias == "BULLISH" or rsi_div == "BULLISH_DIVERGENCE":
                    score += 4.5
                    confirmations.append("MACD/RSI Div Bullish")
                if bb_pos in ("LOWER_BAND", "SQUEEZE"):
                    score += 4.0
                    confirmations.append(f"Bollinger {bb_pos}")
                if pat_bias == "BULLISH" or str(price_action).startswith("BULLISH"):
                    score += 5.0
                    confirmations.append(f"Pattern {pat_name}")
                if smc_bias == "BULLISH" or mmxm_bias == "BULLISH" or sweep_sig == "BULLISH_SSL_SWEEP":
                    score += 4.5
                    confirmations.append("SMC/MMXM Bullish")
                if isinstance(vwap_val, (int, float)) and mid >= vwap_val - 2.0:
                    score += 2.5
                    confirmations.append("Dekat/Atas VWAP")
            else:
                if trend_direction == "BEARISH":
                    score += 7.0
                    confirmations.append("Tren EMA/SMA Bearish")
                elif trend_direction == "BULLISH":
                    score -= 4.0
                if isinstance(rsi_14, (int, float)) and rsi_14 >= 54:
                    score += 5.0
                    confirmations.append(f"RSI({rsi_14:.0f}) area jenuh")
                if "OVERBOUGHT" in stoch_sig or stoch_k >= 68:
                    score += 5.5
                    confirmations.append(f"Stoch({stoch_k:.0f}) Overbought/Cross")
                if macd_bias == "BEARISH" or rsi_div == "BEARISH_DIVERGENCE":
                    score += 4.5
                    confirmations.append("MACD/RSI Div Bearish")
                if bb_pos in ("UPPER_BAND", "SQUEEZE"):
                    score += 4.0
                    confirmations.append(f"Bollinger {bb_pos}")
                if pat_bias == "BEARISH" or str(price_action).startswith("BEARISH"):
                    score += 5.0
                    confirmations.append(f"Pattern {pat_name}")
                if smc_bias == "BEARISH" or mmxm_bias == "BEARISH" or sweep_sig == "BEARISH_BSL_SWEEP":
                    score += 4.5
                    confirmations.append("SMC/MMXM Bearish")
                if isinstance(vwap_val, (int, float)) and mid <= vwap_val + 2.0:
                    score += 2.5
                    confirmations.append("Dekat/Bawah VWAP")

            if "EMA 21 Trend" in methods:
                score += 6.0
                confirmations.append("Pullback EMA 9/21/50 Trend")

            if 20.0 <= dist_pips <= 280.0:
                score += 4.0
            elif dist_pips <= 18.0:
                score += 3.0

            if near_eq_trap:
                score -= 12.0

            q_score = int(round(max(58.0, min(96.0, score))))

            # Strict Closed-Candle ENTRY NOW Gate (requires closed candle tap + aligned rejection close)
            if (
                prev_closed_confirmed
                and (inside_zone or abs(latest_price - mid) <= 1.25)
                and has_inst_backing
                and aligned_eff
                and (not near_eq_trap)
                and q_score >= 74
            ):
                status = "ENTRY NOW"
                exec_type = "INSTANT"
                entry_p = round(latest_price, 2)
            elif (
                (not near_eq_trap)
                and 15.0 <= dist_pips <= 380.0
                and (
                    (len(methods) >= 2 and q_score >= 70)
                    or (has_inst_backing and aligned_with_trend and q_score >= 72)
                )
            ):
                status = "SIAP LIMIT"
                exec_type = "LIMIT"
                # Outer 35% institutional pocket resists front-edge sweep wicks
                entry_p = round(z_low + (z_high - z_low) * 0.35, 2) if action == "BUY" else round(z_high - (z_high - z_low) * 0.35, 2)
            else:
                continue

            # Rule D: Calibrated MM SL strictly within 36.0–50.0 pips ($3.60–$5.00), min 42p when volatile
            vol_floor = 4.20 if atr_14 >= 4.00 else 3.60
            vol_cap = 5.00 if atr_14 >= 4.00 else 4.80
            vol_risk = min(vol_cap, max(vol_floor, atr_14 * 0.65))
            if action == "BUY":
                tail_risk = (entry_p - z_low) + 1.65
                risk = round(max(vol_floor, min(5.00, max(vol_risk, tail_risk))), 2)
                sl = round(entry_p - risk, 2)
                if sl >= z_low - 1.00:
                    risk = round(max(vol_floor, min(5.00, (entry_p - z_low) + 1.25)), 2)
                    sl = round(entry_p - risk, 2)
                tp1 = round(entry_p + max(5.00, round(risk * 1.20, 2)), 2)
                opp_targets = sorted(
                    [x[2] for x in raw_cands if x[0] == "SELL" and (entry_p + risk * 2.10) <= x[2] <= (entry_p + risk * 3.20)]
                )
                tp2 = round(opp_targets[0] - 0.50, 2) if opp_targets else round(entry_p + max(10.50, round(risk * 2.40, 2)), 2)
            else:
                tail_risk = (z_high - entry_p) + 1.65
                risk = round(max(vol_floor, min(5.00, max(vol_risk, tail_risk))), 2)
                sl = round(entry_p + risk, 2)
                if sl <= z_high + 1.00:
                    risk = round(max(vol_floor, min(5.00, (z_high - entry_p) + 1.25)), 2)
                    sl = round(entry_p + risk, 2)
                tp1 = round(entry_p - max(5.00, round(risk * 1.20, 2)), 2)
                opp_targets = sorted(
                    [x[2] for x in raw_cands if x[0] == "BUY" and (entry_p - risk * 3.20) <= x[2] <= (entry_p - risk * 2.10)],
                    reverse=True,
                )
                tp2 = round(opp_targets[0] + 0.50, 2) if opp_targets else round(entry_p - max(10.50, round(risk * 2.40, 2)), 2)

            r1_p = round(abs(tp1 - entry_p) * 10.0, 1)
            r2_p = round(abs(tp2 - entry_p) * 10.0, 1)
            risk_p = round(risk * 10.0, 1)
            rrr = f"1 : {round(r2_p / max(1.0, risk_p), 1)}"

            conf_txt = ", ".join(confirmations[:4]) if confirmations else "Menunggu konfirmasi arah tren & candle"
            meth_txt = " + ".join(methods)
            dir_desc = "zona beli (Demand)" if action == "BUY" else "zona jual (Supply)"
            if near_eq_trap:
                advice_txt = "Waspada sweep likuiditas EQH/EQL — wajib sweep & reclaim sebelum masuk."
            elif exec_type == "INSTANT":
                advice_txt = (
                    f"Konfirmasi close candle tercapai @ ${entry_p:.2f} | SL ${sl:.2f} (-{risk_p:.0f}p), "
                    f"TP1 ${tp1:.2f} (+{r1_p:.0f}p, TP1 kunci 50% + SL→BEP+5p), TP2 ${tp2:.2f} (+{r2_p:.0f}p)."
                )
            else:
                advice_txt = (
                    f"Rencana {action} @ ${entry_p:.2f} | Wajib konfirmasi close candle (anti-impuls), "
                    f"SL ${sl:.2f} (-{risk_p:.0f}p), TP1 ${tp1:.2f} (+{r1_p:.0f}p, TP1 kunci 50% + SL→BEP+5p), TP2 ${tp2:.2f} (+{r2_p:.0f}p)."
                )
            tech_note = (
                f"Zona {meth_txt} di ${z_low:.2f}–${z_high:.2f} terdeteksi sebagai {dir_desc}. "
                f"Konfirmasi: {conf_txt}. {advice_txt}"
            )

            entry_obj = {
                "action": action,
                "execution_type": exec_type,
                "status": status,
                "price": mid,
                "low": z_low,
                "high": z_high,
                "entry_price": entry_p,
                "stop_loss": sl,
                "take_profit_1": tp1,
                "take_profit_2": tp2,
                "risk_pips": risk_p,
                "reward_tp1_pips": r1_p,
                "reward_tp2_pips": r2_p,
                "rrr": rrr,
                "distance_pips": dist_pips,
                "score": q_score,
                "methods": methods,
                "confirmations": confirmations,
                "technical_analysis": tech_note,
                "start_ts": start_ts,
            }
            if action == "BUY":
                analyzed_buy.append(entry_obj)
            else:
                analyzed_sell.append(entry_obj)

        analyzed_buy.sort(key=lambda z: (z["status"] == "ENTRY NOW", z["score"], -z["distance_pips"]), reverse=True)
        analyzed_sell.sort(key=lambda z: (z["status"] == "ENTRY NOW", z["score"], -z["distance_pips"]), reverse=True)

        # Trend-Aligned Filtering (eliminates counter-trend traps against HTF/current TF trend)
        if eff_trend == "BULLISH":
            picked = analyzed_buy[:3]
        elif eff_trend == "BEARISH":
            picked = analyzed_sell[:3]
        elif eff_trend == "CONFLICT":
            strict_buy = [z for z in analyzed_buy if int(z.get("score") or 0) >= 78 and len(z.get("methods") or []) >= 2][:1]
            strict_sell = [z for z in analyzed_sell if int(z.get("score") or 0) >= 78 and len(z.get("methods") or []) >= 2][:1]
            picked = strict_buy + strict_sell
        else:
            picked = analyzed_buy[:2] + analyzed_sell[:2]

        picked.sort(key=lambda z: (z["status"] == "ENTRY NOW", z["score"], -z["distance_pips"]), reverse=True)
        return picked[:4]

    @staticmethod
    def analyze_mtf_confluence(
        mtf_map: Dict[str, Dict[str, Any]],
        curr_price: float,
    ) -> Dict[str, Any]:
        """
        Synthesizes all 7 timeframes (M1, M5, M15, M30, H1, H4, D1) into:
        - Per-timeframe directional & S/R comparison matrix (mtf_overview)
        - Top-Down Alignment (HTF D1/H4/H1 vs ITF M30/M15 vs LTF M5/M1)
        - Proven Structural Key Zones (Supply/Demand/Flip) with touch/rejection counts,
          explicitly penalizing noisy zones that are too close (< 45 pips) to live price.
        """
        ordered_tfs = [
            ("1m", "M1", 0.55),
            ("5m", "M5", 1.15),
            ("15m", "M15", 1.70),
            ("30m", "M30", 2.00),
            ("1h", "H1", 2.40),
            ("4h", "H4", 2.65),
            ("1d", "D1", 2.50),
        ]

        overview: List[Dict[str, Any]] = []
        # Each point: (price, low, high, tf_label, weight, touches, rejections, zone_type)
        all_sups: List[Tuple[float, float, float, str, float, int, int, str]] = []
        all_res: List[Tuple[float, float, float, str, float, int, int, str]] = []

        bull_cnt = 0
        bear_cnt = 0
        side_cnt = 0
        weighted_dir = 0.0
        total_weight = 0.0

        def dir_val(t: str) -> float:
            u = str(t or "").upper()
            return 1.0 if u == "BULLISH" else (-1.0 if u == "BEARISH" else 0.0)

        for key, label, weight in ordered_tfs:
            td = mtf_map.get(key) or {}
            trend = str(td.get("trend_direction", "SIDEWAYS")).upper()
            if trend not in ("BULLISH", "BEARISH", "SIDEWAYS"):
                trend = "SIDEWAYS"

            if trend == "BULLISH":
                bull_cnt += 1
            elif trend == "BEARISH":
                bear_cnt += 1
            else:
                side_cnt += 1

            weighted_dir += dir_val(trend) * weight
            total_weight += weight

            sups = [float(x) for x in (td.get("support_levels") or []) if float(x) < curr_price]
            ress = [float(x) for x in (td.get("resistance_levels") or []) if float(x) > curr_price]
            sw_lows = [float(x) for x in (td.get("swing_lows") or []) if float(x) < curr_price]
            sw_highs = [float(x) for x in (td.get("swing_highs") or []) if float(x) > curr_price]

            nearest_sup = round(max(sups), 2) if sups else round(curr_price - 5.0, 2)
            nearest_res = round(min(ress), 2) if ress else round(curr_price + 5.0, 2)

            # 1. Ingest authentic touch/rejection-proven SNR & Flip (SBR/RBS) zones (penalize exhausted EQH/EQL)
            for z in td.get("structural_demand_zones") or []:
                zp = round(float(z["price"]), 2)
                if zp < curr_price - 0.80:
                    z_mult = 0.60 if z.get("is_exhausted") else 1.25
                    all_sups.append((
                        zp,
                        round(float(z.get("low", zp - 0.6)), 2),
                        round(float(z.get("high", zp + 0.6)), 2),
                        label,
                        weight * z_mult,
                        int(z.get("touches", 1)),
                        int(z.get("rejections", 1)),
                        str(z.get("zone_type", "DEMAND")),
                    ))
            for z in td.get("structural_supply_zones") or []:
                zp = round(float(z["price"]), 2)
                if zp > curr_price + 0.80:
                    z_mult = 0.60 if z.get("is_exhausted") else 1.25
                    all_res.append((
                        zp,
                        round(float(z.get("low", zp - 0.6)), 2),
                        round(float(z.get("high", zp + 0.6)), 2),
                        label,
                        weight * z_mult,
                        int(z.get("touches", 1)),
                        int(z.get("rejections", 1)),
                        str(z.get("zone_type", "SUPPLY")),
                    ))

            # 2. Ingest SMC Unmitigated Order Blocks (weight x1.65)
            obs = td.get("order_blocks") or {}
            for z in obs.get("bullish_obs") or []:
                zp = round(float(z["price"]), 2)
                if zp < curr_price - 0.60:
                    all_sups.append((
                        zp,
                        round(float(z.get("low", zp - 0.6)), 2),
                        round(float(z.get("high", zp + 0.6)), 2),
                        label,
                        weight * 1.65,
                        2,
                        2,
                        "SMC_OB",
                    ))
            for z in obs.get("bearish_obs") or []:
                zp = round(float(z["price"]), 2)
                if zp > curr_price + 0.60:
                    all_res.append((
                        zp,
                        round(float(z.get("low", zp - 0.6)), 2),
                        round(float(z.get("high", zp + 0.6)), 2),
                        label,
                        weight * 1.65,
                        2,
                        2,
                        "SMC_OB",
                    ))

            # 3. Ingest SMC Unfilled Fair Value Gaps (weight x1.45)
            fvgs = td.get("fair_value_gaps") or {}
            for z in fvgs.get("bullish_fvgs") or []:
                zp = round(float(z["price"]), 2)
                if zp < curr_price - 0.60:
                    all_sups.append((
                        zp,
                        round(float(z.get("low", zp - 0.5)), 2),
                        round(float(z.get("high", zp + 0.5)), 2),
                        label,
                        weight * 1.45,
                        1,
                        1,
                        "SMC_FVG",
                    ))
            for z in fvgs.get("bearish_fvgs") or []:
                zp = round(float(z["price"]), 2)
                if zp > curr_price + 0.60:
                    all_res.append((
                        zp,
                        round(float(z.get("low", zp - 0.5)), 2),
                        round(float(z.get("high", zp + 0.5)), 2),
                        label,
                        weight * 1.45,
                        1,
                        1,
                        "SMC_FVG",
                    ))

            # 4. Ingest Fibonacci OTE (0.618-0.786) for M15/H1/H4 anchors (weight x1.35)
            if key in ("15m", "1h", "4h"):
                pd_o = td.get("premium_discount_ote") or {}
                b_ote = pd_o.get("bullish_ote")
                s_ote = pd_o.get("bearish_ote")
                if isinstance(b_ote, dict) and float(b_ote.get("price", 0)) < curr_price - 0.80:
                    zp = round(float(b_ote["price"]), 2)
                    all_sups.append((zp, round(zp - 0.60, 2), round(zp + 0.60, 2), label, weight * 1.35, 1, 1, "FIB_OTE"))
                if isinstance(s_ote, dict) and float(s_ote.get("price", 0)) > curr_price + 0.80:
                    zp = round(float(s_ote["price"]), 2)
                    all_res.append((zp, round(zp - 0.60, 2), round(zp + 0.60, 2), label, weight * 1.35, 1, 1, "FIB_OTE"))

            # 5. Ingest Classic Pivots (weight x1.10), Bollinger Extreme (x1.05), EMA 21 dynamic (x0.95) & S/R swings
            piv = td.get("pivot_points") or {}
            for pk in ("s1", "s2"):
                pv = piv.get(pk)
                if isinstance(pv, (int, float)) and pv < curr_price - 0.60:
                    pf = round(float(pv), 2)
                    all_sups.append((pf, round(pf - 0.55, 2), round(pf + 0.55, 2), label, weight * 1.10, 1, 1, "PIVOT"))
            for pk in ("r1", "r2"):
                pv = piv.get(pk)
                if isinstance(pv, (int, float)) and pv > curr_price + 0.60:
                    pf = round(float(pv), 2)
                    all_res.append((pf, round(pf - 0.55, 2), round(pf + 0.55, 2), label, weight * 1.10, 1, 1, "PIVOT"))

            bb = td.get("bollinger_bands") or {}
            bb_lo, bb_hi = bb.get("lower"), bb.get("upper")
            if isinstance(bb_lo, (int, float)) and bb_lo < curr_price - 0.60:
                bf = round(float(bb_lo), 2)
                all_sups.append((bf, round(bf - 0.55, 2), round(bf + 0.55, 2), label, weight * 1.05, 1, 0, "BB_BAND"))
            if isinstance(bb_hi, (int, float)) and bb_hi > curr_price + 0.60:
                bf = round(float(bb_hi), 2)
                all_res.append((bf, round(bf - 0.55, 2), round(bf + 0.55, 2), label, weight * 1.05, 1, 0, "BB_BAND"))

            ema21_v = td.get("ema_21")
            if isinstance(ema21_v, (int, float)):
                ef = round(float(ema21_v), 2)
                if ef < curr_price - 1.20:
                    all_sups.append((ef, round(ef - 0.55, 2), round(ef + 0.55, 2), label, weight * 0.95, 1, 0, "EMA_DYN"))
                elif ef > curr_price + 1.20:
                    all_res.append((ef, round(ef - 0.55, 2), round(ef + 0.55, 2), label, weight * 0.95, 1, 0, "EMA_DYN"))

            for s in set(sups[:2] + sw_lows[:2]):
                sf = round(s, 2)
                all_sups.append((sf, round(sf - 0.55, 2), round(sf + 0.55, 2), label, weight * 0.75, 1, 0, "DEMAND"))
            for r in set(ress[:2] + sw_highs[:2]):
                rf = round(r, 2)
                all_res.append((rf, round(rf - 0.55, 2), round(rf + 0.55, 2), label, weight * 0.75, 1, 0, "SUPPLY"))

            overview.append({
                "tf": label,
                "trend": trend,
                "rsi": round(float(td["rsi_14"]), 1) if td.get("rsi_14") is not None else None,
                "atr_pips": round(float(td.get("atr_pips", 0.0)), 1),
                "sup": nearest_sup,
                "res": nearest_res,
                "pa": str(td.get("price_action", "CONSOLIDATION")),
            })

        # Gather H1/M15 EQH/EQL pools to penalize exhausted liquidity traps lacking OB/FVG/Flip backing
        liq_pools_trap = (
            ((mtf_map.get("15m") or {}).get("liquidity") or {}).get("bsl_pools", [])
            + ((mtf_map.get("15m") or {}).get("liquidity") or {}).get("ssl_pools", [])
            + ((mtf_map.get("1h") or {}).get("liquidity") or {}).get("bsl_pools", [])
            + ((mtf_map.get("1h") or {}).get("liquidity") or {}).get("ssl_pools", [])
        )

        # Cluster overlapping levels across timeframes & methodologies (within $3.50 band)
        def build_key_zone_clusters(
            points: List[Tuple[float, float, float, str, float, int, int, str]],
            sort_desc: bool,
            is_supply: bool,
        ) -> List[Dict[str, Any]]:
            if not points:
                return []
            ordered = sorted(points, key=lambda x: x[0], reverse=sort_desc)
            clusters: List[List[Tuple[float, float, float, str, float, int, int, str]]] = []
            for pt in ordered:
                placed = False
                for cl in clusters:
                    avg_p = sum(x[0] for x in cl) / len(cl)
                    if abs(pt[0] - avg_p) <= 3.50:
                        cl.append(pt)
                        placed = True
                        break
                if not placed:
                    clusters.append([pt])

            formatted: List[Dict[str, Any]] = []
            for cl in clusters:
                tfs_unique = list(dict.fromkeys(x[3] for x in cl))
                w_sum = sum(x[4] for x in cl)
                w_avg = round(sum(x[0] * x[4] for x in cl) / w_sum, 2) if w_sum > 0 else round(cl[0][0], 2)
                raw_low = round(min(x[1] for x in cl), 2)
                raw_high = round(max(x[2] for x in cl), 2)
                # Keep crisp sniper zone envelope ($1.10–$1.50 width) aligned with strict 30-50p SL
                half_w = max(0.55, min(0.75, (raw_high - raw_low) / 2.0))
                z_low = round(w_avg - half_w, 2)
                z_high = round(w_avg + half_w, 2)

                raw_types = {x[7] for x in cl}
                has_ob = "SMC_OB" in raw_types
                has_fvg = "SMC_FVG" in raw_types
                has_ote = "FIB_OTE" in raw_types
                has_pivot = "PIVOT" in raw_types
                has_bb = "BB_BAND" in raw_types
                has_ema_dyn = "EMA_DYN" in raw_types
                has_flip = any("FLIP" in t for t in raw_types)

                methods_tags: List[str] = []
                if has_ob:
                    methods_tags.append("SMC OB")
                if has_fvg:
                    methods_tags.append("FVG")
                if has_ote:
                    methods_tags.append("OTE 0.705")
                if has_flip:
                    methods_tags.append("Flip SBR" if is_supply else "Flip RBS")
                if has_pivot:
                    methods_tags.append("Pivot")
                if has_bb:
                    methods_tags.append("BB")
                if has_ema_dyn:
                    methods_tags.append("EMA 21")
                if any(t in ("DEMAND", "SUPPLY") for t in raw_types) or not methods_tags:
                    methods_tags.append("SNR" if not has_flip else "S/R")
                methods_cnt = len(methods_tags)

                total_touches = min(15, max(len(tfs_unique), sum(x[5] for x in cl) // max(1, len(cl) // len(tfs_unique))))
                total_rejections = min(12, sum(x[6] for x in cl))
                zone_kind = " + ".join(methods_tags)

                dist_pips = round(abs(w_avg - curr_price) * 10.0, 1)

                # Safe-distance multiplier: PENALIZE noisy near-spot zones (< 45 pips)!
                if dist_pips < 45.0:
                    dist_mult = 0.38
                elif dist_pips <= 280.0:
                    dist_mult = 1.32
                elif dist_pips <= 450.0:
                    dist_mult = 1.05
                else:
                    dist_mult = 0.45

                # Penalize bare exhausted EQH/EQL liquidity shelves unless backed by multi-technical confluence
                near_eq_pool = any(abs(w_avg - float(eq)) <= 1.20 for eq in liq_pools_trap)
                has_multi_backing = has_ob or has_fvg or has_ote or has_pivot or has_flip
                liq_trap_mult = 0.55 if (near_eq_pool and not has_multi_backing) else 1.0
                if total_touches >= 9 and not has_multi_backing:
                    liq_trap_mult *= 0.65

                smc_bonus = (
                    (2.5 if has_ob else 0.0)
                    + (1.8 if has_fvg else 0.0)
                    + (1.6 if has_ote else 0.0)
                    + (1.8 if has_flip else 0.0)
                    + (1.7 if has_pivot else 0.0)
                    + (1.2 if has_bb else 0.0)
                    + (1.0 if has_ema_dyn else 0.0)
                )
                tf_cnt = len(tfs_unique)
                htf_itf_cnt = sum(1 for t in tfs_unique if t != "M1")
                rank_score = (w_sum + smc_bonus + min(total_rejections, 5) * 0.8 + (methods_cnt * 1.25)) * dist_mult * liq_trap_mult

                # Intuitive 0..100 technical zone quality score across ALL methodologies
                q_score = int(round(min(96, max(58,
                    50
                    + htf_itf_cnt * 6.0
                    + (7 if has_ob else 0)
                    + (5 if has_fvg else 0)
                    + (5 if has_ote else 0)
                    + (6 if has_flip else 0)
                    + (6 if has_pivot else 0)
                    + (4 if has_bb else 0)
                    + (4 if has_ema_dyn else 0)
                    + min(total_rejections, 4) * 2.5
                    + (4 if 45.0 <= dist_pips <= 380.0 else (-8 if dist_pips < 45.0 else -4))
                    - (8 if liq_trap_mult < 1.0 else 0)
                ))))

                tfs_str = "+".join(tfs_unique[:4])
                proof_text = f"{zone_kind} ({tfs_str}) • {min(total_touches, 8)}× reaksi struktur"

                formatted.append({
                    "price": w_avg,
                    "low": z_low,
                    "high": z_high,
                    "timeframes": tfs_unique,
                    "tf_count": tf_cnt,
                    "htf_itf_count": htf_itf_cnt,
                    "touches": total_touches,
                    "rejections": total_rejections,
                    "is_flip": has_flip,
                    "has_smc_ob": has_ob,
                    "has_fvg": has_fvg,
                    "has_ote": has_ote,
                    "has_pivot": has_pivot,
                    "has_bb": has_bb,
                    "has_ema_dyn": has_ema_dyn,
                    "methods": methods_tags,
                    "methods_count": methods_cnt,
                    "zone_kind": zone_kind,
                    "distance_pips": dist_pips,
                    "quality_score": q_score,
                    "proof_text": proof_text,
                    "weight": round(w_sum, 2),
                    "_rank": round(rank_score, 3),
                })

            formatted.sort(
                key=lambda c: (
                    c["distance_pips"] >= 45.0 and c["distance_pips"] <= 450.0,
                    c["_rank"],
                ),
                reverse=True,
            )
            cleaned: List[Dict[str, Any]] = []
            for item in formatted[:5]:
                item.pop("_rank", None)
                cleaned.append(item)
            return cleaned

        conf_supports = build_key_zone_clusters(all_sups, sort_desc=True, is_supply=False)
        conf_resistances = build_key_zone_clusters(all_res, sort_desc=False, is_supply=True)

        # Tiered perspective comparison: HTF (D1/H4/H1) vs ITF (M30/M15) vs LTF (M5/M1)
        def group_bias(keys: List[str]) -> str:
            sc = sum(dir_val((mtf_map.get(k) or {}).get("trend_direction", "SIDEWAYS")) for k in keys)
            return "BULLISH" if sc >= 1 else ("BEARISH" if sc <= -1 else "SIDEWAYS")

        htf_bias = group_bias(["1d", "4h", "1h"])
        itf_bias = group_bias(["30m", "15m"])
        ltf_bias = group_bias(["5m", "1m"])

        mtf_score = round(weighted_dir / total_weight, 3) if total_weight > 0 else 0.0

        # Build 8-Pillar Balanced Multi-Methodology Confluence Matrix
        # (SNR/Flip + Pivot/Pattern + SMC BOS/MSS + OB/FVG + MMXM/Sweep + Fib OTE + Trend EMA/BB + MACD/VWAP/Stoch)
        m15_td = mtf_map.get("15m") or {}
        h1_td = mtf_map.get("1h") or m15_td
        m15_smc = m15_td.get("smc_structure") or {}
        h1_smc = h1_td.get("smc_structure") or {}
        m15_obs = m15_td.get("order_blocks") or {}
        h1_obs = h1_td.get("order_blocks") or {}
        m15_fvg = m15_td.get("fair_value_gaps") or {}
        h1_fvg = h1_td.get("fair_value_gaps") or {}
        m15_liq = m15_td.get("liquidity") or {}
        h1_pd = h1_td.get("premium_discount_ote") or m15_td.get("premium_discount_ote") or {}
        m15_mmxm = m15_td.get("mmxm") or {}
        h1_mmxm = h1_td.get("mmxm") or {}
        m15_mom = m15_td.get("macd_vwap_div") or {}
        h1_mom = h1_td.get("macd_vwap_div") or {}
        m15_piv = m15_td.get("pivot_points") or {}
        m15_bb = m15_td.get("bollinger_bands") or {}
        m15_stoch = m15_td.get("stochastic") or {}
        m15_pat = m15_td.get("chart_pattern") or {}

        # Pillar 1: SNR & Flip
        sup_q = max((c.get("quality_score", 0) for c in conf_supports), default=0)
        res_q = max((c.get("quality_score", 0) for c in conf_resistances), default=0)
        if sup_q >= res_q + 5 and (bull_cnt >= bear_cnt):
            p1_bias = "BULLISH"
        elif res_q >= sup_q + 5 and (bear_cnt >= bull_cnt):
            p1_bias = "BEARISH"
        elif conf_supports and any(c.get("is_flip") for c in conf_supports[:2]) and bull_cnt >= bear_cnt:
            p1_bias = "BULLISH"
        elif conf_resistances and any(c.get("is_flip") for c in conf_resistances[:2]) and bear_cnt >= bull_cnt:
            p1_bias = "BEARISH"
        else:
            p1_bias = "NEUTRAL"

        # Pillar 2: Classic Pivot & Chart Pattern
        piv_mid = m15_piv.get("pivot")
        pat_b = str(m15_pat.get("bias", "NEUTRAL"))
        p2_classic_sc = 0
        if isinstance(piv_mid, (int, float)):
            p2_classic_sc += 1 if curr_price > float(piv_mid) + 0.5 else (-1 if curr_price < float(piv_mid) - 0.5 else 0)
        p2_classic_sc += 2 if pat_b == "BULLISH" else (-2 if pat_b == "BEARISH" else 0)
        p2_classic = "BULLISH" if p2_classic_sc >= 1 else ("BEARISH" if p2_classic_sc <= -1 else "NEUTRAL")

        # Pillar 3: SMC Structure (BOS / MSS / CHoCH)
        smc_ev_15 = str(m15_smc.get("event", "CONSOLIDATION"))
        smc_ev_h1 = str(h1_smc.get("event", "CONSOLIDATION"))
        smc_sc = (1 if "BULLISH" in smc_ev_h1 else (-1 if "BEARISH" in smc_ev_h1 else 0)) + (
            1 if "BULLISH" in smc_ev_15 else (-1 if "BEARISH" in smc_ev_15 else 0)
        )
        p3_smc = "BULLISH" if smc_sc >= 1 else ("BEARISH" if smc_sc <= -1 else "NEUTRAL")

        # Pillar 4: SMC PD Array (Unmitigated OB + Unfilled FVG)
        bull_pd_cnt = len(m15_obs.get("bullish_obs") or []) + len(h1_obs.get("bullish_obs") or []) + len(m15_fvg.get("bullish_fvgs") or []) + len(h1_fvg.get("bullish_fvgs") or [])
        bear_pd_cnt = len(m15_obs.get("bearish_obs") or []) + len(h1_obs.get("bearish_obs") or []) + len(m15_fvg.get("bearish_fvgs") or []) + len(h1_fvg.get("bearish_fvgs") or [])
        p4_pd = "BULLISH" if bull_pd_cnt > bear_pd_cnt else ("BEARISH" if bear_pd_cnt > bull_pd_cnt else "NEUTRAL")

        # Pillar 5: MMXM & Liquidity Sweep
        mmxm_model_eff = str(h1_mmxm.get("model") if h1_mmxm.get("model", "NEUTRAL") != "NEUTRAL" else m15_mmxm.get("model", "NEUTRAL"))
        sweep_eff = str(m15_liq.get("sweep_signal", "NONE"))
        if sweep_eff == "BULLISH_SSL_SWEEP" or mmxm_model_eff == "MMBM":
            p5_mmxm = "BULLISH"
        elif sweep_eff == "BEARISH_BSL_SWEEP" or mmxm_model_eff == "MMSM":
            p5_mmxm = "BEARISH"
        else:
            p5_mmxm = "NEUTRAL"

        # Pillar 6: Premium/Discount & Fib OTE (0.618-0.786)
        pd_zone_lbl = str(h1_pd.get("zone", "EQUILIBRIUM"))
        pd_pct = float(h1_pd.get("range_pct", 50.0) or 50.0)
        p6_ote = "BULLISH" if pd_pct <= 45.0 else ("BEARISH" if pd_pct >= 55.0 else "NEUTRAL")

        # Pillar 7: Trend Moving Averages (EMA 9/21 + SMA 20/50) & Bollinger Bands
        bb_pos = str(m15_bb.get("position", "MIDDLE"))
        ma_sc = 0
        for td_chk in (m15_td, h1_td):
            tr_c = str(td_chk.get("trend_direction", "SIDEWAYS"))
            ma_sc += 1 if tr_c == "BULLISH" else (-1 if tr_c == "BEARISH" else 0)
        if bb_pos == "LOWER_BAND":
            ma_sc += 1  # Mean-reversion demand band
        elif bb_pos == "UPPER_BAND":
            ma_sc -= 1
        p7_trend_bb = "BULLISH" if ma_sc >= 1 else ("BEARISH" if ma_sc <= -1 else "NEUTRAL")

        # Pillar 8: Momentum Oscillators (MACD + Session VWAP + RSI Div + Stochastic)
        mom_sc = 0
        for mm in (m15_mom, h1_mom):
            if mm.get("macd_bias") == "BULLISH":
                mom_sc += 1
            elif mm.get("macd_bias") == "BEARISH":
                mom_sc -= 1
            if mm.get("price_vs_vwap") == "ABOVE":
                mom_sc += 1
            elif mm.get("price_vs_vwap") == "BELOW":
                mom_sc -= 1
            if mm.get("rsi_divergence") == "BULLISH_DIVERGENCE":
                mom_sc += 2
            elif mm.get("rsi_divergence") == "BEARISH_DIVERGENCE":
                mom_sc -= 2
        stoch_sig = str(m15_stoch.get("signal", "NEUTRAL"))
        if "OVERSOLD" in stoch_sig:
            mom_sc += 1
        elif "OVERBOUGHT" in stoch_sig:
            mom_sc -= 1
        p8_mom = "BULLISH" if mom_sc >= 2 else ("BEARISH" if mom_sc <= -2 else "NEUTRAL")

        pillars = [
            {"name": "SNR & Flip", "bias": p1_bias, "detail": f"Best Demand Q={sup_q} vs Supply Q={res_q}"},
            {"name": "Pivot & Pattern", "bias": p2_classic, "detail": f"Pivot=${piv_mid or '-'} • {m15_pat.get('pattern', 'CONSOLIDATION')}"},
            {"name": "SMC BOS/MSS", "bias": p3_smc, "detail": f"H1 {smc_ev_h1} • M15 {smc_ev_15}"},
            {"name": "OB & FVG Array", "bias": p4_pd, "detail": f"Bullish Arrays={bull_pd_cnt} vs Bearish={bear_pd_cnt}"},
            {"name": "MMXM & Sweep", "bias": p5_mmxm, "detail": f"Model={mmxm_model_eff} • Sweep={sweep_eff}"},
            {"name": "Prem/Disc OTE", "bias": p6_ote, "detail": f"{pd_zone_lbl} ({pd_pct:.0f}% Dealing Range)"},
            {"name": "EMA/SMA & BB", "bias": p7_trend_bb, "detail": f"M15={m15_td.get('trend_direction','-')} • BB={bb_pos}"},
            {"name": "MACD+VWAP+Stoch", "bias": p8_mom, "detail": f"MACD={m15_mom.get('macd_bias','-')}, Stoch={m15_stoch.get('k',50):.0f} ({stoch_sig})"},
        ]
        bull_p = sum(1 for p in pillars if p["bias"] == "BULLISH")
        bear_p = sum(1 for p in pillars if p["bias"] == "BEARISH")
        dominant_p = "BULLISH" if bull_p > bear_p else ("BEARISH" if bear_p > bull_p else "NEUTRAL")
        dom_cnt = max(bull_p, bear_p)
        grade = "A+" if dom_cnt >= 6 else ("A" if dom_cnt >= 5 else ("B" if dom_cnt >= 4 else "WAIT"))
        method_score = round((bull_p - bear_p) / 8.0, 3)

        methodology_confluence = {
            "total_pillars": 8,
            "bullish_pillars": bull_p,
            "bearish_pillars": bear_p,
            "dominant_direction": dominant_p,
            "confluence_grade": grade,
            "methodology_score": method_score,
            "mmxm_model": mmxm_model_eff,
            "mmxm_note": str(h1_mmxm.get("note") or m15_mmxm.get("note") or ""),
            "smc_h1": smc_ev_h1,
            "smc_m15": smc_ev_15,
            "sweep_signal": sweep_eff,
            "range_zone": pd_zone_lbl,
            "range_pct": pd_pct,
            "macd_bias": str(m15_mom.get("macd_bias", "NEUTRAL")),
            "vwap_pos": str(m15_mom.get("price_vs_vwap", "AT")),
            "rsi_divergence": str(m15_mom.get("rsi_divergence", "NONE")),
            "bb_position": bb_pos,
            "stoch_signal": stoch_sig,
            "chart_pattern": str(m15_pat.get("pattern", "CONSOLIDATION")),
            "analyzed_zones": m15_td.get("analyzed_zones") or [],
            "pillars": pillars,
        }

        if bull_cnt >= 5:
            alignment_label = f"{bull_cnt}/7 BULLISH • Selaras Kuat"
        elif bear_cnt >= 5:
            alignment_label = f"{bear_cnt}/7 BEARISH • Selaras Kuat"
        elif htf_bias != ltf_bias and htf_bias != "SIDEWAYS" and ltf_bias != "SIDEWAYS":
            alignment_label = f"HTF {htf_bias} • LTF {ltf_bias} (Pullback)"
        elif bull_cnt > bear_cnt:
            alignment_label = f"{bull_cnt}/7 BULLISH • Moderat"
        elif bear_cnt > bull_cnt:
            alignment_label = f"{bear_cnt}/7 BEARISH • Moderat"
        else:
            alignment_label = f"MIXED ({bull_cnt}B / {bear_cnt}S / {side_cnt}R)"

        top_sup_str = (
            f"${conf_supports[0]['price']:.2f} ({conf_supports[0]['zone_kind']})"
            if conf_supports
            else "-"
        )
        top_res_str = (
            f"${conf_resistances[0]['price']:.2f} ({conf_resistances[0]['zone_kind']})"
            if conf_resistances
            else "-"
        )

        confluence_note = (
            f"Multi-Teknikal [{grade} • {dominant_p} {dom_cnt}/8 Pilar | Pivot/BB/{m15_pat.get('pattern','-')} | SMC {smc_ev_15} | MMXM {mmxm_model_eff}]. "
            f"Top-Down {alignment_label}. Key Zone: Demand {top_sup_str} & Supply {top_res_str}."
        )

        return {
            "overview": overview,
            "htf_bias": htf_bias,
            "itf_bias": itf_bias,
            "ltf_bias": ltf_bias,
            "bullish_count": bull_cnt,
            "bearish_count": bear_cnt,
            "sideways_count": side_cnt,
            "mtf_score": mtf_score,
            "alignment_label": alignment_label,
            "confluence_supports": conf_supports,
            "confluence_resistances": conf_resistances,
            "methodology_confluence": methodology_confluence,
            "confluence_note": confluence_note,
        }
