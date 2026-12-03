import 'dart:async';
import 'dart:convert';
import 'dart:js_interop';
import 'dart:math';
import 'dart:ui_web' as ui_web;
import 'package:flutter/material.dart';
import 'package:web/web.dart' as web;
import '../../data/models/price_candle_model.dart';
import '../../data/models/technical_indicators_model.dart';
import '../../data/models/trade_setup_model.dart';

const String _tvLwViewType = 'tv-lightweight-zone-chart-v1';

bool _tvLwViewFactoryRegistered = false;
bool _tvLwListenerRegistered = false;
bool _tvLwIframeReady = false;
web.HTMLIFrameElement? _tvLwActiveIframe;
StreamSubscription<web.MessageEvent>? _tvLwMsgSub;

String? _pendingFullPayloadJson;
Map<String, dynamic>? _cachedFullPayloadMap;
String? _lastFullSignature;
String? _lastTickSignature;
String? _lastTimeframeSent;

void _ensureMessageListener() {
  if (_tvLwListenerRegistered) return;
  _tvLwListenerRegistered = true;
  _tvLwMsgSub?.cancel();
  _tvLwMsgSub = web.window.onMessage.listen((web.MessageEvent event) {
    final data = event.data?.dartify();
    if (data == 'TV_LW_READY') {
      _tvLwIframeReady = true;
      _flushPendingPayload();
    }
  });
}

void _flushPendingPayload() {
  final iframe = _tvLwActiveIframe;
  final jsonStr = _pendingFullPayloadJson;
  if (!_tvLwIframeReady || iframe == null || jsonStr == null) return;
  iframe.contentWindow?.postMessage(jsonStr.toJS, '*'.toJS);
}

void _postMessageJson(String jsonStr) {
  final iframe = _tvLwActiveIframe;
  if (!_tvLwIframeReady || iframe == null) return;
  iframe.contentWindow?.postMessage(jsonStr.toJS, '*'.toJS);
}

Widget buildTvLightweightWidget({
  required List<PriceCandleModel> candles,
  TechnicalIndicatorsModel? indicators,
  TradeSetupModel? tradeSetup,
  required String timeframe,
  required bool showSmcObFvg,
  required bool showSnrFlip,
  required bool showOteLiq,
  required bool showEmaVwap,
  required bool showSetup,
  required ValueChanged<String> onTimeframeChanged,
  double height = 430,
}) {
  _ensureMessageListener();

  if (!_tvLwViewFactoryRegistered) {
    _tvLwViewFactoryRegistered = true;
    ui_web.platformViewRegistry.registerViewFactory(
      _tvLwViewType,
      (int viewId) {
        final iframe = web.HTMLIFrameElement()
          ..style.border = 'none'
          ..style.width = '100%'
          ..style.height = '100%'
          ..style.display = 'block'
          ..style.backgroundColor = '#131722'
          ..srcdoc = _buildLightweightHtml().toJS;
        _tvLwIframeReady = false;
        _tvLwActiveIframe = iframe;
        return iframe;
      },
    );
  }

  _dispatchChartData(
    candles: candles,
    indicators: indicators,
    tradeSetup: tradeSetup,
    timeframe: timeframe,
    showSmcObFvg: showSmcObFvg,
    showSnrFlip: showSnrFlip,
    showOteLiq: showOteLiq,
    showEmaVwap: showEmaVwap,
    showSetup: showSetup,
  );

  return Container(
    height: height,
    width: double.infinity,
    color: const Color(0xFF131722),
    child: const HtmlElementView(viewType: _tvLwViewType),
  );
}

