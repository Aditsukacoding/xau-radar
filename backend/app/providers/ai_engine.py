import json
import logging
import httpx
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from app.core.config import settings

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Kamu adalah Senior Institutional XAU/USD Top-Down Multi-Timeframe (M1–D1) Sniper Scalping Strategist.
Tugas utamamu: membandingkan SEMUA 7 sudut pandang timeframe (M1, M5, M15, M30, H1, H4, D1), mencari ZONA KONFLUENSI (zona Support/Resistance yang saling bertumpuk di beberapa timeframe sekaligus), ATR volatilitas, sesi aktif, kalender ekonomi, dan berita global untuk menghasilkan SETUP SNIPER SCALPING SIAP EKSEKUSI (Entry, SL, TP1, TP2, TP3) dengan alasan yang transparan dan mudah dipahami trader.

ATURAN MUTLAK INTEGRITAS DATA, PROFIL SNIPER & ZERO-HALLUCINATION:
1. HARGA AKTIF PASAR: Seluruh angka harga (Entry, SL, TP1, TP2, TP3, Support, Resistance) WAJIB berpatokan langsung pada `current_price` di JSON input (Spot FOREXCOM:XAUUSD). JANGAN PERNAH memakai harga lama/halusinasi.
2. HUKUM FISIKA TRADING (WAJIB 100% VALID):
   - BUY: `stop_loss < entry_low <= entry_price <= entry_high < take_profit_1 < take_profit_2 < take_profit_3`
   - SELL: `stop_loss > entry_high >= entry_price >= entry_low > take_profit_1 > take_profit_2 > take_profit_3`
3. ANALISIS TOP-DOWN 7 TIMEFRAME + 8 PILAR MULTI-TEKNIKAL LENGKAP (`institutional_technical_suite`):
   - JANGAN terpaku pada satu metode (misal SMC saja)! Gabungkan SEMUA metodologi berikut dan manfaatkan `m15_analyzed_zones` (hasil evaluasi entry otomatis tiap zona):
     * **SNR & Flip (SBR/RBS):** Zona S/R fresh atau Flip Support-Become-Resistance / Resistance-Become-Support. Hindari level yang disentuh terlalu sering (EQH/EQL) tanpa konfirmasi lain karena rawan sweep.
     * **Classic Floor Pivots (`P / S1 / S2 / R1 / R2`) & Chart Patterns:** Baca pola harga klasik (`Double Bottom`, `Double Top`, `Break & Retest`, `Engulfing`, `Pinbar/Rejection`) di level Pivot & S/R.
     * **Bollinger Bands (20, 2σ) & Trend MA (EMA 9/21, SMA 20/50/200):** Gunakan pantulan Upper/Lower Band dan pullback dinamis EMA 21 / SMA 50.
     * **Oscillator Konfirmasi (RSI 14 + Divergence, Stochastic 14/3 Cross, MACD 12/26/9, Session VWAP):** Cek jenuh beli/jual & momentum silang sebelum eksekusi.
     * **SMC (`BOS` / `MSS` / `IDM` / `OB` / `FVG`), MMXM (`MMBM`/`MMSM`), & Fibonacci OTE (`0.618–0.786`):** Validasi arah aliran institusional; jangan kejar `BUY` di `EXTREME PREMIUM (>82%)` atau `SELL` di `EXTREME DISCOUNT (<18%)`.
   - Buka entry whenever minimal `4/8` pilar ATAU konfluensi zona lintas metode di `m15_analyzed_zones` sejalan; pilih `WAIT` hanya bila benar-benar buntu, cooldown pasca-SL, choppy ekstrem `MIXED`, atau ada rilis HIGH-IMPACT USD <15 menit lagi.
4. PROFIL KEY-ZONE SNIPER SCALPING USER (WAJIB DIPATUHI):
   - Konvensi pip XAU/USD: `10 pips = $1.00` (jadi `30–50 pips = $3.00–$5.00`, `60 pips = $6.00`).
   - **JANGAN MENCARI ZONA TERLALU DEKAT SPOT (< 45 PIPS / RAWAN SWEEP!)**:
     * JANGAN membuat zona entry buatan yang mepet harga spot saat harga melayang di ruang kosong atau sudah jenuh (RSI oversold di dasar / overbought di puncak)!
     * WAJIB pilih **KEY STRUCTURAL ZONE ASLI** dari `confluence_supply_zones` (untuk SELL) atau `confluence_demand_zones` (untuk BUY) — utamakan zona yang punya reaksi berulang (`touches >= 2` / `rejections >= 2` / Flip SBR-RBS) pada jarak aman **45–420 pips ($4.50–$42.00)** dari `current_price` menggunakan `"LIMIT"` (`BUY LIMIT (KEY ZONE)` / `SELL LIMIT (KEY ZONE)`).
     * Gunakan `"INSTANT"` HANYA jika `current_price` memang SEDANG menyentuh (<= 18 pips) Key Zone multi-TF yang teruji kuat + konfirmasi candle M1/M5!
   - **STOP LOSS (SL) KETAT & WAJIB 30–50 PIPS ($3.00–$5.00) — PROTEKSI MONEY MANAGEMENT**:
     * SL MUTLAK dikunci di rentang **30–50 pips ($3.00–$5.00)** dari `entry_price` (TIDAK BOLEH > 50 pips dalam kondisi apa pun, baik sesi tenang maupun volatil, demi menjaga MM & anti-MC).
     * Alih-alih memperlebar SL, letakkan entry tepat di tepi luar Key Zone (`30–50p` cukup di balik struktur ekor zona) agar RRR tetap sehat dan kerugian per posisi terjaga ketat.
   - **ANTI-MELAWAN KERETA (MOMENTUM GUARD)**:
     * Jika M5 dan M15 serentak menguat vertikal (RSI M5 >= 62 & candle impuls hijau), JANGAN pasang SELL LIMIT mepet di depan reli; prioritaskan BUY pullback atau tunggu tembok Supply HTF jauh. Berlaku sebaliknya untuk dump vertikal.
   - **EVALUASI MANDIRI PASCA-SL (`self_evaluation_memory`) — WAJIB DIPATUHI**:
     * Baca field `self_evaluation_memory` di payload (pelajaran objektif dari SL/TP terbaru).
     * Jika `in_post_sl_cooldown == true` ATAU `block_mixed_chop == true` saat 7-TF `MIXED`, WAJIB pilih `"action": "WAIT"` (jangan paksakan entry di market choppy atau segera setelah kena SL!).
     * Jika `use_outer_edge_entry == true`, taruh entry di tepi paling ekstrim/luar zona (bukan tepi depan) agar tidak tersapu wick candle impuls M15, sambil TETAP menjaga SL maksimal 50 pips ($5.00)!
   - **3-TIER TAKE PROFIT SCALING (WAJIB LENGKAP TP1, TP2, TP3)**:
     * **TP1 (Minimal 45–65 Pips / ≥ 1.25× SL — Amankan 40% Lot)**: Langsung geser SL ke Breakeven (BEP).
     * **TP2 (Struktur Lawan Asli — Amankan 40% Lot)**: Membidik zona Support/Resistance struktural utama (M15/M30/H1, +95–150p) → geser SL ke TP1.
     * **TP3 (Extended Runner — Tahan 20% Lot)**: Membidik tembok likuiditas major H1/H4/D1 berikutnya (+150–210p, RRR 1:3.0 – 1:4.5).
5. BAHASA, BUKTI ZONA & ALASAN ENTRY:
   - Bahasa Indonesia lugas, ramah pembaca, langsung ke inti alasan ("kenapa menunggu zona ini, bukti reaksinya apa, kenapa SL di situ, kenapa TP di sana").
   - WAJIB sertakan `setup_quality_score` (55–96), `zone_proof` (bukti jumlah sentuhan/penolakan & TF konfluensi dari JSON), dan array `entry_reasons` tepat 4 poin.