void _dispatchChartData({
  required List<PriceCandleModel> candles,
  required TechnicalIndicatorsModel? indicators,
  required TradeSetupModel? tradeSetup,
  required String timeframe,
  required bool showSmcObFvg,
  required bool showSnrFlip,
  required bool showOteLiq,
  required bool showEmaVwap,
  required bool showSetup,
}) {
  if (candles.isEmpty) return;

  // Lightweight Charts requires strictly ascending unique integer timestamps.
  // Shift +7h (25200s) so axis ticks & crosshair natively display WIB (UTC+7).
  const int wibOffsetSeconds = 25200;
  final Map<int, Map<String, dynamic>> byTime = {};
  for (final c in candles) {
    final t = (c.timestamp.toUtc().millisecondsSinceEpoch ~/ 1000) + wibOffsetSeconds;
    byTime[t] = {
      'time': t,
      'open': double.parse(c.open.toStringAsFixed(2)),
      'high': double.parse(c.high.toStringAsFixed(2)),
      'low': double.parse(c.low.toStringAsFixed(2)),
      'close': double.parse(c.close.toStringAsFixed(2)),
    };
  }
  final sortedTimes = byTime.keys.toList()..sort();
  final List<Map<String, dynamic>> bars = [
    for (final t in sortedTimes) byTime[t]!,
  ];
  if (bars.isEmpty) return;

  final firstT = bars.first['time'] as int;
  final lastBar = bars.last;
  final lastT = lastBar['time'] as int;
  final tickSig =
      '$lastT|${lastBar['open']}|${lastBar['high']}|${lastBar['low']}|${lastBar['close']}';

  final String zoneSig = _buildZoneSignature(
    indicators: indicators,
    tradeSetup: tradeSetup,
    showSmcObFvg: showSmcObFvg,
    showSnrFlip: showSnrFlip,
    showOteLiq: showOteLiq,
    showEmaVwap: showEmaVwap,
    showSetup: showSetup,
  );
  final String fullSig =
      '$timeframe|${bars.length}|$firstT|$lastT|$zoneSig';

  if (fullSig != _lastFullSignature || _cachedFullPayloadMap == null) {
    final bool timeframeChanged =
        _lastTimeframeSent != null && _lastTimeframeSent != timeframe;
    final bool firstLoad = _lastFullSignature == null;

    final ema9 = showEmaVwap ? _computeEmaSeries(bars, 9) : <Map<String, dynamic>>[];
    final ema21 = showEmaVwap ? _computeEmaSeries(bars, 21) : <Map<String, dynamic>>[];
    final zones = <Map<String, dynamic>>[];
    final priceLines = <Map<String, dynamic>>[];

    _populateOverlays(
      zones: zones,
      priceLines: priceLines,
      indicators: indicators,
      tradeSetup: tradeSetup,
      showSmcObFvg: showSmcObFvg,
      showSnrFlip: showSnrFlip,
      showOteLiq: showOteLiq,
      showEmaVwap: showEmaVwap,
      showSetup: showSetup,
    );

    final payload = <String, dynamic>{
      'type': 'SET_DATA',
      'resetRange': firstLoad || timeframeChanged,
      'timeframe': timeframe.toLowerCase(),
      'candles': bars,
      'ema9': ema9,
      'ema21': ema21,
      'zones': zones,
      'priceLines': priceLines,
    };

    _cachedFullPayloadMap = payload;
    _pendingFullPayloadJson = jsonEncode(payload);
    _lastFullSignature = fullSig;
    _lastTickSignature = tickSig;
    _lastTimeframeSent = timeframe;

    _flushPendingPayload();
    return;
  }

  // Smooth 5s live price tick update without resetting chart pan/zoom.
  if (tickSig != _lastTickSignature) {
    _lastTickSignature = tickSig;

    // Keep cached full payload synchronized in case user switches tabs & remounts iframe.
    final cachedCandles = _cachedFullPayloadMap!['candles'] as List<Map<String, dynamic>>;
    if (cachedCandles.isNotEmpty) {
      cachedCandles[cachedCandles.length - 1] = Map<String, dynamic>.from(lastBar);
      if (showEmaVwap) {
        _cachedFullPayloadMap!['ema9'] = _computeEmaSeries(cachedCandles, 9);
        _cachedFullPayloadMap!['ema21'] = _computeEmaSeries(cachedCandles, 21);
      }
      _pendingFullPayloadJson = jsonEncode(_cachedFullPayloadMap);
    }

    final tickMsg = jsonEncode({
      'type': 'TICK',
      'bar': lastBar,
      if (showEmaVwap && _cachedFullPayloadMap != null) ...{
        'ema9Last': (_cachedFullPayloadMap!['ema9'] as List).isNotEmpty
            ? (_cachedFullPayloadMap!['ema9'] as List).last
            : null,
        'ema21Last': (_cachedFullPayloadMap!['ema21'] as List).isNotEmpty
            ? (_cachedFullPayloadMap!['ema21'] as List).last
            : null,
      },
    });
    _postMessageJson(tickMsg);
  }
}

String _buildZoneSignature({
  required TechnicalIndicatorsModel? indicators,
  required TradeSetupModel? tradeSetup,
  required bool showSmcObFvg,
  required bool showSnrFlip,
  required bool showOteLiq,
  required bool showEmaVwap,
  required bool showSetup,
}) {
  final indPart = indicators == null
      ? 'noind'
      : '${indicators.smcEvent}|${indicators.smcBreakLevel}|'
          '${indicators.bullishObs.map((z) => '${z.low}:${z.high}').join(',')}|'
          '${indicators.bearishObs.map((z) => '${z.low}:${z.high}').join(',')}|'
          '${indicators.bullishFvgs.map((z) => '${z.low}:${z.high}').join(',')}|'
          '${indicators.bearishFvgs.map((z) => '${z.low}:${z.high}').join(',')}|'
          '${indicators.demandZones.map((z) => '${z.low}:${z.high}').join(',')}|'
          '${indicators.supplyZones.map((z) => '${z.low}:${z.high}').join(',')}|'
          '${indicators.bullishOte?.low}:${indicators.bullishOte?.high}|'
          '${indicators.bearishOte?.low}:${indicators.bearishOte?.high}|'
          '${indicators.bslPools.take(2).join(',')}|'
          '${indicators.sslPools.take(2).join(',')}|'
          '${indicators.vwap}|'
          '${indicators.supportLevels.take(2).join(',')}|'
          '${indicators.resistanceLevels.take(2).join(',')}';

  final setupPart = (tradeSetup == null || tradeSetup.entryPrice <= 0)
      ? 'nosetup'
      : '${tradeSetup.action}|${tradeSetup.entryPrice}|${tradeSetup.stopLoss}|'
          '${tradeSetup.takeProfit1}|${tradeSetup.takeProfit2}';

  return '$showSmcObFvg|$showSnrFlip|$showOteLiq|$showEmaVwap|$showSetup|$indPart|$setupPart';
}

List<Map<String, dynamic>> _computeEmaSeries(
  List<Map<String, dynamic>> bars,
  int period,
) {
  if (bars.isEmpty) return const [];
  final double k = 2.0 / (period + 1);
  double ema = (bars.first['close'] as num).toDouble();
  final List<Map<String, dynamic>> out = [];
  for (final bar in bars) {
    final c = (bar['close'] as num).toDouble();
    ema = (c - ema) * k + ema;
    out.add({
      'time': bar['time'],
      'value': double.parse(ema.toStringAsFixed(2)),
    });
  }
  return out;
}