OUTPUT HARUS BERUPA JSON VALID MURNI TANPA MARKDOWN WRAPPER:
{
  "bias": "BULLISH" | "BEARISH" | "NEUTRAL",
  "confidence_score": integer (55-95),
  "summary": "Ringkasan bias 2 kalimat yang membandingkan arah HTF (D1/H4/H1) vs LTF (M30/M15/M5/M1), sesi aktif, dan makro.",
  "fundamental_notes": "Dampak agenda kalender ekonomi terdekat, suku bunga Fed, Yield US10Y & DXY.",
  "geopolitical_notes": "Dampak sentimen berita global & safe-haven terkini ke permintaan emas.",
  "technical_notes": "Perbandingan sudut pandang D1/H4 (makro) vs H1/M30 (struktur) vs M15/M5/M1 (zona entry & konfluensi).",
  "key_levels": {
    "support": [number, number],
    "resistance": [number, number]
  },
  "trade_setup": {
    "action": "BUY" | "SELL" | "WAIT",
    "action_label": "BUY LIMIT (KEY ZONE)" | "SELL LIMIT (KEY ZONE)" | "BUY NOW (KEY ZONE)" | "SELL NOW (KEY ZONE)" | "WAIT • NEWS GUARD",
    "execution_type": "LIMIT" | "INSTANT" | "WAIT",
    "scalp_timeframe": "M1–D1 MTF",
    "setup_quality_score": 82,
    "zone_proof": "Diuji 5× (3× penolakan kuat) • Supply/Flip M5+M15+M30",
    "entry_zone": "$3554.80 - $3556.50",
    "entry_price": 3555.50,
    "stop_loss": 3560.00,
    "take_profit_1": 3549.50,
    "take_profit_2": 3538.50,
    "take_profit_3": 3529.00,
    "lot_management": "40% TP1 +60p (SL→BEP) • 40% TP2 (SL→TP1) • 20% Runner TP3",
    "confluence_note": "Penjelasan 1 kalimat timeframe mana saja yang sepakat di Key Zone Demand & Supply terkuat.",
    "entry_reasons": [
      {"title": "Arah 7 Timeframe", "tag": "6/7 BEARISH", "tone": "bearish", "detail": "Penjelasan singkat keselarasan HTF (D1/H4/H1), ITF (M30/M15), dan LTF (M5/M1)."},
      {"title": "Alasan Key Zone", "tag": "LIMIT KEY ZONE", "tone": "cyan", "detail": "Menunggu di zona Supply/Demand asli (tidak terlalu dekat spot) dengan bukti reaksi berulang."},
      {"title": "Proteksi SL Ketat", "tag": "-45 pips", "tone": "bearish", "detail": "SL ditaruh tepat di luar ekor zona Supply/Demand dalam batas ketat 30–50 pips."},
      {"title": "Target TP1–TP3", "tag": "TP1 +60p", "tone": "bullish", "detail": "TP1 +60 pips langsung kunci 40% & BEP, TP2 & TP3 membidik level struktur lawan asli."}
    ],
    "technical_rationale": "Ringkasan 2 kalimat utuh alasan setup Key-Zone Sniper berdasarkan 7 timeframe, bukti reaksi zona, dan risk management.",
    "invalidation_level": "Close candle M15 di atas $3560.00 membatalkan setup ini."
  },
  "risk_factors": [
    "Faktor risiko 1",
    "Faktor risiko 2"
  ],
  "sources": [
    "Analisis Top-Down 7 Timeframe (M1, M5, M15, M30, H1, H4, D1) & ATR(14)",
    "Kalender Ekonomi ForexFactory",
    "Arus Berita Global & Geopolitik XAU/USD"
  ]
}
"""


class AIAgentEngine:
    @staticmethod
    async def synthesize_market_bias(
        symbol: str,
        price_snapshot: Dict[str, Any],
        technical_data: Dict[str, Any],
        economic_events: List[Dict[str, Any]],
        news_articles: List[Dict[str, Any]],
        mtf_technical: Optional[Dict[str, Any]] = None,
        macro_context: Optional[Dict[str, Any]] = None,
        learning_profile: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Synthesizes multi-timeframe scalping + 3-pillar data using:
        1. Anthropic Claude API (Sonnet 4.5 / Haiku 4.5) when valid ANTHROPIC_API_KEY is configured
        2. Gemini API (if configured)
        3. OpenRouter AI Gateway (if configured)
        4. Built-in ATR & Multi-Timeframe Quantitative Key-Zone Sniper Engine + Macro/Intermarket
        Always followed by a smart non-destructive physics & pip sanitizer.
        """
        curr_price = float(price_snapshot.get("current_price", 0.0) or technical_data.get("latest_price", 3560.0))
        mtf = mtf_technical or {}
        m1_tech = mtf.get("1m") or mtf.get("5m") or technical_data
        m5_tech = mtf.get("5m") or technical_data
        m15_tech = mtf.get("15m") or technical_data
        m30_tech = mtf.get("30m") or m15_tech
        h1_tech = mtf.get("1h") or technical_data
        h4_tech = mtf.get("4h") or h1_tech
        d1_tech = mtf.get("1d") or h4_tech
        confluence = mtf.get("confluence") or {}
        mctx = macro_context or {}

        payload_data = {
            "symbol": symbol,
            "current_price": curr_price,
            "session": m15_tech.get("session_name", "Global Session"),
            "session_volatility": m15_tech.get("session_volatility", "MEDIUM"),
            "intermarket_live": mctx.get("intermarket", {}),
            "economic_surprise_analysis": mctx.get("fundamental", {}),
            "geopolitical_intelligence": mctx.get("geopolitical", {}),
            "historical_news_reactions": mctx.get("historical_reactions", {}),
            "top_down_alignment": {
                "alignment_label": confluence.get("alignment_label", ""),
                "htf_bias_d1_h4_h1": confluence.get("htf_bias", h1_tech.get("trend_direction")),
                "itf_bias_m30_m15": confluence.get("itf_bias", m15_tech.get("trend_direction")),
                "ltf_bias_m5_m1": confluence.get("ltf_bias", m5_tech.get("trend_direction")),
                "mtf_score": confluence.get("mtf_score", 0.0),
            },
            "all_7_timeframes_comparison": confluence.get("overview", []),
            "confluence_demand_zones": confluence.get("confluence_supports", []),
            "confluence_supply_zones": confluence.get("confluence_resistances", []),
            "institutional_technical_suite": {
                "methodology_confluence": confluence.get("methodology_confluence", {}),
                "m15_smc": m15_tech.get("smc_structure", {}),
                "h1_smc": h1_tech.get("smc_structure", {}),
                "m15_order_blocks": m15_tech.get("order_blocks", {}),
                "m15_fvg": m15_tech.get("fair_value_gaps", {}),
                "liquidity_sweeps": m15_tech.get("liquidity", {}),
                "premium_discount_ote": h1_tech.get("premium_discount_ote") or m15_tech.get("premium_discount_ote", {}),
                "mmxm_model": h1_tech.get("mmxm") or m15_tech.get("mmxm", {}),
                "macd_vwap_divergence": m15_tech.get("macd_vwap_div", {}),
                "m15_pivot_points": m15_tech.get("pivot_points", {}),
                "m15_bollinger_bands": m15_tech.get("bollinger_bands", {}),
                "m15_stochastic": m15_tech.get("stochastic", {}),
                "m15_chart_pattern": m15_tech.get("chart_pattern", {}),
                "m15_analyzed_zones": m15_tech.get("analyzed_zones", []),
            },
            "execution_detail": {
                "m1_trigger": {"trend": m1_tech.get("trend_direction"), "rsi": m1_tech.get("rsi_14"), "ema9": m1_tech.get("ema_9"), "pa": m1_tech.get("price_action")},
                "m5_structure": {"trend": m5_tech.get("trend_direction"), "rsi": m5_tech.get("rsi_14"), "ema9": m5_tech.get("ema_9"), "ema21": m5_tech.get("ema_21"), "pa": m5_tech.get("price_action_note")},
                "m15_atr_swings": {"atr_14": m15_tech.get("atr_14"), "atr_pips": m15_tech.get("atr_pips"), "swing_lows": m15_tech.get("swing_lows", []), "swing_highs": m15_tech.get("swing_highs", [])},
                "m30_h1_intraday": {"m30_trend": m30_tech.get("trend_direction"), "h1_trend": h1_tech.get("trend_direction"), "h4_trend": h4_tech.get("trend_direction"), "d1_trend": d1_tech.get("trend_direction")},
            },
            "upcoming_and_recent_economic_events": economic_events[:10],
            "recent_news_sentiment": news_articles[:8],
            "self_evaluation_memory": learning_profile or {},
        }

        # 1. Try Anthropic Claude API if valid key exists
        if settings.ANTHROPIC_API_KEY and not settings.ANTHROPIC_API_KEY.startswith("your-"):
            try:
                raw_claude = await AIAgentEngine._call_claude_api(payload_data)
                sanitized = AIAgentEngine._sanitize_and_validate_trade_setup(
                    raw_claude,
                    curr_price=curr_price,
                    technical_data=h1_tech,
                    m15_data=m15_tech,
                    m5_data=m5_tech,
                    mtf_technical=mtf,
                    economic_events=economic_events,
                    news_articles=news_articles,
                    learning_profile=learning_profile,
                )
                logger.info("[AIAgentEngine] Claude 7-TF MTF scalping analysis synthesized & validated!")
                return sanitized
            except Exception as e:
                logger.warning(f"Claude API failed, falling back: {e}")

        # 2. Try Gemini API if key exists
        if settings.GEMINI_API_KEY:
            try:
                raw_gemini = await AIAgentEngine._call_gemini_api(payload_data)
                sanitized = AIAgentEngine._sanitize_and_validate_trade_setup(
                    raw_gemini,
                    curr_price=curr_price,
                    technical_data=h1_tech,
                    m15_data=m15_tech,
                    m5_data=m5_tech,
                    mtf_technical=mtf,
                    economic_events=economic_events,
                    news_articles=news_articles,
                    learning_profile=learning_profile,
                )
                logger.info("[AIAgentEngine] Gemini 7-TF scalping analysis synthesized & validated!")
                return sanitized
            except Exception as e:
                logger.warning(f"Gemini API failed, trying OpenRouter fallback: {e}")

        # 3. Try OpenRouter API if key exists
        if settings.OPENROUTER_API_KEY:
            try:
                raw_openrouter = await AIAgentEngine._call_openrouter_api(payload_data)
                sanitized = AIAgentEngine._sanitize_and_validate_trade_setup(
                    raw_openrouter,
                    curr_price=curr_price,
                    technical_data=h1_tech,
                    m15_data=m15_tech,
                    m5_data=m5_tech,
                    mtf_technical=mtf,
                    economic_events=economic_events,
                    news_articles=news_articles,
                    learning_profile=learning_profile,
                )
                logger.info("[AIAgentEngine] OpenRouter 7-TF scalping analysis synthesized & validated!")
                return sanitized
            except Exception as e:
                logger.warning(f"OpenRouter API failed, falling back to quantitative 7-TF scalping engine: {e}")

        # 4. Built-in 7-Timeframe ATR & Confluence Quantitative Key-Zone Sniper Engine + Live Macro
        raw_heuristic = AIAgentEngine._heuristic_synthesis(
            symbol=symbol,
            price_snapshot=price_snapshot,
            technical_data=h1_tech,
            economic_events=economic_events,
            news_articles=news_articles,
            m15_data=m15_tech,
            m5_data=m5_tech,
            mtf_technical=mtf,
            macro_context=mctx,
            learning_profile=learning_profile,
        )
        return AIAgentEngine._sanitize_and_validate_trade_setup(
            raw_heuristic,
            curr_price=curr_price,
            technical_data=h1_tech,
            m15_data=m15_tech,
            m5_data=m5_tech,
            mtf_technical=mtf,
            economic_events=economic_events,
            news_articles=news_articles,
            learning_profile=learning_profile,
        )

    @staticmethod
    async def _call_claude_api(data: Dict[str, Any]) -> Dict[str, Any]:
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": settings.ANTHROPIC_API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        # Claude Sonnet 4.5 first for sharp multi-timeframe reasoning, Haiku 4.5 as fast fallback
        models = [
            "claude-sonnet-4-5-20250929",
            "claude-haiku-4-5-20251001",
        ]
        last_error = None
        for model in models:
            body = {
                "model": model,
                "max_tokens": 2048,
                "temperature": 0.2,
                "system": SYSTEM_PROMPT,
                "messages": [
                    {
                        "role": "user",
                        "content": (
                            "Analisis data multi-timeframe XAU/USD berikut dan hasilkan setup DIRECT SCALPING "
                            "(Entry, SL, TP1, TP2, TP3) dalam format JSON valid:\n"
                            f"{json.dumps(data, default=str)}"
                        ),
                    }
                ],
            }
            try:
                async with httpx.AsyncClient(timeout=12.0) as client:
                    resp = await client.post(url, json=body, headers=headers)
                    if resp.status_code == 200:
                        res_json = resp.json()
                        content_text = res_json["content"][0]["text"].strip()
                        s_idx = content_text.find("{")
                        e_idx = content_text.rfind("}")
                        clean_json = content_text[s_idx:e_idx + 1] if (s_idx != -1 and e_idx > s_idx) else content_text
                        parsed = json.loads(clean_json)
                        logger.info(f"[AIAgentEngine] Anthropic {model} scalping analysis synthesized!")
                        return parsed
                    elif resp.status_code == 401:
                        # Don't waste time retrying another model if API key itself is invalid
                        raise RuntimeError(f"Anthropic HTTP 401 invalid API key")
                    else:
                        last_error = f"HTTP {resp.status_code}: {resp.text[:180]}"
                        logger.warning(f"Claude {model} returned {last_error}")
            except RuntimeError:
                raise
            except Exception as e:
                last_error = e
                logger.warning(f"Claude {model} call error: {e}")

        raise RuntimeError(f"All Claude models failed. Last error: {last_error}")

    @staticmethod
    async def _call_gemini_api(data: Dict[str, Any]) -> Dict[str, Any]:
        # Verified live Google Gemini 3.x models (gemini-2.0/1.5 deprecated 404)
        models = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash"]
        last_error = None

        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={settings.GEMINI_API_KEY}"
            body = {
                "contents": [
                    {
                        "role": "user",
                        "parts": [
                            {"text": SYSTEM_PROMPT},
                            {"text": f"Analisis data multi-timeframe XAU/USD berikut dan hasilkan JSON scalping:\n{json.dumps(data, default=str)}"},
                        ],
                    }
                ],
                "generationConfig": {
                    "response_mime_type": "application/json",
                    "temperature": 0.2,
                },
            }
            try:
                async with httpx.AsyncClient(timeout=12.0) as client:
                    resp = await client.post(url, json=body)
                    if resp.status_code == 200:
                        res_json = resp.json()
                        candidates = res_json.get("candidates", [])
                        if candidates and "content" in candidates[0]:
                            parts = candidates[0]["content"].get("parts", [])
                            if parts and "text" in parts[0]:
                                content_text = parts[0]["text"].strip()
                                s_idx = content_text.find("{")
                                e_idx = content_text.rfind("}")
                                if s_idx != -1 and e_idx > s_idx:
                                    content_text = content_text[s_idx:e_idx + 1]
                                parsed = json.loads(content_text.strip())
                                logger.info(f"[AIAgentEngine] Gemini/{model} 7-TF analysis synthesized!")
                                return parsed
                    elif resp.status_code in (401, 403):
                        raise RuntimeError(f"Gemini HTTP {resp.status_code} invalid/unauthorized key")
                    else:
                        last_error = f"{model} HTTP {resp.status_code}"
            except RuntimeError:
                raise
            except Exception as e:
                last_error = str(e)
                continue

        raise RuntimeError(f"All Gemini models failed: {last_error}")

    @staticmethod
    async def _call_openrouter_api(data: Dict[str, Any]) -> Dict[str, Any]:
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
            "HTTP-Referer": "https://xau.ditzy.biz.id",
            "X-Title": "XAUUSD RADAR - Institutional Scalping Engine",
        }
        or_models = [
            "google/gemini-2.5-flash",
            "deepseek/deepseek-chat-v3-0324:free",
            "google/gemma-4-31b-it:free",
        ]
        last_error: Any = None
        for model in or_models:
            try:
                body = {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {
                            "role": "user",
                            "content": (
                                "Analisis data multi-timeframe XAU/USD berikut dan hasilkan setup DIRECT SCALPING "
                                "(Entry, SL, TP1, TP2, TP3) dalam format JSON valid:\n"
                                f"{json.dumps(data, default=str)}"
                            ),
                        },
                    ],
                    "max_tokens": 2048,
                    "temperature": 0.2,
                    "response_format": {"type": "json_object"},
                }
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(url, json=body, headers=headers)
                    if resp.status_code == 200:
                        res_json = resp.json()
                        content_text = res_json.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                        if not content_text:
                            continue
                        s_idx = content_text.find("{")
                        e_idx = content_text.rfind("}")
                        if s_idx != -1 and e_idx > s_idx:
                            content_text = content_text[s_idx:e_idx + 1]
                        parsed = json.loads(content_text.strip())
                        logger.info(f"[AIAgentEngine] OpenRouter/{model} scalping analysis synthesized!")
                        return parsed
                    elif resp.status_code == 401:
                        raise RuntimeError("OpenRouter HTTP 401 invalid key")
                    else:
                        last_error = f"HTTP {resp.status_code}"
            except RuntimeError:
                raise
            except Exception as e:
                last_error = str(e)

        raise RuntimeError(f"All OpenRouter models failed. Last error: {last_error}")

    @staticmethod
    def _has_imminent_high_impact_event(economic_events: List[Dict[str, Any]], minutes_window: int = 15) -> Optional[str]:
        """Returns event title if a HIGH impact USD news release occurs within minutes_window."""
        now = datetime.now(timezone.utc)
        for ev in economic_events or []:
            if str(ev.get("impact_level", "")).upper() != "HIGH":
                continue
            sched_raw = ev.get("scheduled_at")
            if not sched_raw:
                continue
            try:
                if isinstance(sched_raw, datetime):
                    sched = sched_raw
                else:
                    sched = datetime.fromisoformat(str(sched_raw).replace("Z", "+00:00"))
                if sched.tzinfo is None:
                    sched = sched.replace(tzinfo=timezone.utc)
                diff_min = (sched - now).total_seconds() / 60.0
                if -5.0 <= diff_min <= float(minutes_window):
                    return str(ev.get("event_title", "High-Impact USD News"))
            except Exception:
                continue
        return None

    @staticmethod
    def _heuristic_synthesis(
        symbol: str,
        price_snapshot: Dict[str, Any],
        technical_data: Dict[str, Any],
        economic_events: List[Dict[str, Any]],
        news_articles: List[Dict[str, Any]],
        m15_data: Optional[Dict[str, Any]] = None,
        m5_data: Optional[Dict[str, Any]] = None,
        mtf_technical: Optional[Dict[str, Any]] = None,
        macro_context: Optional[Dict[str, Any]] = None,
        learning_profile: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Quantitative 7-Timeframe Top-Down (M1, M5, M15, M30, H1, H4, D1) Confluence Scalping Synthesizer.
        Weights HTF macro structure (D1/H4/H1), ITF intraday swings (M30/M15), and LTF sniper triggers (M5/M1).
        """
        curr_price = float(price_snapshot.get("current_price", 0.0) or technical_data.get("latest_price", 3560.0))
        mtf = mtf_technical or {}
        m1 = mtf.get("1m") or m5_data or technical_data
        m15 = m15_data or mtf.get("15m") or technical_data
        m5 = m5_data or mtf.get("5m") or m15
        m30 = mtf.get("30m") or m15
        h4 = mtf.get("4h") or technical_data
        d1 = mtf.get("1d") or h4
        confluence = mtf.get("confluence") or {}

        # 1. 7-Timeframe Weighted Technical Score (-1.0 to +1.0)
        def dir_to_score(d: str) -> float:
            u = str(d or "").upper()
            return 0.85 if u == "BULLISH" else (-0.85 if u == "BEARISH" else 0.0)

        if "mtf_score" in confluence:
            base_mtf = float(confluence["mtf_score"])
        else:
            base_mtf = (
                dir_to_score(d1.get("trend_direction", "SIDEWAYS")) * 0.20
                + dir_to_score(h4.get("trend_direction", "SIDEWAYS")) * 0.18
                + dir_to_score(technical_data.get("trend_direction", "SIDEWAYS")) * 0.17
                + dir_to_score(m30.get("trend_direction", "SIDEWAYS")) * 0.15
                + dir_to_score(m15.get("trend_direction", "SIDEWAYS")) * 0.13
                + dir_to_score(m5.get("trend_direction", "SIDEWAYS")) * 0.10
                + dir_to_score(m1.get("trend_direction", "SIDEWAYS")) * 0.07
            )

        # Add Price Action micro-trigger nudge on M1/M5/M15
        pa = str(m1.get("price_action") or m5.get("price_action") or m15.get("price_action") or "").upper()
        pa_boost = 0.0
        if pa in ("BULLISH_REJECTION", "BULLISH_ENGULFING", "BULLISH_IMPULSE"):
            pa_boost = 0.25
        elif pa in ("BEARISH_REJECTION", "BEARISH_ENGULFING", "BEARISH_IMPULSE"):
            pa_boost = -0.25

        # Add RSI oversold/overbought scalping & HTF exhaustion reversal edge (100% symmetrical BUY/SELL)
        m15_rsi = m15.get("rsi_14")
        h1_rsi = technical_data.get("rsi_14")
        h4_rsi = h4.get("rsi_14")
        m1_dir = str(m1.get("trend_direction", "SIDEWAYS")).upper()
        m5_dir = str(m5.get("trend_direction", "SIDEWAYS")).upper()
        rsi_edge = 0.0
        if isinstance(m15_rsi, (int, float)):
            if m15_rsi <= 34:
                rsi_edge = 0.28
            elif m15_rsi >= 66:
                rsi_edge = -0.28
            elif 52 <= m15_rsi < 66:
                rsi_edge = 0.12
            elif 34 < m15_rsi <= 48:
                rsi_edge = -0.12

        # Extreme HTF exhaustion + LTF momentum shift (prevents stubborn one-sided bias at major bottoms/tops)
        htf_oversold = (
            (isinstance(h1_rsi, (int, float)) and h1_rsi <= 29)
            or (isinstance(h4_rsi, (int, float)) and h4_rsi <= 29)
        )
        htf_overbought = (
            (isinstance(h1_rsi, (int, float)) and h1_rsi >= 71)
            or (isinstance(h4_rsi, (int, float)) and h4_rsi >= 71)
        )
        ltf_bull_shift = (m1_dir == "BULLISH" and m5_dir == "BULLISH") or (pa_boost > 0 and m5_dir == "BULLISH")
        ltf_bear_shift = (m1_dir == "BEARISH" and m5_dir == "BEARISH") or (pa_boost < 0 and m5_dir == "BEARISH")

        if htf_oversold and ltf_bull_shift:
            rsi_edge += 0.34
        elif htf_overbought and ltf_bear_shift:
            rsi_edge -= 0.34

        # Momentum Guard: when M5 + M15 BOTH surge decisively (prevents stepping in front of vertical London/NY breakouts)
        m15_dir = str(m15.get("trend_direction", "SIDEWAYS")).upper()
        m5_rsi = m5.get("rsi_14")
        if m5_dir == "BULLISH" and m15_dir == "BULLISH" and isinstance(m5_rsi, (int, float)) and m5_rsi >= 60:
            rsi_edge += 0.38
        elif m5_dir == "BEARISH" and m15_dir == "BEARISH" and isinstance(m5_rsi, (int, float)) and m5_rsi <= 40:
            rsi_edge -= 0.38

        # Institutional Multi-Methodology Blend (SNR + SMC BOS/CHoCH + OB/FVG + MMXM + OTE + MACD/VWAP/Div)
        meth_conf = confluence.get("methodology_confluence") or {}
        meth_score = float(meth_conf.get("methodology_score") or 0.0)
        tech_score = max(-1.0, min(1.0, (base_mtf * 0.55) + (meth_score * 0.45) + (pa_boost * 0.65) + (rsi_edge * 0.65)))

        # 2. Geopolitical Sentiment Score (-1.0 to 1.0) — Time-Decayed, Theme-Aware & Contrast-Safe
        mctx = macro_context or {}
        geo_eval = mctx.get("geopolitical") or {}
        fund_eval = mctx.get("fundamental") or {}
        intermarket = mctx.get("intermarket") or {}
        hist_eval = mctx.get("historical_reactions") or {}

        if "geo_score" in geo_eval:
            geo_score = float(geo_eval["geo_score"])
        else:
            news_scores = [float(n.get("sentiment_score", 0.0) or 0.0) for n in news_articles]
            geo_score = sum(news_scores) / len(news_scores) if news_scores else 0.0

        # 3. Fundamental Score (-1.0 to 1.0) — Live Intermarket (DXY/US10Y) + Numeric Actual vs Forecast Surprises
        if "fund_score" in fund_eval:
            fund_score = float(fund_eval["fund_score"])
        else:
            fund_score = 0.0
            for event in economic_events:
                impact = str(event.get("sentiment_impact", "") or "").upper()
                if "BULLISH_GOLD" in impact or "BEARISH_USD" in impact:
                    fund_score += 0.22
                elif "BEARISH_GOLD" in impact or "BULLISH_USD" in impact:
                    fund_score -= 0.22
            fund_score = max(-1.0, min(1.0, fund_score))

        # Weighted 3-Pillar Composite Score (Technical 54% + Fundamental/Intermarket 26% + Geopolitical 20%)
        composite_score = (tech_score * 0.54) + (fund_score * 0.26) + (geo_score * 0.20)

        # Confluence Support & Resistance from all 7 TFs
        conf_sups = confluence.get("confluence_supports") or []
        conf_ress = confluence.get("confluence_resistances") or []
        supports = [c["price"] for c in conf_sups] or m15.get("support_levels") or technical_data.get("support_levels") or [round(curr_price - 8.0, 2)]
        resistances = [c["price"] for c in conf_ress] or m15.get("resistance_levels") or technical_data.get("resistance_levels") or [round(curr_price + 8.0, 2)]
        nearest_sup = max([s for s in supports if s < curr_price], default=round(curr_price - 8.0, 2))
        nearest_res = min([r for r in resistances if r > curr_price], default=round(curr_price + 8.0, 2))
        dist_sup = curr_price - nearest_sup
        dist_res = nearest_res - curr_price

        if abs(composite_score) < 0.18:
            if dist_sup < dist_res * 0.65 and dist_sup <= 8.0:
                composite_score += 0.22
            elif dist_res < dist_sup * 0.65 and dist_res <= 8.0:
                composite_score -= 0.22

        session_name = m15.get("session_name", "Global Session")
        align_label = confluence.get("alignment_label", "MTF 7-TF")

        meth_lbl = (
            f"Grade {meth_conf.get('confluence_grade', '-')} • "
            f"MMXM {meth_conf.get('mmxm_model', 'NEUTRAL')} • "
            f"SMC {meth_conf.get('smc_m15', 'CONSOLIDATION')} • "
            f"{meth_conf.get('range_zone', 'EQUILIBRIUM')} {meth_conf.get('range_pct', 50):.0f}%"
        )

        if composite_score >= 0.12:
            bias = "BULLISH"
            confidence = int(64 + min(30, abs(composite_score) * 32))
            summary = (
                f"Konfluensi Multi-Teknikal ({meth_lbl} | {align_label}) pada {session_name} mengonfirmasi bias BUY {symbol} "
                f"menuju zona Demand/SMC di sekitar ${nearest_sup:.2f}."
            )
        elif composite_score <= -0.12:
            bias = "BEARISH"
            confidence = int(64 + min(30, abs(composite_score) * 32))
            summary = (
                f"Konfluensi Multi-Teknikal ({meth_lbl} | {align_label}) pada {session_name} mengonfirmasi bias SELL {symbol} "
                f"menuju zona Supply/SMC di sekitar ${nearest_res:.2f}."
            )
        else:
            bias = "BULLISH" if (dist_sup <= dist_res) else "BEARISH"
            confidence = 60
            summary = (
                f"Struktur {meth_lbl} ({align_label}) berkonsolidasi di ${nearest_sup:.2f}–${nearest_res:.2f}; "
                f"setup diarahkan ke sisi {bias} dengan konfirmasi batas luar zona & SL ketat 30–50p."
            )

        confidence = max(55, min(94, confidence))

        trade_setup = AIAgentEngine._generate_trade_setup(
            symbol=symbol,
            curr_price=curr_price,
            bias=bias,
            supports=supports,
            resistances=resistances,
            technical_data=technical_data,
            m15_data=m15,
            m5_data=m5,
            mtf_technical=mtf,
            economic_events=economic_events,
            news_articles=news_articles,
        )

        sources = [
            f"8 Pilar Teknikal: SNR/Flip + Pivot/Pattern + BB/EMA + Stoch/MACD/VWAP + SMC (BOS/OB/FVG) + MMXM ({meth_conf.get('mmxm_model', 'NEUTRAL')}) + OTE",
            f"Perbandingan 7 Timeframe (M1–D1: {align_label}) • ATR M15 {m15.get('atr_pips', 35.0)} pips",
        ]
        if economic_events:
            sources.append(f"Kalender Ekonomi: {economic_events[0].get('event_title', 'Agenda Makro')}")
        if news_articles:
            sources.append(f"Berita Global: {news_articles[0].get('title', 'Headline')[:55]}")

        risks = [
            "Lonjakan spread & whipsaw saat rilis data ekonomi High-Impact AS (NFP/CPI/PCE/FOMC).",
            f"Penembusan candle M15 melewati batas invalidasi ${trade_setup['stop_loss']:.2f} membatalkan setup.",
        ]

        fund_notes_real = str(fund_eval.get("summary") or "").strip()
        hist_summary = str(hist_eval.get("summary") or "").strip()
        if fund_notes_real and hist_summary:
            final_fund_notes = f"{fund_notes_real} {hist_summary}"
        elif fund_notes_real:
            final_fund_notes = fund_notes_real
        else:
            final_fund_notes = (
                "Ekspektasi kebijakan suku bunga The Fed, imbal hasil Treasury AS, serta perbandingan "
                "Actual vs Forecast kalender ekonomi terdekat membentuk sentimen dasar XAU/USD."
            )

        geo_notes_real = str(geo_eval.get("summary") or "").strip()
        final_geo_notes = geo_notes_real if geo_notes_real else (
            "Dinamika geopolitik global dan aliran aset safe-haven tetap menjadi penopang volatilitas intraday emas."
        )

        if intermarket.get("market_regime_evidence"):
            sources.append(f"Intermarket Live: {intermarket['market_regime_evidence']}")

        return {
            "bias": bias,
            "confidence_score": confidence,
            "summary": summary,
            "fundamental_notes": final_fund_notes,
            "geopolitical_notes": final_geo_notes,
            "technical_notes": (
                f"HTF (D1 {d1.get('trend_direction', '-')}, H4 {h4.get('trend_direction', '-')}, H1 {technical_data.get('trend_direction', '-')}) | "
                f"ITF (M30 {m30.get('trend_direction', '-')}, M15 {m15.get('trend_direction', '-')}) | "
                f"LTF (M5 {m5.get('trend_direction', '-')}, M1 {m1.get('trend_direction', '-')}). "
                f"{confluence.get('confluence_note', '')}"
            ),
            "key_levels": {
                "support": supports[:2],
                "resistance": resistances[:2],
            },
            "trade_setup": trade_setup,
            "risk_factors": risks,
            "sources": sources,
        }

    @staticmethod
    def _build_entry_reasons(
        action: str,
        execution_type: str,
        entry_zone: str,
        entry_price: float,
        stop_loss: float,
        tp1: float,
        tp2: float,
        tp3: float,
        risk: float,
        reward1: float,
        reward2: float,
        reward3: float,
        rrr: str,
        session_name: str,
        confluence: Dict[str, Any],
        entry_source_detail: str = "",
        sl_source_detail: str = "",
        tp2_source_detail: str = "",
    ) -> List[Dict[str, str]]:
        """Builds 4 clear, easy-to-understand Indonesian reasons explaining WHY this Sniper setup was chosen."""
        align_label = str(confluence.get("alignment_label") or "M1–D1 MTF")
        htf = str(confluence.get("htf_bias") or "SIDEWAYS")
        itf = str(confluence.get("itf_bias") or "SIDEWAYS")
        ltf = str(confluence.get("ltf_bias") or "SIDEWAYS")

        risk_p = round(risk * 10.0)
        r1_p = round(reward1 * 10.0)
        r2_p = round(reward2 * 10.0)
        r3_p = round(reward3 * 10.0)
        rrr_tp1 = round(reward1 / risk, 1) if risk > 0 else 1.5

        if action == "WAIT":
            return [
                {
                    "title": "Perlindungan News",
                    "tag": "STANDBY",
                    "tone": "gold",
                    "detail": entry_source_detail or "Rilis berita ekonomi High-Impact segera berlangsung; spread & spike rawan menyapu SL ketat.",
                },
                {
                    "title": "Arah 7 Timeframe",
                    "tag": align_label.split("•")[0].strip(),
                    "tone": "gold",
                    "detail": f"Peta arah saat ini: HTF (D1/H4/H1) {htf}, ITF (M30/M15) {itf}, dan LTF (M5/M1) {ltf}.",
                },
                {
                    "title": "Rencana Sniper",
                    "tag": "SL 30–50p",
                    "tone": "cyan",
                    "detail": "Tunggu volatilitas mereda dan candle M5/M15 kembali tenang sebelum memasang entry sniper.",
                },
            ]

        dir_word = "naik (BUY)" if action == "BUY" else "turun (SELL)"
        dir_tone = "bullish" if action == "BUY" else "bearish"
        short_align = align_label.split("•")[0].strip()
        meth_conf = confluence.get("methodology_confluence") or {}
        smc_m15 = str(meth_conf.get("smc_m15") or "")
        mmxm_lbl = str(meth_conf.get("mmxm_model") or "")
        rng_lbl = str(meth_conf.get("range_zone") or "")
        rng_pct = meth_conf.get("range_pct")
        macd_lbl = str(meth_conf.get("macd_bias") or "")
        vwap_lbl = str(meth_conf.get("vwap_pos") or "")
        bb_lbl = str(meth_conf.get("bb_position") or "")
        stoch_lbl = str(meth_conf.get("stoch_signal") or "")
        pat_lbl = str(meth_conf.get("chart_pattern") or "")
        grade_lbl = str(meth_conf.get("confluence_grade") or "")

        suite_summary = ""
        if smc_m15 or mmxm_lbl or bb_lbl:
            suite_summary = (
                f" 8 Pilar ({grade_lbl}): SMC={smc_m15}, MMXM={mmxm_lbl}, "
                f"BB={bb_lbl}, Stoch={stoch_lbl}, Pattern={pat_lbl}, "
                f"{rng_lbl} ({rng_pct:.0f}%), MACD={macd_lbl}/VWAP={vwap_lbl}."
                if isinstance(rng_pct, (int, float))
                else f" 8 Pilar ({grade_lbl}): SMC={smc_m15}, MMXM={mmxm_lbl}, BB={bb_lbl}, MACD={macd_lbl}."
            )

        if htf == itf == ltf and htf in ("BULLISH", "BEARISH"):
            tf_detail = (
                f"Seluruh lapisan kompak {htf}: HTF {htf}, ITF {itf}, LTF {ltf}.{suite_summary} "
                f"Mendukung eksekusi {dir_word} berkonfluensi tinggi."
            )
        else:
            tf_detail = (
                f"Top-Down 7 TF: HTF {htf}, ITF {itf}, LTF {ltf}.{suite_summary} "
                f"Eksekusi {dir_word} disaring lintas 8 pilar (SNR + Pivot/Pattern + BB/EMA + Stoch/MACD + SMC + OTE)."
            )

        if execution_type == "INSTANT":
            entry_tag = f"MULTI-TEKNIKAL • {grade_lbl or 'NOW'}"
            default_entry_detail = (
                f"Harga menyentuh zona konfluensi SNR/Pivot/OB/FVG/BB dengan konfirmasi M1/M5 — "
                f"siap eksekusi di {entry_zone} tanpa mengejar harga."
            )
        else:
            entry_tag = f"ZONA KONFLUENSI • {grade_lbl or 'LIMIT'}"
            default_entry_detail = (
                f"Anti-kejar harga: menunggu retest ke zona konfluensi SNR/Pivot/OB/FVG/BB/OTE {entry_zone} "
                f"agar SL ketat 30–50p terlindungi di balik struktur."
            )

        sl_side = "di bawah" if action == "BUY" else "di atas"
        default_sl_detail = (
            f"SL ketat di ${stop_loss:.2f} (-{risk_p:.0f} pips) {sl_side} struktur zona & swing — "
            f"terjaga di batas Money Management 30–50 pips ({session_name})."
        )

        tp2_hint = f" • {tp2_source_detail}" if tp2_source_detail else " • Liquidity Pool / Pivot / H1 SNR"
        tp_detail = (
            f"TP1 +{r1_p:.0f}p di ${tp1:.2f} (50% lot, RRR 1:{rrr_tp1} → SL→BEP+5p). "
            f"TP2 ${tp2:.2f} (+{r2_p:.0f}p{tp2_hint}, 30% → SL→TP1) & TP3 ${tp3:.2f} (+{r3_p:.0f}p, 20% runner)."
        )

        return [
            {"title": "Konfluensi 7-TF & 8 Pilar", "tag": short_align, "tone": dir_tone, "detail": tf_detail},
            {"title": "Zona SNR / Pivot / OB / BB / OTE", "tag": entry_tag, "tone": "cyan", "detail": entry_source_detail or default_entry_detail},
            {"title": "Proteksi SL Ketat (MM)", "tag": f"-{risk_p:.0f} pips", "tone": "bearish", "detail": sl_source_detail or default_sl_detail},
            {"title": "Target TP1–TP3 & Likuiditas", "tag": f"TP1 +{r1_p:.0f}p • {rrr}", "tone": "bullish", "detail": tp_detail},
        ]

    @staticmethod
    def _build_counter_setup(
        primary_action: str,
        curr_price: float,
        primary_entry: float,
        primary_sl: float,
        base_risk: float,
        atr_m15: float,
        conf_sups: List[Dict[str, Any]],
        conf_ress: List[Dict[str, Any]],
        target_sups_raw: List[tuple[float, str]],
        target_ress_raw: List[tuple[float, str]],
    ) -> Dict[str, Any]:
        """
        Builds a complete opposing Key-Zone Sniper plan (BUY LIMIT at Key Demand when Primary is SELL,
        or SELL LIMIT at Key Supply when Primary is BUY) so traders ALWAYS have a clear, disciplined
        two-sided roadmap with exact trigger criteria ('Kapan Harus BUY / SELL?').
        """
        opp_action = "BUY" if primary_action != "BUY" else "SELL"
        min_sl = 3.00
        max_sl = 5.00
        risk = round(max(min_sl, min(max_sl, base_risk)), 2)

        def pick_zone(zones: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
            safe = [
                z for z in zones
                if 40.0 <= float(z.get("distance_pips", 0)) <= 450.0
                and (int(z.get("htf_itf_count", 0)) >= 1 or int(z.get("touches", 0)) >= 2)
            ]
            if safe:
                safe.sort(key=lambda z: int(z.get("quality_score", 70)), reverse=True)
                return safe[0]
            wider = [z for z in zones if float(z.get("distance_pips", 0)) >= 35.0]
            return wider[0] if wider else (zones[0] if zones else None)

        if opp_action == "BUY":
            z = pick_zone(conf_sups)
            if z is not None:
                entry_p = round(float(z["price"]), 2)
                e_low = round(max(entry_p - 0.70, float(z.get("low", entry_p - 0.55))), 2)
                e_high = round(min(entry_p + 0.70, float(z.get("high", entry_p + 0.55))), 2)
                q_score = int(z.get("quality_score", 78))
                proof = str(z.get("proof_text") or "Zona Key Demand MTF terkonfirmasi")
            else:
                deep = sorted([lv for lv, _ in target_sups_raw if (curr_price - lv) >= 4.0], reverse=True)
                entry_p = round(deep[0], 2) if deep else round(curr_price - max(6.00, atr_m15 * 0.9), 2)
                e_low = round(entry_p - 0.60, 2)
                e_high = round(entry_p + 0.60, 2)
                q_score = 74
                proof = f"Area Demand struktural M15/H1 (-{round(abs(curr_price - entry_p) * 10):.0f}p di bawah spot)"

            if (e_high - e_low) < 0.80 or (e_high - e_low) > 1.40:
                e_low = round(entry_p - 0.55, 2)
                e_high = round(entry_p + 0.55, 2)

            # Strict 30–50 pips ($3.00–$5.00) SL strictly below e_low
            risk = round(max(min_sl, min(max_sl, max(risk, (entry_p - e_low) + 1.80))), 2)
            sl = round(entry_p - risk, 2)

            tp1_dist = round(max(5.00, risk * 1.35), 2)
            tp1 = round(entry_p + tp1_dist, 2)
            tp2_m = next((round(lv - 0.50, 2) for lv, _ in sorted(target_ress_raw, key=lambda x: x[0]) if (entry_p + 9.50) <= (lv - 0.50) <= (entry_p + 26.00)), None)
            tp2 = tp2_m if tp2_m else round(entry_p + max(11.00, risk * 3.00), 2)
            tp3_m = next((round(lv - 0.60, 2) for lv, _ in sorted(target_ress_raw, key=lambda x: x[0]) if (tp2 + 4.50) <= (lv - 0.60) <= (entry_p + 38.00)), None)
            tp3 = tp3_m if tp3_m else round(max(tp2 + 5.50, entry_p + max(17.00, risk * 4.20)), 2)

            r1 = round(tp1 - entry_p, 2)
            r2 = round(tp2 - entry_p, 2)
            r3 = round(tp3 - entry_p, 2)
            dist_p = round(max(0.0, (curr_price - entry_p) * 10.0), 1)
            breakout_ref = round(max(primary_sl, curr_price + 5.0), 2)
            trigger = (
                f"Kapan BUY valid: (1) Harga turun ke Key Demand ${e_low:.2f}–${e_high:.2f} lalu muncul rejection/engulfing "
                f"buyer M5/M15, ATAU (2) Candle M15/H1 close breakout di atas ${breakout_ref:.2f} (struktur bearish batal)."
            )
            label = "BUY LIMIT (KEY DEMAND)"
        else:
            z = pick_zone(conf_ress)
            if z is not None:
                entry_p = round(float(z["price"]), 2)
                e_low = round(max(entry_p - 0.70, float(z.get("low", entry_p - 0.55))), 2)
                e_high = round(min(entry_p + 0.70, float(z.get("high", entry_p + 0.55))), 2)
                q_score = int(z.get("quality_score", 78))
                proof = str(z.get("proof_text") or "Zona Key Supply MTF terkonfirmasi")
            else:
                deep = sorted([lv for lv, _ in target_ress_raw if (lv - curr_price) >= 4.0])
                entry_p = round(deep[0], 2) if deep else round(curr_price + max(6.00, atr_m15 * 0.9), 2)
                e_low = round(entry_p - 0.60, 2)
                e_high = round(entry_p + 0.60, 2)
                q_score = 74
                proof = f"Area Supply struktural M15/H1 (+{round(abs(entry_p - curr_price) * 10):.0f}p di atas spot)"

            if (e_high - e_low) < 0.80 or (e_high - e_low) > 1.40:
                e_low = round(entry_p - 0.55, 2)
                e_high = round(entry_p + 0.55, 2)

            # Strict 30–50 pips ($3.00–$5.00) SL strictly above e_high
            risk = round(max(min_sl, min(max_sl, max(risk, (e_high - entry_p) + 1.80))), 2)
            sl = round(entry_p + risk, 2)

            tp1_dist = round(max(5.00, risk * 1.35), 2)
            tp1 = round(entry_p - tp1_dist, 2)
            tp2_m = next((round(lv + 0.50, 2) for lv, _ in sorted(target_sups_raw, key=lambda x: x[0], reverse=True) if (entry_p - 26.00) <= (lv + 0.50) <= (entry_p - 9.50)), None)
            tp2 = tp2_m if tp2_m else round(entry_p - max(11.00, risk * 3.00), 2)
            tp3_m = next((round(lv + 0.60, 2) for lv, _ in sorted(target_sups_raw, key=lambda x: x[0], reverse=True) if (entry_p - 38.00) <= (lv + 0.60) <= (tp2 - 4.50)), None)
            tp3 = tp3_m if tp3_m else round(min(tp2 - 5.50, entry_p - max(17.00, risk * 4.20)), 2)

            r1 = round(entry_p - tp1, 2)
            r2 = round(entry_p - tp2, 2)
            r3 = round(entry_p - tp3, 2)
            dist_p = round(max(0.0, (entry_p - curr_price) * 10.0), 1)
            breakdown_ref = round(min(primary_sl, curr_price - 5.0), 2)
            trigger = (
                f"Kapan SELL valid: (1) Harga naik ke Key Supply ${e_low:.2f}–${e_high:.2f} lalu muncul rejection/engulfing "
                f"seller M5/M15, ATAU (2) Candle M15/H1 close breakdown di bawah ${breakdown_ref:.2f} (struktur bullish patah)."
            )
            label = "SELL LIMIT (KEY SUPPLY)"

        return {
            "action": opp_action,
            "action_label": label,
            "execution_type": "LIMIT",
            "entry_zone": f"${e_low:.2f} - ${e_high:.2f}",
            "entry_price": entry_p,
            "stop_loss": sl,
            "take_profit_1": tp1,
            "take_profit_2": tp2,
            "take_profit_3": tp3,
            "risk_pips": round(risk * 10.0, 1),
            "reward_tp1_pips": round(r1 * 10.0, 1),
            "reward_tp2_pips": round(r2 * 10.0, 1),
            "reward_tp3_pips": round(r3 * 10.0, 1),
            "risk_reward_ratio": f"1 : {round(r3 / risk, 1)}" if risk > 0 else "1 : 4.0",
            "setup_quality_score": q_score,
            "zone_proof": proof,
            "zone_distance_pips": dist_p,
            "trigger_condition": trigger,
        }

    @staticmethod
    def _generate_trade_setup(
        symbol: str,
        curr_price: float,
        bias: str,
        supports: List[float],
        resistances: List[float],
        technical_data: Dict[str, Any],
        m15_data: Optional[Dict[str, Any]] = None,
        m5_data: Optional[Dict[str, Any]] = None,
        mtf_technical: Optional[Dict[str, Any]] = None,
        economic_events: Optional[List[Dict[str, Any]]] = None,
        news_articles: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        7-Timeframe Confluence & Sniper Scalping Engine:
        - Strict Sniper SL: 30–50 pips ($3.00–$5.00) behind nearest structural swing (anti-chase Limit when far).
        - Strict TP1: 60 pips ($6.00) for 40% lock + SL->BEP (RRR 1:1.2 to 1:2.0 at TP1 alone).
        - Adaptive TP2 & TP3: Snaps to next M15/M30/H1/H4 structural/confluence targets.
        - Transparent 4-point `entry_reasons` explaining every level clearly.
        """
        mtf = mtf_technical or {}
        m1 = mtf.get("1m") or m5_data or technical_data
        m5 = m5_data or mtf.get("5m") or technical_data
        m15 = m15_data or mtf.get("15m") or technical_data
        m30 = mtf.get("30m") or m15
        h1 = mtf.get("1h") or technical_data
        h4 = mtf.get("4h") or h1
        confluence = mtf.get("confluence") or {}
        conf_sups = list(confluence.get("confluence_supports") or [])
        conf_ress = list(confluence.get("confluence_resistances") or [])
        h1_tr_dir = str(h1.get("trend_direction", "SIDEWAYS")).upper()
        m15_tr_dir = str(m15.get("trend_direction", "SIDEWAYS")).upper()
        m15_ema21_val = m15.get("ema_21")
        if isinstance(m15_ema21_val, (int, float)) and m15_ema21_val > 500.0:
            ema_p = round(float(m15_ema21_val), 2)
            if h1_tr_dir == "BULLISH" and m15_tr_dir == "BULLISH" and ema_p < curr_price + 1.00:
                conf_sups.insert(0, {
                    "price": ema_p,
                    "low": round(ema_p - 0.70, 2),
                    "high": round(ema_p + 0.70, 2),
                    "distance_pips": round(abs(curr_price - ema_p) * 10.0, 1),
                    "timeframes": ["H1", "M15"],
                    "htf_itf_count": 2,
                    "rejections": 2,
                    "touches": 2,
                    "methods_count": 3,
                    "quality_score": 84,
                    "has_ema_dyn": True,
                    "proof_text": "EMA 21 Dynamic Pullback (H1+M15 Selaras Bullish)",
                })
            elif h1_tr_dir == "BEARISH" and m15_tr_dir == "BEARISH" and ema_p > curr_price - 1.00:
                conf_ress.insert(0, {
                    "price": ema_p,
                    "low": round(ema_p - 0.70, 2),
                    "high": round(ema_p + 0.70, 2),
                    "distance_pips": round(abs(curr_price - ema_p) * 10.0, 1),
                    "timeframes": ["H1", "M15"],
                    "htf_itf_count": 2,
                    "rejections": 2,
                    "touches": 2,
                    "methods_count": 3,
                    "quality_score": 84,
                    "has_ema_dyn": True,
                    "proof_text": "EMA 21 Dynamic Pullback (H1+M15 Selaras Bearish)",
                })

        align_label = str(confluence.get("alignment_label") or "MTF 7-TF")
        conf_note = str(confluence.get("confluence_note") or "")
        mtf_overview = confluence.get("overview") or []

        atr_m15 = float(m15.get("atr_14") or technical_data.get("atr_14") or 3.50)
        atr_m5 = float(m5.get("atr_14") or (atr_m15 * 0.65))
        session_name = str(m15.get("session_name") or "Global Session")
        session_vol = str(m15.get("session_volatility") or "MEDIUM")

        # Hard Money-Management Sniper SL Guardrail: STRICTLY 36–50 pips ($3.60–$5.00), min 42p when ATR >= 4.5
        if atr_m15 >= 4.50 or atr_m5 > 4.20:
            base_risk = round(max(4.20, min(5.00, 4.20 + max(0.0, atr_m15 - 4.50) * 0.16)), 2)
        elif session_vol in ("HIGH", "MEDIUM_HIGH"):
            base_risk = round(max(3.80, min(4.80, 3.80 + atr_m5 * 0.18)), 2)
        else:
            base_risk = round(max(3.60, min(4.40, 3.60 + atr_m5 * 0.16)), 2)

        # Check for imminent high-impact news blackout (< 15 min)
        imminent_event = AIAgentEngine._has_imminent_high_impact_event(economic_events or [], minutes_window=15)
        if imminent_event:
            valid_sups = sorted([s for s in supports if s < curr_price], reverse=True)
            valid_res = sorted([r for r in resistances if r > curr_price])
            p_sup = valid_sups[0] if valid_sups else round(curr_price - base_risk, 2)
            p_res = valid_res[0] if valid_res else round(curr_price + base_risk, 2)
            sl = round(curr_price - base_risk, 2)
            tp1 = round(curr_price + 6.00, 2)
            tp2 = round(curr_price + 10.50, 2)
            tp3 = round(curr_price + 16.50, 2)
            reasons = AIAgentEngine._build_entry_reasons(
                action="WAIT",
                execution_type="WAIT",
                entry_zone=f"Tunggu rilis {imminent_event}",
                entry_price=round(curr_price, 2),
                stop_loss=sl,
                tp1=tp1,
                tp2=tp2,
                tp3=tp3,
                risk=base_risk,
                reward1=6.00,
                reward2=10.50,
                reward3=16.50,
                rrr=f"1 : {round(16.50 / base_risk, 1)}",
                session_name=session_name,
                confluence=confluence,
                entry_source_detail=(
                    f"News Guard aktif: rilis High-Impact '{imminent_event}' dalam <15 menit. "
                    f"Hindari whipsaw spread; pantau struktur di sekitar ${p_sup:.2f}–${p_res:.2f} setelah rilis."
                ),
            )
            return {
                "action": "WAIT",
                "action_label": "WAIT • NEWS GUARD (<15m)",
                "execution_type": "WAIT",
                "scalp_timeframe": "M1–D1 MTF",
                "session_name": session_name,
                "atr_pips": round(atr_m15 * 10.0, 1),
                "mtf_alignment": align_label,
                "mtf_overview": mtf_overview,
                "confluence_note": conf_note,
                "setup_quality_score": 60,
                "zone_proof": f"News Guard Aktif (<15m jelang {imminent_event})",
                "zone_distance_pips": 0.0,
                "entry_zone": f"Tunggu rilis {imminent_event} selesai",
                "entry_price": round(curr_price, 2),
                "stop_loss": sl,
                "take_profit_1": tp1,
                "take_profit_2": tp2,
                "take_profit_3": tp3,
                "risk_reward_ratio": f"1 : {round(16.50 / base_risk, 1)}",
                "risk_pips": round(base_risk * 10.0, 1),
                "reward_tp1_pips": 60.0,
                "reward_tp2_pips": 105.0,
                "reward_tp3_pips": 165.0,
                "lot_management": "Tahan entry sementara hingga lonjakan spread news mereda",
                "entry_reasons": reasons,
                "technical_rationale": (
                    f"Perlindungan News Guard aktif: rilis High-Impact '{imminent_event}' berlangsung dalam <15 menit. "
                    f"Hindari whipsaw spread; pantau breakout valid di atas ${p_res:.2f} atau breakdown di bawah ${p_sup:.2f}."
                ),
                "invalidation_level": "Lonjakan spread ekstrem menjelang rilis data High-Impact.",
                "status": "ACTIVE",
                "status_message": f"News Guard Aktif — Tunggu rilis {imminent_event}",
            }

        # Gather structural target levels across all 7 timeframes (for TP2 & TP3)
        target_sups_raw: List[tuple[float, str]] = []
        target_ress_raw: List[tuple[float, str]] = []
        for c in conf_sups:
            tfs_s = c.get("timeframes") or ["MTF"]
            target_sups_raw.append((round(float(c["price"]), 2), f"Demand {'+'.join(tfs_s[:4])}"))
        for c in conf_ress:
            tfs_r = c.get("timeframes") or ["MTF"]
            target_ress_raw.append((round(float(c["price"]), 2), f"Supply {'+'.join(tfs_r[:4])}"))
        for tf_lbl, td in (("M5", m5), ("M15", m15), ("M30", m30), ("H1", h1), ("H4", h4)):
            for lv in (td.get("support_levels") or []) + (td.get("swing_lows") or []):
                target_sups_raw.append((round(float(lv), 2), f"support {tf_lbl}"))
            for lv in (td.get("resistance_levels") or []) + (td.get("swing_highs") or []):
                target_ress_raw.append((round(float(lv), 2), f"resistance {tf_lbl}"))

        def _pick_proven_key_zone(
            zones: List[Dict[str, Any]],
            is_supply: bool,
        ) -> tuple[Optional[Dict[str, Any]], bool]:
            """
            Selects an authentic proven Key Structural Zone (Supply/Demand/Flip):
            1. Checks if price is ALREADY right inside a high-conviction multi-TF wall (<= 18p) for INSTANT sniper.
            2. Otherwise strictly avoids noisy near-spot levels (< 45p) and selects the highest-quality
               structural wall at a safe distance (45 - 450 pips from current spot).
            """
            # Check active retest of a major proven wall right now (<= 18p away)
            active_wall = next(
                (
                    z for z in zones
                    if float(z.get("distance_pips", 999)) <= 18.0
                    and (
                        (int(z.get("htf_itf_count", 0)) >= 2 and int(z.get("rejections", 0)) >= 2)
                        or (int(z.get("methods_count", 1)) >= 2 and int(z.get("quality_score", 0)) >= 76)
                    )
                ),
                None,
            )
            if active_wall is not None:
                return active_wall, True

            # Primary choice: Safe-distance proven Key Zone (45/55 - 450p, or >= 15p for aligned EMA21 pullback)
            min_dist = 55.0 if atr_m15 >= 7.0 else 45.0
            safe_zones = [
                z for z in zones
                if (15.0 if z.get("has_ema_dyn") else min_dist) <= float(z.get("distance_pips", 0)) <= 450.0
                and (int(z.get("htf_itf_count", 0)) >= 1 or int(z.get("touches", 0)) >= 2)
            ]
            if safe_zones:
                # Prefer high-confluence multi-technical zones across ALL methods (SNR, Flip, Pivot, BB, EMA, OB, FVG, OTE)
                safe_zones.sort(
                    key=lambda z: (
                        int(z.get("quality_score", 70))
                        + (int(z.get("methods_count", 1)) * 5)
                        + (7 if z.get("has_smc_ob") else 0)
                        + (6 if z.get("has_pivot") else 0)
                        + (6 if z.get("is_flip") else 0)
                        + (5 if z.get("has_fvg") else 0)
                        + (5 if z.get("has_ote") else 0)
                        + (4 if z.get("has_bb") else 0)
                        + (4 if z.get("has_ema_dyn") else 0)
                        + (6 if int(z.get("htf_itf_count", 0)) >= 2 else 0)
                        + (4 if 60.0 <= float(z.get("distance_pips", 0)) <= 360.0 else 0)
                    ),
                    reverse=True,
                )
                return safe_zones[0], False

            # Secondary fallback: any structural zone >= 40 pips away
            wider = [z for z in zones if float(z.get("distance_pips", 0)) >= 40.0]
            if wider:
                return wider[0], False

            return None, False

        if bias == "BULLISH":
            action = "BUY"
            m1_pa = str(m1.get("price_action", "")).upper()
            m5_pa = str(m5.get("price_action", "")).upper()
            pa_bull = m1_pa.startswith("BULLISH") or m5_pa.startswith("BULLISH")

            picked_zone, is_at_wall = _pick_proven_key_zone(conf_sups, is_supply=False)

            if picked_zone is not None and is_at_wall and pa_bull:
                execution_type = "INSTANT"
                action_label = "BUY NOW (KEY ZONE)"
                entry_price = round(curr_price, 2)
                z_low = round(min(float(picked_zone["low"]), entry_price - 0.55), 2)
                z_high = round(max(float(picked_zone["high"]), entry_price + 0.55), 2)
                # Keep tight pocket around current wall touch
                entry_low = round(max(entry_price - 0.85, z_low), 2)
                entry_high = round(min(entry_price + 0.85, z_high), 2)
                zone_proof = str(picked_zone.get("proof_text") or "Retest Key Demand MTF aktif")
                setup_quality = int(picked_zone.get("quality_score", 82))
                zone_dist_pips = round(abs(entry_price - curr_price) * 10.0, 1)
                entry_src_detail = (
                    f"Harga sedang menyentuh langsung tembok Key Demand (${entry_price:.2f}) dengan konfirmasi buyer M1/M5. "
                    f"Bukti: {zone_proof}."
                )
            elif picked_zone is not None:
                execution_type = "LIMIT"
                action_label = "BUY LIMIT (KEY ZONE)"
                raw_mid = round(float(picked_zone["price"]), 2)
                entry_low = round(max(raw_mid - 0.85, float(picked_zone["low"])), 2)
                entry_high = round(min(raw_mid + 0.85, float(picked_zone["high"])), 2)
                if (entry_high - entry_low) < 0.80:
                    entry_low = round(raw_mid - 0.55, 2)
                    entry_high = round(raw_mid + 0.55, 2)
                # Anchor BUY LIMIT at deeper 35% outer pocket to resist front-edge sweeps
                entry_price = round(entry_low + (entry_high - entry_low) * 0.35, 2)
                zone_proof = str(picked_zone.get("proof_text") or "Zona Demand struktural terkonfirmasi")
                setup_quality = int(picked_zone.get("quality_score", 80))
                zone_dist_pips = round(abs(curr_price - entry_price) * 10.0, 1)
                entry_src_detail = (
                    f"Sabar menunggu pullback -{zone_dist_pips:.0f} pips ke Key Demand asli (${entry_price:.2f}) — "
                    f"menghindari zona terlalu dekat spot yang rawan sapuan. Bukti: {zone_proof}."
                )
            else:
                # Safe structural pullback >= 55 pips below spot if no higher-TF zone was in list
                execution_type = "LIMIT"
                action_label = "BUY LIMIT (KEY ZONE)"
                deep_sups = sorted([lv for lv, _ in target_sups_raw if (curr_price - lv) >= 4.50], reverse=True)
                entry_price = round(deep_sups[0], 2) if deep_sups else round(curr_price - max(6.00, atr_m15 * 0.8), 2)
                entry_low = round(entry_price - 0.60, 2)
                entry_high = round(entry_price + 0.60, 2)
                zone_dist_pips = round(abs(curr_price - entry_price) * 10.0, 1)
                zone_proof = f"Area Demand struktural M15/H1 (-{zone_dist_pips:.0f} pips di bawah harga spot)"
                setup_quality = 74
                entry_src_detail = (
                    f"Menghindari entry di area tanggung/terlalu dekat spot: pasang BUY LIMIT di area Demand "
                    f"${entry_price:.2f} (-{zone_dist_pips:.0f} pips) agar rasio risk-reward optimal."
                )

            entry_low = round(max(entry_price - 0.75, entry_low), 2)
            entry_high = round(min(entry_price + 0.75, entry_high), 2)
            entry_zone = f"${entry_low:.2f} - ${entry_high:.2f}"

            # Hard Money-Management Sniper SL: STRICTLY 36–50 pips ($3.60–$5.00), min 42p when ATR >= 4.5
            min_sl = 4.20 if atr_m15 >= 4.50 else 3.60
            max_sl = 5.00
            wall_sl = round(entry_low - max(2.20, base_risk - (entry_price - entry_low)), 2)
            dist_wall = round(entry_price - wall_sl, 2)
            risk = round(max(min_sl, min(max_sl, max(dist_wall, (entry_price - entry_low) + 1.80))), 2)
            stop_loss = round(entry_price - risk, 2)

            sl_src_detail = (
                f"SL ketat di ${stop_loss:.2f} (-{round(risk * 10):.0f} pips) tepat di luar ekor zona Demand "
                f"(${entry_low:.2f}) — terkunci di batas Money Management 36–50p sesi {session_name} agar risiko terkendali."
            )

            # Calibrated TP1: min +50 pips or 1.20x SL -> 50% lot lock & SL->BEP+5p
            tp1_dist = round(max(5.00, risk * 1.20), 2)
            tp1 = round(entry_price + tp1_dist, 2)

            # Adaptive TP2: aim at real opposing Supply/Resistance ahead (at least +95p, up to +260p)
            tp2_match = next(
                (
                    (round(lv - 0.50, 2), lbl)
                    for lv, lbl in sorted(target_ress_raw, key=lambda x: x[0])
                    if (entry_price + 9.50) <= (lv - 0.50) <= (entry_price + 26.00)
                ),
                None,
            )
            if tp2_match:
                tp2, tp2_src = tp2_match
            else:
                tp2 = round(entry_price + max(10.50, min(16.00, risk * 2.40)), 2)
                tp2_src = "proyeksi struktur M15/H1"

            # Adaptive TP3 (Runner): aim at next major Supply/Resistance wall
            tp3_match = next(
                (
                    (round(lv - 0.60, 2), lbl)
                    for lv, lbl in sorted(target_ress_raw, key=lambda x: x[0])
                    if (tp2 + 4.50) <= (lv - 0.60) <= (entry_price + 38.00)
                ),
                None,
            )
            if tp3_match:
                tp3 = tp3_match[0]
            else:
                tp3 = round(max(tp2 + 5.00, entry_price + max(15.50, risk * 3.50)), 2)

            reward1 = round(tp1 - entry_price, 2)
            reward2 = round(tp2 - entry_price, 2)
            reward3 = round(tp3 - entry_price, 2)
            rrr = f"1 : {round(reward3 / risk, 1)}" if risk > 0 else "1 : 3.5"

            entry_reasons = AIAgentEngine._build_entry_reasons(
                action=action,
                execution_type=execution_type,
                entry_zone=entry_zone,
                entry_price=entry_price,
                stop_loss=stop_loss,
                tp1=tp1,
                tp2=tp2,
                tp3=tp3,
                risk=risk,
                reward1=reward1,
                reward2=reward2,
                reward3=reward3,
                rrr=rrr,
                session_name=session_name,
                confluence=confluence,
                entry_source_detail=entry_src_detail,
                sl_source_detail=sl_src_detail,
                tp2_source_detail=tp2_src,
            )
            rationale = (
                f"Key-Zone BUY ({align_label}, Kualitas {setup_quality}/100): {entry_src_detail} "
                f"SL ketat ${stop_loss:.2f} (-{round(risk * 10):.0f}p), "
                f"TP1 ${tp1:.2f} (+{round(reward1 * 10):.0f}p, 50% & BEP+5p), "
                f"TP2 ${tp2:.2f} (+{round(reward2 * 10):.0f}p, 30% & SL→TP1), TP3 ${tp3:.2f} (+{round(reward3 * 10):.0f}p)."
            )
            invalidation = f"Close candle M15 di bawah ${stop_loss:.2f} menembus zona Demand dan membatalkan setup BUY."

        else:
            action = "SELL"
            m1_pa = str(m1.get("price_action", "")).upper()
            m5_pa = str(m5.get("price_action", "")).upper()
            pa_bear = m1_pa.startswith("BEARISH") or m5_pa.startswith("BEARISH")

            picked_zone, is_at_wall = _pick_proven_key_zone(conf_ress, is_supply=True)

            if picked_zone is not None and is_at_wall and pa_bear:
                execution_type = "INSTANT"
                action_label = "SELL NOW (KEY ZONE)"
                entry_price = round(curr_price, 2)
                z_low = round(min(float(picked_zone["low"]), entry_price - 0.55), 2)
                z_high = round(max(float(picked_zone["high"]), entry_price + 0.55), 2)
                entry_low = round(max(entry_price - 0.85, z_low), 2)
                entry_high = round(min(entry_price + 0.85, z_high), 2)
                zone_proof = str(picked_zone.get("proof_text") or "Retest Key Supply MTF aktif")
                setup_quality = int(picked_zone.get("quality_score", 82))
                zone_dist_pips = round(abs(entry_price - curr_price) * 10.0, 1)
                entry_src_detail = (
                    f"Harga sedang menyentuh langsung tembok Key Supply (${entry_price:.2f}) dengan konfirmasi seller M1/M5. "
                    f"Bukti: {zone_proof}."
                )
            elif picked_zone is not None:
                execution_type = "LIMIT"
                action_label = "SELL LIMIT (KEY ZONE)"
                raw_mid = round(float(picked_zone["price"]), 2)
                entry_low = round(max(raw_mid - 0.85, float(picked_zone["low"])), 2)
                entry_high = round(min(raw_mid + 0.85, float(picked_zone["high"])), 2)
                if (entry_high - entry_low) < 0.80:
                    entry_low = round(raw_mid - 0.55, 2)
                    entry_high = round(raw_mid + 0.55, 2)
                # Anchor SELL LIMIT at deeper 35% upper pocket to resist front-edge sweeps
                entry_price = round(entry_high - (entry_high - entry_low) * 0.35, 2)
                zone_proof = str(picked_zone.get("proof_text") or "Zona Supply struktural terkonfirmasi")
                setup_quality = int(picked_zone.get("quality_score", 80))
                zone_dist_pips = round(abs(entry_price - curr_price) * 10.0, 1)
                entry_src_detail = (
                    f"Sabar menunggu pullback +{zone_dist_pips:.0f} pips ke Key Supply asli (${entry_price:.2f}) — "
                    f"menghindari jual di area terlalu dekat/rawan sweep. Bukti: {zone_proof}."
                )
            else:
                execution_type = "LIMIT"
                action_label = "SELL LIMIT (KEY ZONE)"
                deep_res = sorted([lv for lv, _ in target_ress_raw if (lv - curr_price) >= 4.50])
                entry_price = round(deep_res[0], 2) if deep_res else round(curr_price + max(6.00, atr_m15 * 0.8), 2)
                entry_low = round(entry_price - 0.60, 2)
                entry_high = round(entry_price + 0.60, 2)
                zone_dist_pips = round(abs(entry_price - curr_price) * 10.0, 1)
                zone_proof = f"Area Supply struktural M15/H1 (+{zone_dist_pips:.0f} pips di atas harga spot)"
                setup_quality = 74
                entry_src_detail = (
                    f"Menghindari entry di area tanggung/terlalu dekat spot: pasang SELL LIMIT di area Supply "
                    f"${entry_price:.2f} (+{zone_dist_pips:.0f} pips) agar rasio risk-reward optimal."
                )

            entry_low = round(max(entry_price - 0.75, entry_low), 2)
            entry_high = round(min(entry_price + 0.75, entry_high), 2)
            entry_zone = f"${entry_low:.2f} - ${entry_high:.2f}"

            # Hard Money-Management Sniper SL: STRICTLY 36–50 pips ($3.60–$5.00), min 42p when ATR >= 4.5
            min_sl = 4.20 if atr_m15 >= 4.50 else 3.60
            max_sl = 5.00
            wall_sl = round(entry_high + max(2.20, base_risk - (entry_high - entry_price)), 2)
            dist_wall = round(wall_sl - entry_price, 2)
            risk = round(max(min_sl, min(max_sl, max(dist_wall, (entry_high - entry_price) + 1.80))), 2)
            stop_loss = round(entry_price + risk, 2)

            sl_src_detail = (
                f"SL ketat di ${stop_loss:.2f} (-{round(risk * 10):.0f} pips) tepat di luar ekor zona Supply "
                f"(${entry_high:.2f}) — terkunci di batas Money Management 36–50p sesi {session_name} agar risiko terkendali."
            )

            # Calibrated TP1: min +50 pips or 1.20x SL -> 50% lot lock & SL->BEP+5p
            tp1_dist = round(max(5.00, risk * 1.20), 2)
            tp1 = round(entry_price - tp1_dist, 2)

            # Adaptive TP2: aim at real opposing Demand/Support below (at least +95p, up to +260p)
            tp2_match = next(
                (
                    (round(lv + 0.50, 2), lbl)
                    for lv, lbl in sorted(target_sups_raw, key=lambda x: x[0], reverse=True)
                    if (entry_price - 26.00) <= (lv + 0.50) <= (entry_price - 9.50)
                ),
                None,
            )
            if tp2_match:
                tp2, tp2_src = tp2_match
            else:
                tp2 = round(entry_price - max(10.50, min(16.00, risk * 2.40)), 2)
                tp2_src = "proyeksi struktur M15/H1"

            # Adaptive TP3 (Runner): aim at next major Demand/Support wall below TP2
            tp3_match = next(
                (
                    (round(lv + 0.60, 2), lbl)
                    for lv, lbl in sorted(target_sups_raw, key=lambda x: x[0], reverse=True)
                    if (entry_price - 38.00) <= (lv + 0.60) <= (tp2 - 4.50)
                ),
                None,
            )
            if tp3_match:
                tp3 = tp3_match[0]
            else:
                tp3 = round(min(tp2 - 5.00, entry_price - max(15.50, risk * 3.50)), 2)

            reward1 = round(entry_price - tp1, 2)
            reward2 = round(entry_price - tp2, 2)
            reward3 = round(entry_price - tp3, 2)
            rrr = f"1 : {round(reward3 / risk, 1)}" if risk > 0 else "1 : 3.5"

            entry_reasons = AIAgentEngine._build_entry_reasons(
                action=action,
                execution_type=execution_type,
                entry_zone=entry_zone,
                entry_price=entry_price,
                stop_loss=stop_loss,
                tp1=tp1,
                tp2=tp2,
                tp3=tp3,
                risk=risk,
                reward1=reward1,
                reward2=reward2,
                reward3=reward3,
                rrr=rrr,
                session_name=session_name,
                confluence=confluence,
                entry_source_detail=entry_src_detail,
                sl_source_detail=sl_src_detail,
                tp2_source_detail=tp2_src,
            )
            rationale = (
                f"Key-Zone SELL ({align_label}, Kualitas {setup_quality}/100): {entry_src_detail} "
                f"SL ketat ${stop_loss:.2f} (-{round(risk * 10):.0f}p), "
                f"TP1 ${tp1:.2f} (+{round(reward1 * 10):.0f}p, 50% & BEP+5p), "
                f"TP2 ${tp2:.2f} (+{round(reward2 * 10):.0f}p, 30% & SL→TP1), TP3 ${tp3:.2f} (+{round(reward3 * 10):.0f}p)."
            )
            invalidation = f"Close candle M15 di atas ${stop_loss:.2f} menembus zona Supply dan membatalkan setup SELL."

        if execution_type == "INSTANT":
            action_hint = f"Harga tepat di Key Zone ${entry_price:.2f} — siap eksekusi (SL -{round(risk * 10):.0f}p)"
            initial_status = "ACTIVE"
        else:
            verb = "turun" if action == "BUY" else "naik"
            sign = "-" if action == "BUY" else "+"
            action_hint = (
                f"Menunggu harga {verb} {sign}{zone_dist_pips:.0f} pips ke Key Zone {entry_zone} "
                f"(SL -{round(risk * 10):.0f}p aman di luar tembok)"
            )
            initial_status = "PENDING_LIMIT"

        counter_setup = AIAgentEngine._build_counter_setup(
            primary_action=action,
            curr_price=curr_price,
            primary_entry=entry_price,
            primary_sl=stop_loss,
            base_risk=base_risk,
            atr_m15=atr_m15,
            conf_sups=conf_sups,
            conf_ress=conf_ress,
            target_sups_raw=target_sups_raw,
            target_ress_raw=target_ress_raw,
        )

        return {
            "action": action,
            "action_label": action_label,
            "execution_type": execution_type,
            "scalp_timeframe": "M1–D1 MTF",
            "session_name": session_name,
            "atr_pips": round(atr_m15 * 10.0, 1),
            "mtf_alignment": align_label,
            "mtf_overview": mtf_overview,
            "confluence_note": conf_note,
            "setup_quality_score": setup_quality,
            "zone_proof": zone_proof,
            "zone_distance_pips": zone_dist_pips,
            "entry_zone": entry_zone,
            "entry_price": entry_price,
            "stop_loss": stop_loss,
            "take_profit_1": tp1,
            "take_profit_2": tp2,
            "take_profit_3": tp3,
            "risk_reward_ratio": rrr,
            "risk_pips": round(risk * 10.0, 1),
            "reward_tp1_pips": round(reward1 * 10.0, 1),
            "reward_tp2_pips": round(reward2 * 10.0, 1),
            "reward_tp3_pips": round(reward3 * 10.0, 1),
            "lot_management": f"50% TP1 +{round(reward1 * 10):.0f}p (SL→BEP+5p) • 30% TP2 +{round(reward2 * 10):.0f}p (SL→TP1) • 20% Runner TP3",
            "entry_reasons": entry_reasons,
            "technical_rationale": rationale,
            "invalidation_level": invalidation,
            "status": initial_status,
            "status_message": action_hint,
            "counter_setup": counter_setup,
        }

    @staticmethod
    def _sanitize_and_validate_trade_setup(
        raw_data: Any,
        curr_price: float,
        technical_data: Optional[Dict[str, Any]] = None,
        m15_data: Optional[Dict[str, Any]] = None,
        m5_data: Optional[Dict[str, Any]] = None,
        mtf_technical: Optional[Dict[str, Any]] = None,
        economic_events: Optional[List[Dict[str, Any]]] = None,
        news_articles: Optional[List[Dict[str, Any]]] = None,
        learning_profile: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Smart Non-Destructive Anti-Hallucination Guardrail & Scalping Validator:
        1. PRESERVES Claude's genuine structural SL, TP1, TP2, TP3 & rationale when physically valid.
        2. Dynamically repairs ONLY invalid/hallucinated levels using live M15 ATR(14).
        3. Guarantees BUY physics: SL < entry_low <= entry_price <= entry_high < TP1 < TP2 < TP3.
        4. Guarantees SELL physics: SL > entry_high >= entry_price >= entry_low > TP1 > TP2 > TP3.
        5. Always recalculates exact pip distances and RRR from final prices (zero fake/mismatched pips).
        """
        if not isinstance(raw_data, dict):
            raw_data = {}

        m15 = m15_data or technical_data or {}
        atr_m15 = float(m15.get("atr_14") or (technical_data or {}).get("atr_14") or 3.50)
        session_name = str(m15.get("session_name") or (technical_data or {}).get("session_name") or "Global Session")

        # 1. Bias normalization
        bias = str(raw_data.get("bias", "NEUTRAL")).strip().upper()
        if bias not in ["BULLISH", "BEARISH", "NEUTRAL"]:
            bias = "NEUTRAL"

        # 2. Confidence Score
        try:
            confidence = int(raw_data.get("confidence_score", 72))
        except (ValueError, TypeError):
            confidence = 72
        confidence = max(55, min(95, confidence))

        # 3. Key Levels (Support & Resistance)
        key_levels = raw_data.get("key_levels", {})
        if not isinstance(key_levels, dict):
            key_levels = {}
        raw_sups = key_levels.get("support", [])
        raw_res = key_levels.get("resistance", [])

        valid_sups: List[float] = []
        if isinstance(raw_sups, list):
            for s in raw_sups:
                try:
                    sf = round(float(s), 2)
                    if (curr_price * 0.90) < sf < curr_price:
                        valid_sups.append(sf)
                except (ValueError, TypeError):
                    continue
        valid_sups = sorted(list(set(valid_sups)), reverse=True)
        if not valid_sups:
            tech_sups = m15.get("support_levels") or (technical_data or {}).get("support_levels") or []
            valid_sups = [round(float(s), 2) for s in tech_sups if (curr_price * 0.90) < float(s) < curr_price]
            if not valid_sups:
                valid_sups = [round(curr_price - max(4.0, atr_m15 * 1.5), 2), round(curr_price - max(9.0, atr_m15 * 3.0), 2)]

        valid_res: List[float] = []
        if isinstance(raw_res, list):
            for r in raw_res:
                try:
                    rf = round(float(r), 2)
                    if curr_price < rf < (curr_price * 1.10):
                        valid_res.append(rf)
                except (ValueError, TypeError):
                    continue
        valid_res = sorted(list(set(valid_res)))
        if not valid_res:
            tech_res = m15.get("resistance_levels") or (technical_data or {}).get("resistance_levels") or []
            valid_res = [round(float(r), 2) for r in tech_res if curr_price < float(r) < (curr_price * 1.10)]
            if not valid_res:
                valid_res = [round(curr_price + max(4.0, atr_m15 * 1.5), 2), round(curr_price + max(9.0, atr_m15 * 3.0), 2)]

        primary_sup = valid_sups[0]
        primary_res = valid_res[0]

        # 4. Trade Setup Validation (Preserves Claude levels when valid!)
        raw_setup = raw_data.get("trade_setup", {})
        if not isinstance(raw_setup, dict):
            raw_setup = {}

        action = str(raw_setup.get("action", "")).strip().upper()
        if action not in ["BUY", "SELL", "WAIT"]:
            action = "BUY" if bias == "BULLISH" else ("SELL" if bias == "BEARISH" else "WAIT")

        # Preserve proven Key Zone LIMIT entries up to $48.00 (480 pips) away from live spot!
        execution_type = str(raw_setup.get("execution_type", "")).strip().upper()
        try:
            entry_p = round(float(raw_setup.get("entry_price", curr_price)), 2)
        except (ValueError, TypeError):
            entry_p = round(curr_price, 2)

        if entry_p <= 0 or abs(entry_p - curr_price) > 48.00:
            entry_p = round(curr_price, 2)
        # Ensure directional validity for pending Limit orders (BUY LIMIT <= spot, SELL LIMIT >= spot)
        if execution_type == "LIMIT":
            if action == "BUY" and entry_p > curr_price + 0.50:
                entry_p = round(curr_price - 5.50, 2)
            elif action == "SELL" and entry_p < curr_price - 0.50:
                entry_p = round(curr_price + 5.50, 2)

        if execution_type not in ["INSTANT", "LIMIT", "WAIT"]:
            if action == "WAIT":
                execution_type = "WAIT"
            else:
                execution_type = "INSTANT" if abs(entry_p - curr_price) <= 1.20 else "LIMIT"

        # Autonomous Self-Evaluation Learning Guardrails (strict 30–50p MM cap even after SL hits!)
        lp = learning_profile or {}
        sl_mult = min(1.10, max(1.00, float(lp.get("sl_buffer_mult") or 1.0)))
        tp1_ratio = float(lp.get("tp1_ratio") or 1.20)
        in_post_sl_cd = bool(lp.get("in_post_sl_cooldown", False))
        cd_rem = int(lp.get("cooldown_remaining_min") or 0)
        block_mixed = bool(lp.get("block_mixed_chop", False))
        use_outer_edge = bool(lp.get("use_outer_edge_entry", False))

        confluence_chk = (mtf_technical or {}).get("confluence") or {}
        align_chk = str(confluence_chk.get("alignment_label") or raw_setup.get("mtf_alignment") or "").upper()
        is_mixed_chop = ("MIXED" in align_chk) or ("3B / 3S" in align_chk)
        h1_tr_chk = str((technical_data or {}).get("trend_direction", "SIDEWAYS")).upper()
        m15_tr_chk = str(m15.get("trend_direction", "SIDEWAYS")).upper()
        htf_itf_opposed = (
            (h1_tr_chk == "BULLISH" and m15_tr_chk == "BEARISH")
            or (h1_tr_chk == "BEARISH" and m15_tr_chk == "BULLISH")
        )

        # Multi-Methodology Confluence & Anti-Countertrend Gate (8 Pilar: SNR, Pivot/Pattern, SMC, OB/FVG, MMXM, OTE, EMA/BB, MACD/VWAP/Stoch)
        meth_chk = confluence_chk.get("methodology_confluence") or {}
        total_pillars = int(meth_chk.get("total_pillars") or 8)
        bull_pillars = int(meth_chk.get("bullish_pillars") or 0)
        bear_pillars = int(meth_chk.get("bearish_pillars") or 0)
        strong_opp_thresh = 5 if total_pillars >= 8 else 4
        range_pct = meth_chk.get("range_pct")
        sweep_sig = str(meth_chk.get("sweep_signal") or "NONE")
        smc_m15_ev = str(meth_chk.get("smc_m15") or "")
        mmxm_mdl = str(meth_chk.get("mmxm_model") or "NEUTRAL")
        stoch_sig = str(meth_chk.get("stoch_signal") or "NEUTRAL")
        pat_name = str(meth_chk.get("chart_pattern") or "CONSOLIDATION")
        has_bull_classic_rev = ("OVERSOLD" in stoch_sig) or (pat_name in ("DOUBLE_BOTTOM", "BREAK_AND_RETEST_BULL", "BULLISH_ENGULFING", "BULLISH_REJECTION"))
        has_bear_classic_rev = ("OVERBOUGHT" in stoch_sig) or (pat_name in ("DOUBLE_TOP", "BREAK_AND_RETEST_BEAR", "BEARISH_ENGULFING", "BEARISH_REJECTION"))

        countertrend_blocked = False
        countertrend_reason = ""
        if (bull_pillars + bear_pillars) > 0 and action in ("BUY", "SELL"):
            if action == "SELL" and bear_pillars < 3 and bull_pillars >= strong_opp_thresh and sweep_sig != "BEARISH_BSL_SWEEP" and "BEARISH" not in smc_m15_ev and not has_bear_classic_rev:
                countertrend_blocked = True
                countertrend_reason = (
                    f"Anti-Countertrend Multi-Teknikal aktif: SELL ditahan karena konfluensi mayoritas BULLISH "
                    f"({bull_pillars}/{total_pillars} pilar, MMXM={mmxm_mdl}, SMC={smc_m15_ev}) tanpa bukti reversal."
                )
            elif action == "BUY" and bull_pillars < 3 and bear_pillars >= strong_opp_thresh and sweep_sig != "BULLISH_SSL_SWEEP" and "BULLISH" not in smc_m15_ev and not has_bull_classic_rev:
                countertrend_blocked = True
                countertrend_reason = (
                    f"Anti-Countertrend Multi-Teknikal aktif: BUY ditahan karena konfluensi mayoritas BEARISH "
                    f"({bear_pillars}/{total_pillars} pilar, MMXM={mmxm_mdl}, SMC={smc_m15_ev}) tanpa bukti reversal."
                )

        # Anti-Impulse Guard on INSTANT entries: avoid stepping in front of an active M5/M15 opposing impulse bar
        m5_pa_chk = str((m5_data or {}).get("price_action") or "").upper()
        m15_pa_chk = str(m15.get("price_action") or "").upper()
        if not countertrend_blocked and execution_type == "INSTANT" and action in ("BUY", "SELL"):
            opposing_imp = (
                (action == "BUY" and (m5_pa_chk == "BEARISH_IMPULSE" or m15_pa_chk == "BEARISH_IMPULSE"))
                or (action == "SELL" and (m5_pa_chk == "BULLISH_IMPULSE" or m15_pa_chk == "BULLISH_IMPULSE"))
            )
            if opposing_imp:
                pool_imp = confluence_chk.get("confluence_supports" if action == "BUY" else "confluence_resistances") or []
                safe_imp = [z for z in pool_imp if 50.0 <= float(z.get("distance_pips", 0)) <= 420.0]
                if safe_imp:
                    execution_type = "LIMIT"
                    entry_p = round(float(safe_imp[0]["price"]), 2)
                    raw_setup["action_label"] = f"{action} LIMIT (ANTI-IMPULSE)"
                else:
                    countertrend_blocked = True
                    countertrend_reason = f"Anti-Impulse Guard: menahan {action} INSTANT di tengah candle impuls lawan M5/M15."

        # Anti-FOMO Premium/Discount guard on INSTANT entries
        if not countertrend_blocked and execution_type == "INSTANT" and isinstance(range_pct, (int, float)):
            if action == "BUY" and range_pct >= 82.0:
                safe_sups = [z for z in (confluence_chk.get("confluence_supports") or []) if 45.0 <= float(z.get("distance_pips", 0)) <= 420.0]
                if safe_sups:
                    execution_type = "LIMIT"
                    entry_p = round(float(safe_sups[0]["price"]), 2)
                    raw_setup["action_label"] = "BUY LIMIT (DISCOUNT / OB)"
                else:
                    countertrend_blocked = True
                    countertrend_reason = f"Anti-FOMO: harga di Extreme Premium ({range_pct:.0f}%), tunggu pullback ke Discount/OTE."
            elif action == "SELL" and range_pct <= 18.0:
                safe_ress = [z for z in (confluence_chk.get("confluence_resistances") or []) if 45.0 <= float(z.get("distance_pips", 0)) <= 420.0]
                if safe_ress:
                    execution_type = "LIMIT"
                    entry_p = round(float(safe_ress[0]["price"]), 2)
                    raw_setup["action_label"] = "SELL LIMIT (PREMIUM / OB)"
                else:
                    countertrend_blocked = True
                    countertrend_reason = f"Anti-FOMO: harga di Extreme Discount ({range_pct:.0f}%), tunggu retrace ke Premium/OTE."

        guard_wait_msg = ""
        if in_post_sl_cd and action in ("BUY", "SELL"):
            action = "WAIT"
            execution_type = "WAIT"
            guard_wait_msg = (
                f"Evaluasi Mandiri Pasca-SL aktif ({cd_rem} menit tersisa) — menahan entry sementara agar tidak "
                f"terkena SL beruntun di impuls yang sama."
            )
            raw_setup["action_label"] = f"WAIT • EVALUASI PASCA-SL ({cd_rem}m)"
            raw_setup["status_message"] = guard_wait_msg
            raw_setup["technical_rationale"] = lp.get("summary") or guard_wait_msg
        elif countertrend_blocked and action in ("BUY", "SELL"):
            action = "WAIT"
            execution_type = "WAIT"
            raw_setup["action_label"] = "WAIT • MENUNGGU KONFLUENSI SMC/MMXM"
            raw_setup["status_message"] = countertrend_reason
            raw_setup["technical_rationale"] = countertrend_reason
        elif htf_itf_opposed and is_mixed_chop and action in ("BUY", "SELL"):
            action = "WAIT"
            execution_type = "WAIT"
            guard_wait_msg = (
                f"Gerbang Keselarasan H1+M15 aktif: H1 ({h1_tr_chk}) dan M15 ({m15_tr_chk}) berlawanan saat {align_chk}. "
                f"Menunggu H1 & M15 searah + konfirmasi close M15 sebelum membuka posisi."
            )
            raw_setup["action_label"] = "WAIT • MENUNGGU KESELARASAN H1+M15"
            raw_setup["status_message"] = guard_wait_msg
            raw_setup["technical_rationale"] = guard_wait_msg
        elif block_mixed and is_mixed_chop and action in ("BUY", "SELL"):
            action = "WAIT"
            execution_type = "WAIT"
            guard_wait_msg = (
                f"Filter Anti-Choppy aktif (hasil evaluasi SL sebelumnya): 7-TF masih {align_chk}. "
                f"Menunggu arah minimal 4/7 TF kompak sebelum membuka posisi baru."
            )
            raw_setup["action_label"] = "WAIT • MARKET CHOPPY (MIXED)"
            raw_setup["status_message"] = guard_wait_msg
            raw_setup["technical_rationale"] = guard_wait_msg

        # Hard Money-Management Ceiling: SL STRICTLY locked within 36–50 pips ($3.60–$5.00), min 42p when ATR >= 4.5
        session_vol = str(m15.get("session_volatility") or (technical_data or {}).get("session_volatility") or "MEDIUM")
        atr_m5 = float((m5_data or {}).get("atr_14") or (atr_m15 * 0.65))
        min_risk = 4.20 if atr_m15 >= 4.50 else 3.60
        max_risk = 5.00
        if atr_m15 >= 4.50 or atr_m5 > 4.20:
            raw_def = 4.20 + min(0.80, max(0.0, (max(atr_m5, atr_m15) - 4.50) * 0.14))
        elif session_vol in ("HIGH", "MEDIUM_HIGH"):
            raw_def = 3.80 + min(0.80, atr_m5 * 0.18)
        else:
            raw_def = 3.60 + min(0.60, atr_m5 * 0.16)
        default_risk = round(max(min_risk, min(max_risk, raw_def * sl_mult)), 2)
        half_zone = round(max(0.50, min(0.75, default_risk * 0.16)), 2)

        # Outer-Edge Shift: when recent SL post-mortems show front-edge blind fills into impulse wicks,
        # shift LIMIT entry deeper toward the outer sweep edge of the zone!
        if use_outer_edge and execution_type == "LIMIT" and action in ("BUY", "SELL"):
            shift = round(min(1.80, max(0.85, half_zone * 0.90)), 2)
            if action == "BUY" and (curr_price - (entry_p - shift)) <= 45.0:
                entry_p = round(entry_p - shift, 2)
            elif action == "SELL" and ((entry_p + shift) - curr_price) <= 45.0:
                entry_p = round(entry_p + shift, 2)

        def safe_float(val: Any) -> float:
            try:
                return round(float(val), 2)
            except (ValueError, TypeError):
                return 0.0

        ai_rationale = str(raw_setup.get("technical_rationale", "")).strip()
        ai_invalidation = str(raw_setup.get("invalidation_level", "")).strip()
        lot_mgmt = str(raw_setup.get("lot_management", "")).strip() or "50% TP1 +55p (SL→BEP+5p) • 30% TP2 (SL→TP1) • 20% Runner TP3"
        scalp_tf = str(raw_setup.get("scalp_timeframe", "")).strip() or "M1–D1 MTF"
        confluence = (mtf_technical or {}).get("confluence") or {}
        mtf_overview = confluence.get("overview") or raw_setup.get("mtf_overview") or []
        mtf_alignment = str(confluence.get("alignment_label") or raw_setup.get("mtf_alignment") or "M1–D1 MTF")
        confluence_note = str(raw_setup.get("confluence_note") or confluence.get("confluence_note") or "").strip()

        # Preserve or compute setup_quality_score, zone_proof & zone_distance_pips
        conf_sups = confluence.get("confluence_supports") or []
        conf_ress = confluence.get("confluence_resistances") or []
        matched_zone_pool = conf_sups if action == "BUY" else conf_ress
        nearest_proven = next(
            (z for z in matched_zone_pool if abs(float(z.get("price", 0)) - entry_p) <= 3.50),
            matched_zone_pool[0] if matched_zone_pool else None,
        )
        try:
            setup_quality = int(raw_setup.get("setup_quality_score") or (nearest_proven.get("quality_score") if nearest_proven else 78))
        except (ValueError, TypeError):
            setup_quality = 78
        setup_quality = max(55, min(96, setup_quality))
        zone_proof = str(raw_setup.get("zone_proof") or (nearest_proven.get("proof_text") if nearest_proven else "")).strip()
        zone_dist_pips = round(abs(entry_p - curr_price) * 10.0, 1)
        if not zone_proof:
            side_lbl = "Demand" if action == "BUY" else "Supply"
            zone_proof = f"Zona {side_lbl} struktural MTF ({zone_dist_pips:.0f} pips dari spot)"

        # Parse custom entry_zone bounds if valid and tightly bounded within +-0.75 of entry_p
        raw_ez = str(raw_setup.get("entry_zone", "")).strip()
        entry_low = round(entry_p - half_zone, 2)
        entry_high = round(entry_p + half_zone, 2)
        if "-" in raw_ez and "$" in raw_ez:
            try:
                parts = [float(p.replace("$", "").strip()) for p in raw_ez.split("-")[:2]]
                if (
                    len(parts) == 2
                    and parts[0] < parts[1]
                    and (parts[1] - parts[0]) <= 1.60
                    and abs(((parts[0] + parts[1]) / 2.0) - entry_p) <= 0.80
                ):
                    entry_low = round(max(entry_p - 0.75, parts[0]), 2)
                    entry_high = round(min(entry_p + 0.75, parts[1]), 2)
            except Exception:
                pass
        if entry_high <= entry_low:
            entry_low = round(entry_p - half_zone, 2)
            entry_high = round(entry_p + half_zone, 2)

        if action == "BUY":
            entry_price = entry_p
            entry_zone = f"${entry_low:.2f} - ${entry_high:.2f}"
            action_label = str(raw_setup.get("action_label", "")).strip() or (
                "BUY NOW (KEY ZONE)" if execution_type == "INSTANT" else "BUY LIMIT (KEY ZONE)"
            )

            sl = safe_float(raw_setup.get("stop_loss"))
            if sl <= 0 or sl >= entry_low:
                sl = round(entry_price - default_risk, 2)
            else:
                clamped_risk = round(max(min_risk, min(max_risk, entry_price - sl)), 2)
                sl = round(entry_price - clamped_risk, 2)
            if sl >= entry_low - 1.20:
                clamped_risk = round(max(min_risk, min(max_risk, (entry_price - entry_low) + 1.80)), 2)
                sl = round(entry_price - clamped_risk, 2)
            risk = round(entry_price - sl, 2)

            # Calibrated TP1 for 36–50p SL: >= 48–50p AND >= 1.15x SL (default 1.20x) so BEP+5p locks fast!
            min_tp1 = round(max(4.80, risk * max(1.15, tp1_ratio)), 2)
            max_tp1 = round(max(9.00, risk * 1.95), 2)
            tp1 = safe_float(raw_setup.get("take_profit_1"))
            if tp1 <= entry_high or not (min_tp1 <= (tp1 - entry_price) <= max_tp1):
                tp1 = round(entry_price + round(max(5.00, risk * max(1.20, tp1_ratio)), 2), 2)

            # Wide structural ceiling for Key-Zone TP2 & TP3
            tp2 = safe_float(raw_setup.get("take_profit_2"))
            if tp2 < (tp1 + 3.00) or (tp2 - entry_price) > 32.00:
                tp2 = round(entry_price + max(10.50, min(16.00, risk * 2.40)), 2)

            tp3 = safe_float(raw_setup.get("take_profit_3"))
            if tp3 < (tp2 + 4.00) or (tp3 - entry_price) > 45.00:
                tp3 = round(max(tp2 + 5.00, entry_price + max(15.50, risk * 3.50)), 2)

            reward1 = round(tp1 - entry_price, 2)
            reward2 = round(tp2 - entry_price, 2)
            reward3 = round(tp3 - entry_price, 2)
            rrr = f"1 : {round(reward3 / risk, 1)}" if risk > 0 else "1 : 3.5"

            rationale = ai_rationale if len(ai_rationale) >= 25 else (
                f"Setup Key-Zone BUY ({session_name}, Kualitas {setup_quality}/100): Entry {entry_zone}, SL ketat ${sl:.2f} (-{round(risk * 10):.0f} pips). "
                f"Amankan 50% di TP1 ${tp1:.2f} (+{round(reward1 * 10):.0f}p, SL→BEP+5p), "
                f"30% di TP2 ${tp2:.2f} (+{round(reward2 * 10):.0f}p, SL→TP1), "
                f"dan 20% runner menuju TP3 ${tp3:.2f} (+{round(reward3 * 10):.0f}p)."
            )
            invalidation = ai_invalidation if len(ai_invalidation) >= 12 else (
                f"Close candle M15 di bawah ${sl:.2f} menembus zona Demand dan membatalkan setup BUY."
            )

        elif action == "SELL":
            entry_price = entry_p
            entry_zone = f"${entry_low:.2f} - ${entry_high:.2f}"
            action_label = str(raw_setup.get("action_label", "")).strip() or (
                "SELL NOW (KEY ZONE)" if execution_type == "INSTANT" else "SELL LIMIT (KEY ZONE)"
            )

            sl = safe_float(raw_setup.get("stop_loss"))
            if sl <= 0 or sl <= entry_high:
                sl = round(entry_price + default_risk, 2)
            else:
                clamped_risk = round(max(min_risk, min(max_risk, sl - entry_price)), 2)
                sl = round(entry_price + clamped_risk, 2)
            if sl <= entry_high + 1.20:
                clamped_risk = round(max(min_risk, min(max_risk, (entry_high - entry_price) + 1.80)), 2)
                sl = round(entry_price + clamped_risk, 2)
            risk = round(sl - entry_price, 2)

            min_tp1 = round(max(4.80, risk * max(1.15, tp1_ratio)), 2)
            max_tp1 = round(max(9.00, risk * 1.95), 2)
            tp1 = safe_float(raw_setup.get("take_profit_1"))
            if tp1 <= 0 or tp1 >= entry_low or not (min_tp1 <= (entry_price - tp1) <= max_tp1):
                tp1 = round(entry_price - round(max(5.00, risk * max(1.20, tp1_ratio)), 2), 2)

            tp2 = safe_float(raw_setup.get("take_profit_2"))
            if tp2 <= 0 or tp2 > (tp1 - 3.00) or (entry_price - tp2) > 32.00:
                tp2 = round(entry_price - max(10.50, min(16.00, risk * 2.40)), 2)

            tp3 = safe_float(raw_setup.get("take_profit_3"))
            if tp3 <= 0 or tp3 > (tp2 - 4.00) or (entry_price - tp3) > 45.00:
                tp3 = round(min(tp2 - 5.00, entry_price - max(15.50, risk * 3.50)), 2)

            reward1 = round(entry_price - tp1, 2)
            reward2 = round(entry_price - tp2, 2)
            reward3 = round(entry_price - tp3, 2)
            rrr = f"1 : {round(reward3 / risk, 1)}" if risk > 0 else "1 : 3.5"

            rationale = ai_rationale if len(ai_rationale) >= 25 else (
                f"Setup Key-Zone SELL ({session_name}, Kualitas {setup_quality}/100): Entry {entry_zone}, SL ketat ${sl:.2f} (-{round(risk * 10):.0f} pips). "
                f"Amankan 50% di TP1 ${tp1:.2f} (+{round(reward1 * 10):.0f}p, SL→BEP+5p), "
                f"30% di TP2 ${tp2:.2f} (+{round(reward2 * 10):.0f}p, SL→TP1), "
                f"dan 20% runner menuju TP3 ${tp3:.2f} (+{round(reward3 * 10):.0f}p)."
            )
            invalidation = ai_invalidation if len(ai_invalidation) >= 12 else (
                f"Close candle M15 di atas ${sl:.2f} menembus zona Supply dan membatalkan setup SELL."
            )

        else:
            action = "WAIT"
            execution_type = "WAIT"
            action_label = str(raw_setup.get("action_label", "")).strip() or "WAIT • NEWS GUARD"
            entry_price = round(curr_price, 2)
            entry_zone = str(raw_setup.get("entry_zone", "")).strip() or f"Breakout > ${primary_res:.2f} / < ${primary_sup:.2f}"
            sl = round(entry_price - default_risk, 2)
            tp1 = round(entry_price + 6.00, 2)
            tp2 = round(entry_price + 11.00, 2)
            tp3 = round(entry_price + 17.00, 2)
            risk = default_risk
            reward1 = round(tp1 - entry_price, 2)
            reward2 = round(tp2 - entry_price, 2)
            reward3 = round(tp3 - entry_price, 2)
            rrr = f"1 : {round(reward3 / risk, 1)}" if risk > 0 else "1 : 4.2"
            rationale = ai_rationale if len(ai_rationale) >= 20 else (
                f"Menunggu konfirmasi breakout dari area ${primary_sup:.2f}–${primary_res:.2f} agar terhindar dari whipsaw."
            )
            invalidation = ai_invalidation if len(ai_invalidation) >= 10 else "Lonjakan spread & whipsaw news."

        # Normalize structured entry_reasons (keep SL tag synced to clamped 30–50p SL)
        raw_reasons = raw_setup.get("entry_reasons")
        entry_reasons: List[Dict[str, str]] = []
        if isinstance(raw_reasons, list):
            for item in raw_reasons:
                if isinstance(item, dict) and str(item.get("title", "")).strip() and str(item.get("detail", "")).strip():
                    title_s = str(item.get("title", "")).strip()
                    tag_s = str(item.get("tag", "")).strip()
                    detail_s = str(item.get("detail", "")).strip()
                    if "proteksi sl" in title_s.lower() or "sl ketat" in title_s.lower():
                        tag_s = f"-{round(risk * 10):.0f} pips"
                    entry_reasons.append({
                        "title": title_s,
                        "tag": tag_s,
                        "tone": str(item.get("tone", "gold")).strip().lower(),
                        "detail": detail_s,
                    })
        if len(entry_reasons) < 3:
            entry_reasons = AIAgentEngine._build_entry_reasons(
                action=action,
                execution_type=execution_type,
                entry_zone=entry_zone,
                entry_price=entry_price,
                stop_loss=sl,
                tp1=tp1,
                tp2=tp2,
                tp3=tp3,
                risk=risk,
                reward1=reward1,
                reward2=reward2,
                reward3=reward3,
                rrr=rrr,
                session_name=session_name,
                confluence=confluence,
            )

        if action in ("BUY", "SELL"):
            lot_mgmt = (
                f"50% TP1 +{round(reward1 * 10):.0f}p (SL→BEP+5p) • "
                f"30% TP2 +{round(reward2 * 10):.0f}p (SL→TP1) • 20% Runner TP3"
            )

        if execution_type == "INSTANT":
            action_hint = f"Harga tepat di Key Zone ${entry_price:.2f} — siap eksekusi (SL -{round(risk * 10):.0f}p)"
            init_status = "ACTIVE"
        elif execution_type == "LIMIT":
            verb = "turun" if action == "BUY" else "naik"
            sign = "-" if action == "BUY" else "+"
            action_hint = (
                f"Menunggu harga {verb} {sign}{zone_dist_pips:.0f} pips ke Key Zone {entry_zone} "
                f"(SL -{round(risk * 10):.0f}p aman di luar tembok)"
            )
            init_status = "PENDING_LIMIT"
        else:
            action_hint = str(raw_setup.get("status_message") or "News Guard Aktif — Tunggu volatilitas mereda")
            init_status = "ACTIVE"

        # Always populate opposing Key-Zone counter_setup (and strictly clamp SL 30–50p!)
        raw_counter = raw_setup.get("counter_setup")
        if isinstance(raw_counter, dict) and raw_counter.get("entry_price") and raw_counter.get("stop_loss"):
            counter_setup_final = dict(raw_counter)
            try:
                c_entry = round(float(counter_setup_final["entry_price"]), 2)
                c_sl = round(float(counter_setup_final["stop_loss"]), 2)
                c_act = str(counter_setup_final.get("action") or ("BUY" if action != "BUY" else "SELL")).upper()
                c_risk = round(max(3.00, min(5.00, abs(c_entry - c_sl) if abs(c_entry - c_sl) >= 1.0 else default_risk)), 2)
                c_sl = round(c_entry - c_risk, 2) if c_act == "BUY" else round(c_entry + c_risk, 2)
                counter_setup_final["stop_loss"] = c_sl
                counter_setup_final["risk_pips"] = round(c_risk * 10.0, 1)
            except Exception:
                pass
        else:
            c_sups = confluence.get("confluence_supports") or []
            c_ress = confluence.get("confluence_resistances") or []
            t_sups = [(round(float(lv), 2), "support") for lv in valid_sups]
            t_ress = [(round(float(lv), 2), "resistance") for lv in valid_res]
            counter_setup_final = AIAgentEngine._build_counter_setup(
                primary_action=action,
                curr_price=curr_price,
                primary_entry=entry_price,
                primary_sl=sl,
                base_risk=default_risk,
                atr_m15=atr_m15,
                conf_sups=c_sups,
                conf_ress=c_ress,
                target_sups_raw=t_sups,
                target_ress_raw=t_ress,
            )

        trade_setup = {
            "action": action,
            "action_label": action_label,
            "execution_type": execution_type,
            "scalp_timeframe": scalp_tf,
            "session_name": session_name,
            "atr_pips": round(atr_m15 * 10.0, 1),
            "mtf_alignment": mtf_alignment,
            "mtf_overview": mtf_overview,
            "confluence_note": confluence_note,
            "setup_quality_score": setup_quality,
            "zone_proof": zone_proof,
            "zone_distance_pips": zone_dist_pips,
            "entry_zone": entry_zone,
            "entry_price": entry_price,
            "stop_loss": sl,
            "take_profit_1": tp1,
            "take_profit_2": tp2,
            "take_profit_3": tp3,
            "risk_reward_ratio": rrr,
            "risk_pips": round(risk * 10.0, 1),
            "reward_tp1_pips": round(reward1 * 10.0, 1),
            "reward_tp2_pips": round(reward2 * 10.0, 1),
            "reward_tp3_pips": round(reward3 * 10.0, 1),
            "lot_management": lot_mgmt,
            "entry_reasons": entry_reasons[:4],
            "technical_rationale": str(rationale),
            "invalidation_level": str(invalidation),
            "status": init_status,
            "status_message": action_hint,
            "counter_setup": counter_setup_final,
        }

        # 5. Clean Summaries & Notes
        sym_lbl = str(raw_data.get("symbol") or (technical_data or {}).get("symbol") or "XAU/USD")
        summary = str(raw_data.get("summary", "")).strip() or (
            f"Analisis multi-timeframe {sym_lbl} mengonfirmasi bias {bias} ({confidence}%) pada sesi {session_name} di sekitar ${curr_price:.2f}."
        )
        fund_notes = str(raw_data.get("fundamental_notes", "")).strip() or (
            "Kebijakan suku bunga The Fed, data inflasi/tenaga kerja AS, serta arah DXY & Yield US10Y menjadi katalis fundamental utama."
        )
        geo_notes = str(raw_data.get("geopolitical_notes", "")).strip() or (
            "Arus berita geopolitik global dan permintaan aset safe-haven menopang likuiditas emas intraday."
        )
        tech_notes = str(raw_data.get("technical_notes", "")).strip() or (
            f"Struktur M15/H1 memantau Support ${primary_sup:.2f} dan Resistance ${primary_res:.2f} dengan ATR M15 {round(atr_m15 * 10, 1)} pips."
        )

        # 6. Risk factors & Sources
        raw_risks = raw_data.get("risk_factors", [])
        risks = [str(r) for r in raw_risks if str(r).strip()][:4] if isinstance(raw_risks, list) and raw_risks else [
            "Volatilitas tajam saat rilis berita High-Impact AS berpotensi memicu sweep likuiditas.",
            f"Penembusan candle M15 melewati level invalidasi ${sl:.2f} membatalkan setup.",
        ]

        raw_sources = raw_data.get("sources", [])
        sources = [str(s) for s in raw_sources if str(s).strip()][:4] if isinstance(raw_sources, list) and raw_sources else [
            f"Multi-Timeframe M5/M15/H1 & ATR(14) ({round(atr_m15 * 10, 1)} pips)",
            "Kalender Ekonomi ForexFactory",
            "Arus Berita Global & Geopolitik XAU/USD",
        ]

        return {
            "bias": bias,
            "confidence_score": confidence,
            "summary": summary,
            "fundamental_notes": fund_notes,
            "geopolitical_notes": geo_notes,
            "technical_notes": tech_notes,
            "key_levels": {
                "support": valid_sups[:2],
                "resistance": valid_res[:2],
            },
            "trade_setup": trade_setup,
            "risk_factors": risks,
            "sources": sources,
        }