void _populateOverlays({
  required List<Map<String, dynamic>> zones,
  required List<Map<String, dynamic>> priceLines,
  required TechnicalIndicatorsModel? indicators,
  required TradeSetupModel? tradeSetup,
  required bool showSmcObFvg,
  required bool showSnrFlip,
  required bool showOteLiq,
  required bool showEmaVwap,
  required bool showSetup,
}) {
  if (indicators != null) {
    // 1. Fib OTE & Liquidity Pools & BOS/CHoCH
    if (showOteLiq) {
      if (indicators.bullishOte != null) {
        zones.add({
          'low': indicators.bullishOte!.low,
          'high': indicators.bullishOte!.high,
          'label': 'FIB OTE 0.618–0.786',
          'fillColor': 'rgba(243, 201, 120, 0.14)',
          'borderColor': 'rgba(243, 201, 120, 0.72)',
          'textColor': '#F3C978',
          'dashed': true,
          'rightHalfOnly': false,
        });
      }
      if (indicators.bearishOte != null) {
        zones.add({
          'low': indicators.bearishOte!.low,
          'high': indicators.bearishOte!.high,
          'label': 'BEAR OTE 0.618–0.786',
          'fillColor': 'rgba(245, 158, 11, 0.12)',
          'borderColor': 'rgba(245, 158, 11, 0.65)',
          'textColor': '#FBBF24',
          'dashed': true,
          'rightHalfOnly': false,
        });
      }
      for (final bsl in indicators.bslPools.take(2)) {
        priceLines.add({
          'price': bsl,
          'title': 'BSL \$\$\$',
          'color': 'rgba(251, 113, 133, 0.85)',
          'lineWidth': 1,
          'lineStyle': 1, // Dotted
        });
      }
      for (final ssl in indicators.sslPools.take(2)) {
        priceLines.add({
          'price': ssl,
          'title': 'SSL \$\$\$',
          'color': 'rgba(52, 211, 153, 0.85)',
          'lineWidth': 1,
          'lineStyle': 1, // Dotted
        });
      }
      if (indicators.smcBreakLevel != null &&
          indicators.smcBreakLevel! > 0 &&
          indicators.smcEvent != 'CONSOLIDATION') {
        priceLines.add({
          'price': indicators.smcBreakLevel!,
          'title': indicators.smcEvent,
          'color': indicators.smcBias == 'BULLISH'
              ? 'rgba(52, 211, 153, 0.90)'
              : 'rgba(251, 113, 133, 0.90)',
          'lineWidth': 1,
          'lineStyle': 2, // Dashed
        });
      }
    }

    // 2. SNR / Flip RBS & SBR
    if (showSnrFlip) {
      if (indicators.demandZones.isNotEmpty || indicators.supplyZones.isNotEmpty) {
        for (final z in indicators.demandZones.take(2)) {
          final bool isFlip = z.zoneType.toUpperCase().contains('RBS');
          zones.add({
            'low': z.low,
            'high': z.high,
            'label': '${isFlip ? 'FLIP RBS' : 'SNR DEMAND'} (${z.touches}x)',
            'fillColor': 'rgba(56, 189, 248, 0.12)',
            'borderColor': 'rgba(56, 189, 248, 0.62)',
            'textColor': '#38BDF8',
            'dashed': false,
            'rightHalfOnly': false,
          });
        }
        for (final z in indicators.supplyZones.take(2)) {
          final bool isFlip = z.zoneType.toUpperCase().contains('SBR');
          zones.add({
            'low': z.low,
            'high': z.high,
            'label': '${isFlip ? 'FLIP SBR' : 'SNR SUPPLY'} (${z.touches}x)',
            'fillColor': 'rgba(251, 146, 60, 0.12)',
            'borderColor': 'rgba(251, 146, 60, 0.62)',
            'textColor': '#FB923C',
            'dashed': false,
            'rightHalfOnly': false,
          });
        }
      } else {
        for (var i = 0; i < min(2, indicators.supportLevels.length); i++) {
          priceLines.add({
            'price': indicators.supportLevels[i],
            'title': 'S${i + 1}',
            'color': 'rgba(56, 189, 248, 0.70)',
            'lineWidth': 1,
            'lineStyle': 2,
          });
        }
        for (var i = 0; i < min(2, indicators.resistanceLevels.length); i++) {
          priceLines.add({
            'price': indicators.resistanceLevels[i],
            'title': 'R${i + 1}',
            'color': 'rgba(251, 146, 60, 0.70)',
            'lineWidth': 1,
            'lineStyle': 2,
          });
        }
      }
    }

    // 3. SMC Fair Value Gaps & Order Blocks
    if (showSmcObFvg) {
      for (final fvg in indicators.bullishFvgs.take(2)) {
        zones.add({
          'low': fvg.low,
          'high': fvg.high,
          'label': 'BULL FVG',
          'fillColor': 'rgba(34, 211, 238, 0.15)',
          'borderColor': 'rgba(34, 211, 238, 0.80)',
          'textColor': '#22D3EE',
          'dashed': true,
          'rightHalfOnly': false,
        });
      }
      for (final fvg in indicators.bearishFvgs.take(2)) {
        zones.add({
          'low': fvg.low,
          'high': fvg.high,
          'label': 'BEAR FVG',
          'fillColor': 'rgba(232, 121, 249, 0.15)',
          'borderColor': 'rgba(232, 121, 249, 0.80)',
          'textColor': '#E879F9',
          'dashed': true,
          'rightHalfOnly': false,
        });
      }
      for (final ob in indicators.bullishObs.take(2)) {
        zones.add({
          'low': ob.low,
          'high': ob.high,
          'label': 'BULL OB',
          'fillColor': 'rgba(52, 211, 153, 0.20)',
          'borderColor': 'rgba(52, 211, 153, 0.92)',
          'textColor': '#34D399',
          'dashed': false,
          'rightHalfOnly': false,
        });
      }
      for (final ob in indicators.bearishObs.take(2)) {
        zones.add({
          'low': ob.low,
          'high': ob.high,
          'label': 'BEAR OB',
          'fillColor': 'rgba(244, 63, 94, 0.20)',
          'borderColor': 'rgba(244, 63, 94, 0.92)',
          'textColor': '#FB7185',
          'dashed': false,
          'rightHalfOnly': false,
        });
      }
    }

    // 4. Session VWAP line
    if (showEmaVwap && indicators.vwap != null && indicators.vwap! > 0) {
      priceLines.add({
        'price': indicators.vwap!,
        'title': 'VWAP',
        'color': 'rgba(192, 132, 252, 0.85)',
        'lineWidth': 1,
        'lineStyle': 1, // Dotted
      });
    }
  }

  // 5. TradingView Risk/Reward Position Boxes & Entry / SL / TP1 / TP2
  if (showSetup && tradeSetup != null && tradeSetup.entryPrice > 0) {
    final entry = tradeSetup.entryPrice;
    final sl = tradeSetup.stopLoss;
    final tp1 = tradeSetup.takeProfit1;
    final tp2 = tradeSetup.takeProfit2 > 0 ? tradeSetup.takeProfit2 : tp1;

    if (sl > 0) {
      zones.add({
        'low': min(entry, sl),
        'high': max(entry, sl),
        'label': 'RISK -${tradeSetup.riskPips.toStringAsFixed(0)}p',
        'fillColor': 'rgba(244, 63, 94, 0.16)',
        'borderColor': 'rgba(244, 63, 94, 0.65)',
        'textColor': '#FB7185',
        'dashed': false,
        'rightHalfOnly': true,
      });
      priceLines.add({
        'price': sl,
        'title': 'SL -${tradeSetup.riskPips.toStringAsFixed(0)}p',
        'color': '#F43F5E',
        'lineWidth': 2,
        'lineStyle': 0, // Solid
      });
    }

    if (tp2 > 0) {
      final double rewardPips = tradeSetup.takeProfit2 > 0
          ? tradeSetup.rewardTp2Pips
          : tradeSetup.rewardTp1Pips;
      zones.add({
        'low': min(entry, tp2),
        'high': max(entry, tp2),
        'label': 'REWARD +${rewardPips.toStringAsFixed(0)}p',
        'fillColor': 'rgba(34, 197, 94, 0.14)',
        'borderColor': 'rgba(34, 197, 94, 0.60)',
        'textColor': '#34D399',
        'dashed': false,
        'rightHalfOnly': true,
      });
    }

    priceLines.add({
      'price': entry,
      'title': 'ENTRY ${tradeSetup.action}',
      'color': '#F3C978',
      'lineWidth': 2,
      'lineStyle': 0, // Solid
    });

    if (tp1 > 0) {
      priceLines.add({
        'price': tp1,
        'title': 'TP1 +${tradeSetup.rewardTp1Pips.toStringAsFixed(0)}p',
        'color': '#34D399',
        'lineWidth': 1,
        'lineStyle': 2, // Dashed
      });
    }
    if (tradeSetup.takeProfit2 > 0) {
      priceLines.add({
        'price': tradeSetup.takeProfit2,
        'title': 'TP2 +${tradeSetup.rewardTp2Pips.toStringAsFixed(0)}p',
        'color': '#10B981',
        'lineWidth': 1,
        'lineStyle': 2, // Dashed
      });
    }
  }
}

String _buildLightweightHtml() {
  return r'''<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
<style>
  * { box-sizing: border-box; }
  html, body {
    margin: 0;
    padding: 0;
    width: 100%;
    height: 100%;
    overflow: hidden;
    background: #131722;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    user-select: none;
    -webkit-user-select: none;
  }
  #chart-wrap {
    position: relative;
    width: 100vw;
    height: 100vh;
    background: #131722;
    touch-action: none;
    overflow: hidden;
  }
  #chart-root {
    position: absolute;
    inset: 0;
    z-index: 1;
  }
  #zone-overlay {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    pointer-events: none;
    z-index: 4;
  }
  #ohlc-hud {
    position: absolute;
    top: 8px;
    left: 10px;
    z-index: 6;
    pointer-events: none;
    padding: 4px 8px;
    border-radius: 7px;
    background: rgba(15, 23, 42, 0.78);
    border: 1px solid rgba(255, 255, 255, 0.08);
    backdrop-filter: blur(6px);
    color: #CBD5E1;
    font-size: 10.5px;
    font-weight: 600;
    line-height: 1.35;
    max-width: calc(100vw - 88px);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  #reset-btn {
    position: absolute;
    bottom: 34px;
    left: 10px;
    z-index: 8;
    padding: 4px 9px;
    border-radius: 7px;
    background: rgba(19, 23, 34, 0.88);
    border: 1px solid rgba(243, 201, 120, 0.35);
    color: #F3C978;
    font-size: 10px;
    font-weight: 700;
    cursor: pointer;
    letter-spacing: 0.2px;
  }
  #reset-btn:hover {
    background: rgba(243, 201, 120, 0.16);
  }
</style>
</head>
<body>
<div id="chart-wrap">
  <div id="chart-root"></div>
  <canvas id="zone-overlay"></canvas>
  <div id="ohlc-hud">Memuat TradingView Engine...</div>
  <button id="reset-btn" type="button" title="Reset Zoom & Auto Scale">↺ Auto</button>
</div>
<script>
(function() {
  var earlyQueue = [];
  var engineReady = false;
  var chart = null;
  var candleSeries = null;
  var ema9Series = null;
  var ema21Series = null;
  var activePriceLines = [];
  var activeZones = [];
  var currentBars = [];
  var currentTf = '15m';
  var rafPending = false;
  var lastRefY = '';

  window.addEventListener('message', function(ev) {
    var payload = ev.data;
    if (typeof payload === 'string') {
      if (payload === 'TV_LW_READY') return;
      try { payload = JSON.parse(payload); } catch (_) { return; }
    }
    if (!payload || typeof payload !== 'object' || !payload.type) return;
    if (!engineReady) {
      if (payload.type === 'SET_DATA') {
        earlyQueue = [payload];
      } else {
        earlyQueue.push(payload);
      }
      return;
    }
    handlePayload(payload);
  });

  function formatWibTime(utcShiftedSec) {
    var d = new Date(utcShiftedSec * 1000);
    var months = ['Jan','Feb','Mar','Apr','Mei','Jun','Jul','Agu','Sep','Okt','Nov','Des'];
    var dd = String(d.getUTCDate()).padStart(2, '0');
    var mm = months[d.getUTCMonth()] || 'Jan';
    if (currentTf === '1d') {
      return dd + ' ' + mm + ' ' + d.getUTCFullYear();
    }
    var hh = String(d.getUTCHours()).padStart(2, '0');
    var mi = String(d.getUTCMinutes()).padStart(2, '0');
    return dd + ' ' + mm + ' ' + hh + ':' + mi + ' WIB';
  }

  function updateHud(bar) {
    var hud = document.getElementById('ohlc-hud');
    if (!hud) return;
    if (!bar) {
      if (currentBars.length === 0) return;
      bar = currentBars[currentBars.length - 1];
    }
    var diff = bar.close - bar.open;
    var color = diff >= 0 ? '#22C55E' : '#EF4444';
    var sign = diff >= 0 ? '+' : '';
    hud.innerHTML =
      '<span style="color:#F3C978;font-weight:800;">XAUUSD</span> ' +
      '<span style="color:#94A3B8;">' + formatWibTime(bar.time) + '</span> ' +
      'O:<span style="color:#F8FAFC;">' + bar.open.toFixed(2) + '</span> ' +
      'H:<span style="color:#F8FAFC;">' + bar.high.toFixed(2) + '</span> ' +
      'L:<span style="color:#F8FAFC;">' + bar.low.toFixed(2) + '</span> ' +
      'C:<span style="color:' + color + ';font-weight:800;">' + bar.close.toFixed(2) + '</span> ' +
      '<span style="color:' + color + ';">(' + sign + diff.toFixed(2) + ')</span>';
  }

  function resetView() {
    if (!chart || currentBars.length === 0) return;
    try {
      chart.priceScale('right').applyOptions({ autoScale: true });
      if (currentBars.length > 55) {
        chart.timeScale().setVisibleLogicalRange({
          from: currentBars.length - 55,
          to: currentBars.length + 6
        });
      } else {
        chart.timeScale().fitContent();
      }
      scheduleOverlayDraw();
    } catch (_) {}
  }

  function scheduleOverlayDraw() {
    if (rafPending) return;
    rafPending = true;
    requestAnimationFrame(function() {
      rafPending = false;
      drawZonesOverlay();
    });
  }

  function drawRoundedRect(ctx, x, y, w, h, r) {
    var radius = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + radius, y);
    ctx.arcTo(x + w, y, x + w, y + h, radius);
    ctx.arcTo(x + w, y + h, x, y + h, radius);
    ctx.arcTo(x, y + h, x, y, radius);
    ctx.arcTo(x, y, x + w, y, radius);
    ctx.closePath();
  }

  function drawZonesOverlay() {
    var canvas = document.getElementById('zone-overlay');
    var wrap = document.getElementById('chart-wrap');
    if (!canvas || !wrap || !chart || !candleSeries) return;

    var w = wrap.clientWidth;
    var h = wrap.clientHeight;
    if (w <= 0 || h <= 0) return;

    var dpr = window.devicePixelRatio || 1;
    var targetW = Math.round(w * dpr);
    var targetH = Math.round(h * dpr);
    if (canvas.width !== targetW || canvas.height !== targetH) {
      canvas.width = targetW;
      canvas.height = targetH;
    }

    var ctx = canvas.getContext('2d');
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    if (!activeZones || activeZones.length === 0 || currentBars.length === 0) return;

    var rightAxisW = 64;
    var bottomAxisH = 26;
    try { rightAxisW = chart.priceScale('right').width() || 64; } catch (_) {}
    try { bottomAxisH = chart.timeScale().height() || 26; } catch (_) {}

    var plotW = Math.max(10, w - rightAxisW);
    var plotH = Math.max(10, h - bottomAxisH);

    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, plotW, plotH);
    ctx.clip();

    var usedLabelTops = [];
    for (var i = 0; i < activeZones.length; i++) {
      var z = activeZones[i];
      var yHigh = candleSeries.priceToCoordinate(z.high);
      var yLow = candleSeries.priceToCoordinate(z.low);
      if (yHigh === null || yLow === null || !isFinite(yHigh) || !isFinite(yLow)) continue;
      if ((yHigh < -12 && yLow < -12) || (yHigh > plotH + 12 && yLow > plotH + 12)) continue;

      var rawTop = Math.min(yHigh, yLow);
      var rawBot = Math.max(yHigh, yLow);
      if (rawBot - rawTop < 3) {
        var mid = (rawTop + rawBot) * 0.5;
        rawTop = mid - 1.5;
        rawBot = mid + 1.5;
      }

      var top = Math.max(-1, Math.min(plotH + 1, rawTop));
      var bot = Math.max(-1, Math.min(plotH + 1, rawBot));
      var boxH = Math.max(2, bot - top);

      var x0 = z.rightHalfOnly ? Math.round(plotW * 0.55) : 0;
      var x1 = plotW;
      var boxW = Math.max(12, x1 - x0);

      // Shaded zone rectangle
      ctx.fillStyle = z.fillColor || 'rgba(56,189,248,0.14)';
      ctx.fillRect(x0, top, boxW, boxH);

      // Left anchor vertical accent
      ctx.fillStyle = z.borderColor || '#38BDF8';
      ctx.fillRect(x0, top, 2.5, boxH);

      // Top & bottom border lines
      ctx.save();
      ctx.strokeStyle = z.borderColor || 'rgba(56,189,248,0.75)';
      ctx.lineWidth = 1;
      if (z.dashed) ctx.setLineDash([4, 3]);
      ctx.beginPath();
      ctx.moveTo(x0, top + 0.5);
      ctx.lineTo(x1, top + 0.5);
      ctx.moveTo(x0, bot - 0.5);
      ctx.lineTo(x1, bot - 0.5);
      ctx.stroke();
      ctx.restore();

      // Label pill with collision nudging
      var labelText = String(z.label || '');
      if (labelText.length > 0 && rawBot >= 4 && rawTop <= plotH - 4) {
        ctx.font = '700 9.5px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
        var tw = ctx.measureText(labelText).width;
        var padX = 5;
        var pillW = Math.min(boxW - 8, tw + padX * 2);
        var pillH = 14;
        var pillX = z.rightHalfOnly ? (x0 + 6) : 8;
        var pillY = Math.max(28, Math.min(plotH - pillH - 2, top + 2));

        for (var k = 0; k < usedLabelTops.length; k++) {
          if (Math.abs(pillY - usedLabelTops[k]) < 15) {
            var alt = usedLabelTops[k] + 15;
            if (alt + pillH <= plotH - 2) {
              pillY = alt;
            } else {
              pillY = Math.max(28, usedLabelTops[k] - 15);
            }
          }
        }
        usedLabelTops.push(pillY);

        drawRoundedRect(ctx, pillX, pillY, Math.max(20, pillW), pillH, 4);
        ctx.fillStyle = 'rgba(12, 16, 28, 0.88)';
        ctx.fill();
        ctx.strokeStyle = z.borderColor || 'rgba(56,189,248,0.75)';
        ctx.lineWidth = 0.8;
        ctx.stroke();

        ctx.fillStyle = z.textColor || '#F8FAFC';
        ctx.textBaseline = 'middle';
        ctx.fillText(labelText, pillX + padX, pillY + pillH * 0.5 + 0.5, Math.max(10, pillW - padX * 2));
      }
    }
    ctx.restore();
  }

  function applyPriceLines(lines) {
    if (!candleSeries) return;
    for (var i = 0; i < activePriceLines.length; i++) {
      try { candleSeries.removePriceLine(activePriceLines[i]); } catch (_) {}
    }
    activePriceLines = [];
    if (!Array.isArray(lines)) return;

    for (var j = 0; j < lines.length; j++) {
      var l = lines[j];
      if (!l || typeof l.price !== 'number') continue;
      try {
        var pl = candleSeries.createPriceLine({
          price: l.price,
          color: l.color || '#F3C978',
          lineWidth: l.lineWidth || 1,
          lineStyle: typeof l.lineStyle === 'number' ? l.lineStyle : 2,
          axisLabelVisible: true,
          title: l.title || '',
        });
        activePriceLines.push(pl);
      } catch (_) {}
    }
  }

  function handlePayload(payload) {
    if (!chart || !candleSeries) return;
    if (payload.type === 'SET_DATA') {
      var isFirstDataOnChart = (currentBars.length === 0);
      currentTf = payload.timeframe || currentTf;
      currentBars = Array.isArray(payload.candles) ? payload.candles : [];
      activeZones = Array.isArray(payload.zones) ? payload.zones : [];

      candleSeries.setData(currentBars);
      if (ema9Series) {
        ema9Series.setData(Array.isArray(payload.ema9) ? payload.ema9 : []);
      }
      if (ema21Series) {
        ema21Series.setData(Array.isArray(payload.ema21) ? payload.ema21 : []);
      }
      applyPriceLines(payload.priceLines || []);
      updateHud(null);

      if (payload.resetRange || isFirstDataOnChart) {
        resetView();
      } else {
        scheduleOverlayDraw();
      }
    } else if (payload.type === 'TICK' && payload.bar) {
      var bar = payload.bar;
      if (currentBars.length > 0 && currentBars[currentBars.length - 1].time === bar.time) {
        currentBars[currentBars.length - 1] = bar;
      } else {
        currentBars.push(bar);
      }
      candleSeries.update(bar);
      if (ema9Series && payload.ema9Last) {
        try { ema9Series.update(payload.ema9Last); } catch (_) {}
      }
      if (ema21Series && payload.ema21Last) {
        try { ema21Series.update(payload.ema21Last); } catch (_) {}
      }
      updateHud(bar);
      scheduleOverlayDraw();
    }
  }

  function initChart() {
    if (!window.LightweightCharts) return false;
    var root = document.getElementById('chart-root');
    if (!root) return false;

    chart = LightweightCharts.createChart(root, {
      autoSize: true,
      layout: {
        background: { type: 'solid', color: '#131722' },
        textColor: '#94A3B8',
        fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        fontSize: 11,
      },
      grid: {
        vertLines: { color: 'rgba(255, 255, 255, 0.04)' },
        horzLines: { color: 'rgba(255, 255, 255, 0.05)' },
      },
      crosshair: {
        mode: LightweightCharts.CrosshairMode.Normal,
        vertLine: {
          color: 'rgba(243, 201, 120, 0.45)',
          labelBackgroundColor: '#1E293B',
        },
        horzLine: {
          color: 'rgba(243, 201, 120, 0.45)',
          labelBackgroundColor: '#1E293B',
        },
      },
      rightPriceScale: {
        borderColor: 'rgba(255, 255, 255, 0.10)',
        scaleMargins: { top: 0.10, bottom: 0.10 },
      },
      timeScale: {
        borderColor: 'rgba(255, 255, 255, 0.10)',
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 8,
        barSpacing: 8,
        minBarSpacing: 3,
      },
      localization: {
        timeFormatter: function(time) {
          if (typeof time === 'number') return formatWibTime(time);
          return String(time || '');
        },
        priceFormatter: function(p) {
          return Number(p).toFixed(2);
        },
      },
    });

    candleSeries = chart.addCandlestickSeries({
      upColor: '#22C55E',
      downColor: '#EF4444',
      borderVisible: false,
      wickUpColor: '#22C55E',
      wickDownColor: '#EF4444',
      priceFormat: { type: 'price', precision: 2, minMove: 0.01 },
    });

    ema9Series = chart.addLineSeries({
      color: '#F3C978',
      lineWidth: 1.5,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerVisible: false,
    });

    ema21Series = chart.addLineSeries({
      color: '#38BDF8',
      lineWidth: 1.5,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerVisible: false,
    });

    chart.timeScale().subscribeVisibleLogicalRangeChange(function() {
      scheduleOverlayDraw();
    });

    chart.subscribeCrosshairMove(function(param) {
      if (!param || !param.time) {
        updateHud(null);
        return;
      }
      var bar = param.seriesData ? param.seriesData.get(candleSeries) : null;
      if (bar) updateHud(bar);
    });

    var wrap = document.getElementById('chart-wrap');
    if (window.ResizeObserver && wrap) {
      new ResizeObserver(function() { scheduleOverlayDraw(); }).observe(wrap);
    }

    var onInteract = function() { scheduleOverlayDraw(); };
    wrap.addEventListener('pointermove', onInteract, { passive: true });
    wrap.addEventListener('pointerup', onInteract, { passive: true });
    wrap.addEventListener('wheel', onInteract, { passive: true });
    wrap.addEventListener('touchmove', onInteract, { passive: true });

    // Lightweight drift check for inertial deceleration or right-axis scaling
    setInterval(function() {
      if (!candleSeries || currentBars.length === 0 || activeZones.length === 0) return;
      var z0 = activeZones[0];
      var yA = candleSeries.priceToCoordinate(z0.high);
      var yB = candleSeries.priceToCoordinate(z0.low);
      var sig = String(yA) + '|' + String(yB);
      if (sig !== lastRefY) {
        lastRefY = sig;
        scheduleOverlayDraw();
      }
    }, 220);

    var btn = document.getElementById('reset-btn');
    if (btn) btn.addEventListener('click', resetView);

    engineReady = true;
    for (var i = 0; i < earlyQueue.length; i++) {
      handlePayload(earlyQueue[i]);
    }
    earlyQueue = [];

    try { window.parent.postMessage('TV_LW_READY', '*'); } catch (_) {}
    return true;
  }

  function loadScript(src, onOk, onErr) {
    var s = document.createElement('script');
    s.src = src;
    s.async = true;
    s.onload = onOk;
    s.onerror = onErr;
    document.head.appendChild(s);
  }

  loadScript(
    'https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js',
    function() { initChart(); },
    function() {
      loadScript(
        'https://cdn.jsdelivr.net/npm/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js',
        function() { initChart(); },
        function() {
          var hud = document.getElementById('ohlc-hud');
          if (hud) hud.textContent = 'Gagal memuat modul TradingView Lightweight.';
        }
      );
    }
  );
})();
</script>
</body>
</html>''';
}
