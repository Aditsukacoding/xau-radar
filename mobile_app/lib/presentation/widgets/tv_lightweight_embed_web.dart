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
const int _wibOffsetSeconds = 25200; // +7h WIB (UTC+7)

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
  AnalyzedZoneEntry? previewZone,
  required String timeframe,
  required bool showStructure,
  required bool showSmcObFvg,
  required bool showSnrFlip,
  required bool showOteLiq,
  required bool showEmaVwap,
  required bool showPivotBb,
  required bool showSetup,
  required bool isLightTheme,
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
          ..style.backgroundColor = isLightTheme ? '#FFFFFF' : '#131722'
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
    previewZone: previewZone,
    timeframe: timeframe,
    showStructure: showStructure,
    showSmcObFvg: showSmcObFvg,
    showSnrFlip: showSnrFlip,
    showOteLiq: showOteLiq,
    showEmaVwap: showEmaVwap,
    showPivotBb: showPivotBb,
    showSetup: showSetup,
    isLightTheme: isLightTheme,
  );

  return Container(
    height: height,
    width: double.infinity,
    color: isLightTheme ? Colors.white : const Color(0xFF131722),
    child: const HtmlElementView(viewType: _tvLwViewType),
  );
}

void _dispatchChartData({
  required List<PriceCandleModel> candles,
  required TechnicalIndicatorsModel? indicators,
  required TradeSetupModel? tradeSetup,
  required AnalyzedZoneEntry? previewZone,
  required String timeframe,
  required bool showStructure,
  required bool showSmcObFvg,
  required bool showSnrFlip,
  required bool showOteLiq,
  required bool showEmaVwap,
  required bool showPivotBb,
  required bool showSetup,
  required bool isLightTheme,
}) {
  if (candles.isEmpty) return;

  final Map<int, Map<String, dynamic>> byTime = {};
  for (final c in candles) {
    final t = (c.timestamp.toUtc().millisecondsSinceEpoch ~/ 1000) + _wibOffsetSeconds;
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
    previewZone: previewZone,
    showStructure: showStructure,
    showSmcObFvg: showSmcObFvg,
    showSnrFlip: showSnrFlip,
    showOteLiq: showOteLiq,
    showEmaVwap: showEmaVwap,
    showPivotBb: showPivotBb,
    showSetup: showSetup,
    isLightTheme: isLightTheme,
  );
  final String fullSig = '$timeframe|${bars.length}|$firstT|$lastT|$zoneSig';

  if (fullSig != _lastFullSignature || _cachedFullPayloadMap == null) {
    final bool timeframeChanged =
        _lastTimeframeSent != null && _lastTimeframeSent != timeframe;
    final bool firstLoad = _lastFullSignature == null;

    final ema9 = showEmaVwap ? _computeEmaSeries(bars, 9) : <Map<String, dynamic>>[];
    final ema21 = showEmaVwap ? _computeEmaSeries(bars, 21) : <Map<String, dynamic>>[];
    final (bbUpper, bbLower) = showPivotBb
        ? _computeBollingerSeries(bars, 20, 2.0)
        : (<Map<String, dynamic>>[], <Map<String, dynamic>>[]);

    final brackets = <Map<String, dynamic>>[];
    final zones = <Map<String, dynamic>>[];
    final priceLines = <Map<String, dynamic>>[];
    final Map<String, dynamic>? setupBox = _buildSetupBox(
      tradeSetup: tradeSetup,
      previewZone: previewZone,
      showSetup: showSetup,
    );

    final int defaultZoneStart = bars[max(0, bars.length - 30)]['time'] as int;

    _populateOverlays(
      brackets: brackets,
      zones: zones,
      priceLines: priceLines,
      defaultZoneStart: defaultZoneStart,
      indicators: indicators,
      tradeSetup: tradeSetup,
      previewZone: previewZone,
      showStructure: showStructure,
      showSmcObFvg: showSmcObFvg,
      showSnrFlip: showSnrFlip,
      showOteLiq: showOteLiq,
      showEmaVwap: showEmaVwap,
      showPivotBb: showPivotBb,
      showSetup: showSetup,
    );

    final payload = <String, dynamic>{
      'type': 'SET_DATA',
      'resetRange': firstLoad || timeframeChanged,
      'theme': isLightTheme ? 'light' : 'dark',
      'timeframe': timeframe.toLowerCase(),
      'candles': bars,
      'ema9': ema9,
      'ema21': ema21,
      'bbUpper': bbUpper,
      'bbLower': bbLower,
      'brackets': brackets,
      'zones': zones,
      'setupBox': setupBox,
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

    final cachedCandles =
        _cachedFullPayloadMap!['candles'] as List<Map<String, dynamic>>;
    if (cachedCandles.isNotEmpty) {
      cachedCandles[cachedCandles.length - 1] = Map<String, dynamic>.from(lastBar);
      if (showEmaVwap) {
        _cachedFullPayloadMap!['ema9'] = _computeEmaSeries(cachedCandles, 9);
        _cachedFullPayloadMap!['ema21'] = _computeEmaSeries(cachedCandles, 21);
      }
      if (showPivotBb) {
        final (u, l) = _computeBollingerSeries(cachedCandles, 20, 2.0);
        _cachedFullPayloadMap!['bbUpper'] = u;
        _cachedFullPayloadMap!['bbLower'] = l;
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

Map<String, dynamic>? _buildSetupBox({
  required TradeSetupModel? tradeSetup,
  required AnalyzedZoneEntry? previewZone,
  required bool showSetup,
}) {
  if (previewZone != null && previewZone.entryPrice > 0) {
    return {
      'action': previewZone.action,
      'entry': previewZone.entryPrice,
      'sl': previewZone.stopLoss,
      'tp1': previewZone.takeProfit1,
      'tp2': previewZone.takeProfit2 > 0
          ? previewZone.takeProfit2
          : previewZone.takeProfit1,
      'riskPips': previewZone.riskPips,
      'rewardPips': previewZone.rewardTp2Pips,
    };
  }
  if (!showSetup || tradeSetup == null || tradeSetup.entryPrice <= 0) {
    return null;
  }
  final tp1 = tradeSetup.takeProfit1 > 0
      ? tradeSetup.takeProfit1
      : tradeSetup.entryPrice;
  final tp2 = tradeSetup.takeProfit2 > 0 ? tradeSetup.takeProfit2 : tp1;
  final rewardPips = tradeSetup.takeProfit2 > 0
      ? tradeSetup.rewardTp2Pips
      : tradeSetup.rewardTp1Pips;
  return {
    'action': tradeSetup.action,
    'entry': tradeSetup.entryPrice,
    'sl': tradeSetup.stopLoss,
    'tp1': tp1,
    'tp2': tp2,
    'riskPips': tradeSetup.riskPips,
    'rewardPips': rewardPips,
  };
}

String _buildZoneSignature({
  required TechnicalIndicatorsModel? indicators,
  required TradeSetupModel? tradeSetup,
  required AnalyzedZoneEntry? previewZone,
  required bool showStructure,
  required bool showSmcObFvg,
  required bool showSnrFlip,
  required bool showOteLiq,
  required bool showEmaVwap,
  required bool showPivotBb,
  required bool showSetup,
  required bool isLightTheme,
}) {
  final indPart = indicators == null
      ? 'noind'
      : '${indicators.smcEvent}|${indicators.smcBreakLevel}|'
          '${indicators.smcEvents.map((e) => '${e.type}:${e.fromTs}:${e.toTs}:${e.price}').join(',')}|'
          '${indicators.liquidityBrackets.map((b) => '${b.type}:${b.fromTs}:${b.toTs}:${b.price}').join(',')}|'
          '${indicators.bullishObs.map((z) => '${z.low}:${z.high}:${z.startTs}').join(',')}|'
          '${indicators.bearishObs.map((z) => '${z.low}:${z.high}:${z.startTs}').join(',')}|'
          '${indicators.bullishFvgs.map((z) => '${z.low}:${z.high}:${z.startTs}').join(',')}|'
          '${indicators.bearishFvgs.map((z) => '${z.low}:${z.high}:${z.startTs}').join(',')}|'
          '${indicators.demandZones.map((z) => '${z.low}:${z.high}:${z.startTs}').join(',')}|'
          '${indicators.supplyZones.map((z) => '${z.low}:${z.high}:${z.startTs}').join(',')}|'
          '${indicators.bullishOte?.low}:${indicators.bullishOte?.high}|'
          '${indicators.bearishOte?.low}:${indicators.bearishOte?.high}|'
          '${indicators.pivotP}:${indicators.pivotS1}:${indicators.pivotR1}|'
          '${indicators.vwap}';

  final setupPart = (tradeSetup == null || tradeSetup.entryPrice <= 0)
      ? 'nosetup'
      : '${tradeSetup.action}|${tradeSetup.entryPrice}|${tradeSetup.stopLoss}|'
          '${tradeSetup.takeProfit1}|${tradeSetup.takeProfit2}';

  final prevPart = previewZone == null
      ? 'noprev'
      : '${previewZone.action}|${previewZone.entryPrice}|${previewZone.stopLoss}|${previewZone.takeProfit2}';

  return '$isLightTheme|$showStructure|$showSmcObFvg|$showSnrFlip|$showOteLiq|$showEmaVwap|$showPivotBb|$showSetup|$indPart|$setupPart|$prevPart';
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

(List<Map<String, dynamic>>, List<Map<String, dynamic>>) _computeBollingerSeries(
  List<Map<String, dynamic>> bars,
  int period,
  double mult,
) {
  if (bars.length < period) {
    return (const <Map<String, dynamic>>[], const <Map<String, dynamic>>[]);
  }
  final upper = <Map<String, dynamic>>[];
  final lower = <Map<String, dynamic>>[];
  for (var i = period - 1; i < bars.length; i++) {
    double sum = 0.0;
    for (var j = i - period + 1; j <= i; j++) {
      sum += (bars[j]['close'] as num).toDouble();
    }
    final mean = sum / period;
    double sq = 0.0;
    for (var j = i - period + 1; j <= i; j++) {
      final d = (bars[j]['close'] as num).toDouble() - mean;
      sq += d * d;
    }
    final std = sqrt(sq / period);
    final t = bars[i]['time'];
    upper.add({'time': t, 'value': double.parse((mean + mult * std).toStringAsFixed(2))});
    lower.add({'time': t, 'value': double.parse((mean - mult * std).toStringAsFixed(2))});
  }
  return (upper, lower);
}

void _populateOverlays({
  required List<Map<String, dynamic>> brackets,
  required List<Map<String, dynamic>> zones,
  required List<Map<String, dynamic>> priceLines,
  required int defaultZoneStart,
  required TechnicalIndicatorsModel? indicators,
  required TradeSetupModel? tradeSetup,
  required AnalyzedZoneEntry? previewZone,
  required bool showStructure,
  required bool showSmcObFvg,
  required bool showSnrFlip,
  required bool showOteLiq,
  required bool showEmaVwap,
  required bool showPivotBb,
  required bool showSetup,
}) {
  int resolveStart(int? rawTs) =>
      (rawTs != null && rawTs > 0) ? rawTs + _wibOffsetSeconds : defaultZoneStart;

  if (indicators != null) {
    // 1. Chronological Market Structure Brackets (BOS, MSS, IDM)
    if (showStructure) {
      for (final ev in indicators.smcEvents) {
        brackets.add({
          'label': ev.type,
          'bias': ev.bias,
          'price': ev.price,
          'fromTime': ev.fromTs + _wibOffsetSeconds,
          'toTime': ev.toTs + _wibOffsetSeconds,
          'side': ev.side,
          'extendRight': false,
        });
      }
    }

    // 2. Time-Anchored Liquidity Brackets (EQL, EQH, BUY SIDE LIQUIDITY, SELL SIDE LIQUIDITY) + OTE
    if (showOteLiq) {
      for (final lb in indicators.liquidityBrackets) {
        brackets.add({
          'label': lb.type,
          'bias': lb.bias,
          'price': lb.price,
          'fromTime': lb.fromTs + _wibOffsetSeconds,
          'toTime': lb.toTs + _wibOffsetSeconds,
          'side': lb.side,
          'extendRight': lb.extendRight,
        });
      }

      final ChartZoneItem? alignedOte =
          indicators.trendDirection == 'BEARISH' && indicators.bearishOte != null
              ? indicators.bearishOte
              : indicators.bullishOte;
      if (alignedOte != null) {
        zones.add({
          'low': alignedOte.low,
          'high': alignedOte.high,
          'label': 'FIB OTE 0.618–0.786',
          'kind': 'OTE',
          'startTime': resolveStart(alignedOte.startTs),
          'dashed': true,
        });
      }
    }

    // 3. Time-Anchored Institutional Order Blocks & Fair Value Gaps
    if (showSmcObFvg) {
      for (final ob in indicators.bullishObs.take(2)) {
        zones.add({
          'low': ob.low,
          'high': ob.high,
          'label': 'ORDER BLOCK',
          'kind': 'OB_BULL',
          'startTime': resolveStart(ob.startTs),
          'dashed': false,
        });
      }
      for (final ob in indicators.bearishObs.take(1)) {
        zones.add({
          'low': ob.low,
          'high': ob.high,
          'label': 'ORDER BLOCK',
          'kind': 'OB_BEAR',
          'startTime': resolveStart(ob.startTs),
          'dashed': false,
        });
      }
      for (final fvg in indicators.bullishFvgs.take(1)) {
        zones.add({
          'low': fvg.low,
          'high': fvg.high,
          'label': 'FVG BULL',
          'kind': 'FVG_BULL',
          'startTime': resolveStart(fvg.startTs),
          'dashed': true,
        });
      }
      for (final fvg in indicators.bearishFvgs.take(1)) {
        zones.add({
          'low': fvg.low,
          'high': fvg.high,
          'label': 'FVG BEAR',
          'kind': 'FVG_BEAR',
          'startTime': resolveStart(fvg.startTs),
          'dashed': true,
        });
      }
    }

    // 4. Optional SNR / Flip RBS & SBR Zones
    if (showSnrFlip) {
      for (final z in indicators.demandZones.take(2)) {
        final bool isFlip = z.zoneType.toUpperCase().contains('RBS');
        zones.add({
          'low': z.low,
          'high': z.high,
          'label': '${isFlip ? 'FLIP RBS' : 'DEMAND'} (${z.touches}x)',
          'kind': 'SNR_DEMAND',
          'startTime': resolveStart(z.startTs),
          'dashed': false,
        });
      }
      for (final z in indicators.supplyZones.take(2)) {
        final bool isFlip = z.zoneType.toUpperCase().contains('SBR');
        zones.add({
          'low': z.low,
          'high': z.high,
          'label': '${isFlip ? 'FLIP SBR' : 'SUPPLY'} (${z.touches}x)',
          'kind': 'SNR_SUPPLY',
          'startTime': resolveStart(z.startTs),
          'dashed': false,
        });
      }
    }

    // 5. Optional Classic Pivot Points (P / S1 / R1) when Pivot/BB layer enabled
    if (showPivotBb) {
      if (indicators.pivotP != null && indicators.pivotP! > 0) {
        priceLines.add({
          'price': indicators.pivotP!,
          'title': 'Pivot P',
          'color': 'rgba(243, 201, 120, 0.78)',
          'lineWidth': 1,
          'lineStyle': 1,
          'lineVisible': true,
        });
      }
      if (indicators.pivotS1 != null && indicators.pivotS1! > 0) {
        priceLines.add({
          'price': indicators.pivotS1!,
          'title': 'Pivot S1',
          'color': 'rgba(56, 189, 248, 0.78)',
          'lineWidth': 1,
          'lineStyle': 2,
          'lineVisible': true,
        });
      }
      if (indicators.pivotR1 != null && indicators.pivotR1! > 0) {
        priceLines.add({
          'price': indicators.pivotR1!,
          'title': 'Pivot R1',
          'color': 'rgba(251, 146, 60, 0.78)',
          'lineWidth': 1,
          'lineStyle': 2,
          'lineVisible': true,
        });
      }
    }

    // 6. Optional Session VWAP
    if (showEmaVwap && indicators.vwap != null && indicators.vwap! > 0) {
      priceLines.add({
        'price': indicators.vwap!,
        'title': 'VWAP',
        'color': '#A855F7',
        'lineWidth': 1,
        'lineStyle': 1,
        'lineVisible': true,
      });
    }
  }

  // 7. Highlight selected AnalyzedZoneEntry box if active
  if (previewZone != null && previewZone.low > 0 && previewZone.high > 0) {
    zones.add({
      'low': previewZone.low,
      'high': previewZone.high,
      'label': 'ZONA DIPILIH (${previewZone.methods.take(2).join('+')})',
      'kind': previewZone.action == 'BUY' ? 'OB_BULL' : 'OB_BEAR',
      'startTime': resolveStart(previewZone.startTs),
      'dashed': false,
    });
  }

  // 8. Clean Right-Axis Price Tags for active Setup or Selected Zone
  final double? tagEntry = previewZone?.entryPrice ??
      (showSetup && tradeSetup != null && tradeSetup.entryPrice > 0
          ? tradeSetup.entryPrice
          : null);
  final double? tagSl = previewZone?.stopLoss ??
      (showSetup && tradeSetup != null && tradeSetup.stopLoss > 0
          ? tradeSetup.stopLoss
          : null);
  final double? tagTp = previewZone != null
      ? (previewZone.takeProfit2 > 0
          ? previewZone.takeProfit2
          : previewZone.takeProfit1)
      : (showSetup && tradeSetup != null
          ? (tradeSetup.takeProfit2 > 0
              ? tradeSetup.takeProfit2
              : tradeSetup.takeProfit1)
          : null);

  if (tagEntry != null && tagEntry > 0) {
    if (tagTp != null && tagTp > 0) {
      priceLines.add({
        'price': tagTp,
        'title': '',
        'color': '#06B6D4',
        'axisLabelColor': '#06B6D4',
        'axisLabelTextColor': '#FFFFFF',
        'lineVisible': false,
      });
    }
    priceLines.add({
      'price': tagEntry,
      'title': '',
      'color': '#475569',
      'axisLabelColor': '#475569',
      'axisLabelTextColor': '#FFFFFF',
      'lineVisible': false,
    });
    if (tagSl != null && tagSl > 0) {
      priceLines.add({
        'price': tagSl,
        'title': '',
        'color': '#0F172A',
        'axisLabelColor': '#0F172A',
        'axisLabelTextColor': '#FFFFFF',
        'lineVisible': false,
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
    padding: 3.5px 8px;
    border-radius: 7px;
    background: rgba(15, 23, 42, 0.72);
    border: 1px solid rgba(255, 255, 255, 0.08);
    backdrop-filter: blur(6px);
    color: #CBD5E1;
    font-size: 10px;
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
    background: rgba(19, 23, 34, 0.86);
    border: 1px solid rgba(243, 201, 120, 0.35);
    color: #F3C978;
    font-size: 10px;
    font-weight: 700;
    cursor: pointer;
    letter-spacing: 0.2px;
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
  var bbUpperSeries = null;
  var bbLowerSeries = null;
  var activePriceLines = [];
  var activeBrackets = [];
  var activeZones = [];
  var activeSetupBox = null;
  var currentBars = [];
  var currentTf = '15m';
  var currentTheme = 'dark';
  var rafPending = false;
  var lastRefSig = '';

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

  function applyChartTheme(theme) {
    currentTheme = theme === 'light' ? 'light' : 'dark';
    var isLight = currentTheme === 'light';
    var wrap = document.getElementById('chart-wrap');
    var hud = document.getElementById('ohlc-hud');
    var btn = document.getElementById('reset-btn');
    if (wrap) wrap.style.background = isLight ? '#FFFFFF' : '#131722';
    document.body.style.background = isLight ? '#FFFFFF' : '#131722';

    if (hud) {
      hud.style.background = isLight ? 'rgba(255, 255, 255, 0.88)' : 'rgba(15, 23, 42, 0.74)';
      hud.style.borderColor = isLight ? 'rgba(15, 23, 42, 0.12)' : 'rgba(255, 255, 255, 0.08)';
      hud.style.color = isLight ? '#334155' : '#CBD5E1';
    }
    if (btn) {
      btn.style.background = isLight ? 'rgba(241, 245, 249, 0.94)' : 'rgba(19, 23, 34, 0.86)';
      btn.style.borderColor = isLight ? 'rgba(37, 99, 235, 0.35)' : 'rgba(243, 201, 120, 0.35)';
      btn.style.color = isLight ? '#1D4ED8' : '#F3C978';
    }
    if (!chart || !candleSeries) return;

    chart.applyOptions({
      layout: {
        background: { type: 'solid', color: isLight ? '#FFFFFF' : '#131722' },
        textColor: isLight ? '#475569' : '#94A3B8',
      },
      grid: {
        vertLines: { color: isLight ? 'rgba(15, 23, 42, 0.03)' : 'rgba(255, 255, 255, 0.03)' },
        horzLines: { color: isLight ? 'rgba(15, 23, 42, 0.035)' : 'rgba(255, 255, 255, 0.04)' },
      },
      crosshair: {
        vertLine: {
          color: isLight ? 'rgba(37, 99, 235, 0.45)' : 'rgba(243, 201, 120, 0.45)',
          labelBackgroundColor: '#1E293B',
        },
        horzLine: {
          color: isLight ? 'rgba(37, 99, 235, 0.45)' : 'rgba(243, 201, 120, 0.45)',
          labelBackgroundColor: '#1E293B',
        },
      },
      rightPriceScale: {
        borderColor: isLight ? 'rgba(15, 23, 42, 0.12)' : 'rgba(255, 255, 255, 0.10)',
      },
      timeScale: {
        borderColor: isLight ? 'rgba(15, 23, 42, 0.12)' : 'rgba(255, 255, 255, 0.10)',
      },
    });

    if (isLight) {
      candleSeries.applyOptions({
        upColor: '#2563EB',
        downColor: '#CBD5E1',
        borderVisible: true,
        borderUpColor: '#1E3A8A',
        borderDownColor: '#475569',
        wickUpColor: '#1E3A8A',
        wickDownColor: '#475569',
      });
    } else {
      candleSeries.applyOptions({
        upColor: '#22C55E',
        downColor: '#EF4444',
        borderVisible: false,
        wickUpColor: '#22C55E',
        wickDownColor: '#EF4444',
      });
    }
  }

  function updateHud(bar) {
    var hud = document.getElementById('ohlc-hud');
    if (!hud) return;
    if (!bar) {
      if (currentBars.length === 0) return;
      bar = currentBars[currentBars.length - 1];
    }
    var isLight = currentTheme === 'light';
    var diff = bar.close - bar.open;
    var upCol = isLight ? '#2563EB' : '#22C55E';
    var dnCol = isLight ? '#475569' : '#EF4444';
    var closeCol = diff >= 0 ? upCol : dnCol;
    var valCol = isLight ? '#0F172A' : '#F8FAFC';
    var symCol = isLight ? '#1D4ED8' : '#F3C978';
    var metaCol = isLight ? '#64748B' : '#94A3B8';
    hud.innerHTML =
      '<span style="color:' + symCol + ';font-weight:800;">XAUUSD</span> ' +
      '<span style="color:' + metaCol + ';">' + formatWibTime(bar.time) + '</span> ' +
      'O:<span style="color:' + valCol + ';">' + bar.open.toFixed(2) + '</span> ' +
      'H:<span style="color:' + valCol + ';">' + bar.high.toFixed(2) + '</span> ' +
      'L:<span style="color:' + valCol + ';">' + bar.low.toFixed(2) + '</span> ' +
      'C:<span style="color:' + closeCol + ';font-weight:800;">' + bar.close.toFixed(2) + '</span>';
  }

  function resetView() {
    if (!chart || currentBars.length === 0) return;
    try {
      chart.priceScale('right').applyOptions({ autoScale: true });
      if (currentBars.length > 62) {
        chart.timeScale().setVisibleLogicalRange({
          from: currentBars.length - 62,
          to: currentBars.length + 9
        });
      } else {
        chart.timeScale().setVisibleLogicalRange({
          from: 0,
          to: currentBars.length + 9
        });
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

  function findBarIndex(wibTime) {
    var n = currentBars.length;
    if (n === 0) return 0;
    if (wibTime <= currentBars[0].time) return 0;
    if (wibTime >= currentBars[n - 1].time) return n - 1;
    var lo = 0, hi = n - 1;
    while (lo <= hi) {
      var mid = (lo + hi) >> 1;
      var mt = currentBars[mid].time;
      if (mt === wibTime) return mid;
      if (mt < wibTime) lo = mid + 1;
      else hi = mid - 1;
    }
    if (lo >= n) return n - 1;
    var prev = Math.max(0, lo - 1);
    return (Math.abs(currentBars[lo].time - wibTime) < Math.abs(currentBars[prev].time - wibTime)) ? lo : prev;
  }

  function xForBarIndex(idx) {
    if (!chart) return null;
    try {
      var x = chart.timeScale().logicalToCoordinate(idx);
      return (x !== null && isFinite(x)) ? x : null;
    } catch (_) {
      return null;
    }
  }

  function resolveZoneColors(kind, isLight) {
    switch (kind) {
      case 'OB_BULL':
        return isLight
          ? { fill: 'rgba(59, 130, 246, 0.22)', border: 'rgba(37, 99, 235, 0.45)', text: '#0F172A' }
          : { fill: 'rgba(59, 130, 246, 0.22)', border: 'rgba(96, 165, 250, 0.60)', text: '#DBEAFE' };
      case 'OB_BEAR':
        return isLight
          ? { fill: 'rgba(244, 63, 94, 0.16)', border: 'rgba(225, 29, 72, 0.45)', text: '#881337' }
          : { fill: 'rgba(244, 63, 94, 0.18)', border: 'rgba(251, 113, 133, 0.65)', text: '#FFE4E6' };
      case 'FVG_BULL':
        return isLight
          ? { fill: 'rgba(14, 165, 233, 0.12)', border: 'rgba(2, 132, 199, 0.55)', text: '#0369A1' }
          : { fill: 'rgba(34, 211, 238, 0.13)', border: 'rgba(34, 211, 238, 0.72)', text: '#A5F3FC' };
      case 'FVG_BEAR':
        return isLight
          ? { fill: 'rgba(192, 38, 211, 0.10)', border: 'rgba(192, 38, 211, 0.50)', text: '#86198F' }
          : { fill: 'rgba(232, 121, 249, 0.13)', border: 'rgba(232, 121, 249, 0.72)', text: '#F5D0FE' };
      case 'SNR_DEMAND':
        return isLight
          ? { fill: 'rgba(16, 185, 129, 0.12)', border: 'rgba(5, 150, 105, 0.50)', text: '#065F46' }
          : { fill: 'rgba(56, 189, 248, 0.12)', border: 'rgba(56, 189, 248, 0.58)', text: '#BAE6FD' };
      case 'SNR_SUPPLY':
        return isLight
          ? { fill: 'rgba(249, 115, 22, 0.12)', border: 'rgba(234, 88, 12, 0.50)', text: '#9A3412' }
          : { fill: 'rgba(251, 146, 60, 0.12)', border: 'rgba(251, 146, 60, 0.58)', text: '#FED7AA' };
      case 'OTE':
      default:
        return isLight
          ? { fill: 'rgba(245, 158, 11, 0.10)', border: 'rgba(217, 119, 6, 0.50)', text: '#92400E' }
          : { fill: 'rgba(243, 201, 120, 0.11)', border: 'rgba(243, 201, 120, 0.58)', text: '#FDE68A' };
    }
  }

  function boxesOverlap(a, b) {
    return !(a.x2 < b.x1 || a.x1 > b.x2 || a.y2 < b.y1 || a.y1 > b.y2);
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

    if (currentBars.length === 0) return;

    var isLight = currentTheme === 'light';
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

    // LAYER 1: Time-Anchored Rectangular Zones
    var xEndDefault = xForBarIndex(currentBars.length + 2);
    if (xEndDefault === null) xEndDefault = plotW;
    xEndDefault = Math.min(plotW, xEndDefault);

    for (var i = 0; i < activeZones.length; i++) {
      var z = activeZones[i];
      var yHigh = candleSeries.priceToCoordinate(z.high);
      var yLow = candleSeries.priceToCoordinate(z.low);
      if (yHigh === null || yLow === null || !isFinite(yHigh) || !isFinite(yLow)) continue;
      if ((yHigh < -12 && yLow < -12) || (yHigh > plotH + 12 && yLow > plotH + 12)) continue;

      var rawTop = Math.min(yHigh, yLow);
      var rawBot = Math.max(yHigh, yLow);
      if (rawBot - rawTop < 10) {
        var midY = (rawTop + rawBot) * 0.5;
        rawTop = midY - 5;
        rawBot = midY + 5;
      }

      var top = Math.max(-1, Math.min(plotH + 1, rawTop));
      var bot = Math.max(-1, Math.min(plotH + 1, rawBot));
      var boxH = Math.max(4, bot - top);

      var startIdx = findBarIndex(z.startTime || currentBars[0].time);
      var xStartRaw = xForBarIndex(startIdx);
      if (xStartRaw === null) {
        xStartRaw = z.startTime < currentBars[0].time ? 0 : plotW * 0.35;
      }
      var x0 = Math.max(-2, Math.min(plotW - 24, xStartRaw));
      var x1 = Math.max(x0 + 36, xEndDefault);
      var boxW = Math.max(12, x1 - x0);

      var pal = resolveZoneColors(z.kind, isLight);
      ctx.fillStyle = pal.fill;
      ctx.fillRect(x0, top, boxW, boxH);

      if (z.dashed) {
        ctx.save();
        ctx.strokeStyle = pal.border;
        ctx.lineWidth = 0.9;
        ctx.setLineDash([4, 3]);
        ctx.beginPath();
        ctx.moveTo(x0, top + 0.5);
        ctx.lineTo(x1, top + 0.5);
        ctx.moveTo(x0, bot - 0.5);
        ctx.lineTo(x1, bot - 0.5);
        ctx.stroke();
        ctx.restore();
      } else if (z.kind !== 'OB_BULL' && z.kind !== 'OB_BEAR') {
        ctx.strokeStyle = pal.border;
        ctx.lineWidth = 0.8;
        ctx.beginPath();
        ctx.moveTo(x0, top + 0.5);
        ctx.lineTo(x1, top + 0.5);
        ctx.moveTo(x0, bot - 0.5);
        ctx.lineTo(x1, bot - 0.5);
        ctx.stroke();
      }

      var zText = String(z.label || '');
      if (zText.length > 0 && boxW >= 42 && boxH >= 10) {
        ctx.save();
        ctx.font = 'italic 700 9.5px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
        ctx.fillStyle = pal.text;
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        var cx = Math.min(plotW - 24, Math.max(24, (x0 + x1) * 0.5));
        var cy = (top + bot) * 0.5;
        ctx.fillText(zText, cx, cy, Math.max(20, boxW - 10));
        ctx.restore();
      }
    }

    // LAYER 2: TradingView Long / Short Position Tool
    if (activeSetupBox) {
      var sb = activeSetupBox;
      var yEnt = candleSeries.priceToCoordinate(sb.entry);
      var ySl = sb.sl > 0 ? candleSeries.priceToCoordinate(sb.sl) : null;
      var yTp1 = sb.tp1 > 0 ? candleSeries.priceToCoordinate(sb.tp1) : null;
      var yTp2 = sb.tp2 > 0 ? candleSeries.priceToCoordinate(sb.tp2) : null;

      if (yEnt !== null && isFinite(yEnt)) {
        var bx0 = xForBarIndex(Math.max(0, currentBars.length - 5));
        var bx1 = xForBarIndex(currentBars.length + 7);
        if (bx0 === null) bx0 = plotW * 0.62;
        if (bx1 === null) bx1 = plotW;
        bx1 = Math.min(plotW, bx1);
        if (bx1 - bx0 < 54) bx0 = Math.max(8, bx1 - 54);
        var bw = Math.max(28, bx1 - bx0);

        if (yTp2 !== null && isFinite(yTp2)) {
          var rwTop = Math.min(yEnt, yTp2);
          var rwBot = Math.max(yEnt, yTp2);
          ctx.fillStyle = isLight ? 'rgba(34, 211, 238, 0.25)' : 'rgba(34, 211, 238, 0.18)';
          ctx.fillRect(bx0, rwTop, bw, Math.max(3, rwBot - rwTop));

          if (yTp1 !== null && isFinite(yTp1) && Math.abs(yTp1 - yEnt) > 4) {
            var tp1Top = Math.min(yEnt, yTp1);
            var tp1Bot = Math.max(yEnt, yTp1);
            ctx.fillStyle = isLight ? 'rgba(6, 182, 212, 0.16)' : 'rgba(6, 182, 212, 0.15)';
            ctx.fillRect(bx0 + 6, tp1Top, Math.max(12, bw - 6), Math.max(2, tp1Bot - tp1Top));
          }

          ctx.save();
          ctx.strokeStyle = isLight ? 'rgba(14, 116, 144, 0.65)' : 'rgba(103, 232, 249, 0.70)';
          ctx.lineWidth = 1.0;
          ctx.setLineDash([3, 3]);
          ctx.beginPath();
          ctx.moveTo(bx0, yEnt);
          ctx.lineTo(bx1, yTp2);
          ctx.stroke();
          ctx.restore();
        }

        if (ySl !== null && isFinite(ySl)) {
          var rkTop = Math.min(yEnt, ySl);
          var rkBot = Math.max(yEnt, ySl);
          ctx.fillStyle = isLight ? 'rgba(148, 163, 184, 0.34)' : 'rgba(244, 63, 94, 0.20)';
          ctx.fillRect(bx0, rkTop, bw, Math.max(3, rkBot - rkTop));
        }

        ctx.strokeStyle = isLight ? 'rgba(51, 65, 85, 0.55)' : 'rgba(243, 201, 120, 0.70)';
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(bx0, yEnt);
        ctx.lineTo(bx1, yEnt);
        ctx.stroke();
      }
    }

    // LAYER 3: Clean Time-Anchored SMC & Liquidity Brackets
    var usedTextBoxes = [];
    var lineColor = isLight ? '#334155' : 'rgba(203, 213, 225, 0.80)';
    var textColor = isLight ? '#0F172A' : '#F1F5F9';
    var haloColor = isLight ? 'rgba(255, 255, 255, 0.92)' : 'rgba(19, 23, 34, 0.90)';

    for (var j = 0; j < activeBrackets.length; j++) {
      var b = activeBrackets[j];
      var yBr = candleSeries.priceToCoordinate(b.price);
      if (yBr === null || !isFinite(yBr)) continue;
      if (yBr < 12 || yBr > plotH - 12) continue;

      var idx1 = findBarIndex(b.fromTime);
      var idx2 = b.extendRight ? (currentBars.length + 2) : findBarIndex(b.toTime);
      if (idx2 <= idx1) idx2 = idx1 + 2;

      var xb1 = xForBarIndex(idx1);
      var xb2 = xForBarIndex(idx2);
      if (xb1 === null && xb2 === null) continue;
      if (xb1 === null) xb1 = 0;
      if (xb2 === null) xb2 = plotW;

      var leftX = Math.max(0, Math.min(xb1, xb2));
      var rightX = Math.min(plotW, Math.max(xb1, xb2));
      if (rightX - leftX < 18) continue;

      var tickDir = (b.side === 'below') ? -5 : 5;

      ctx.save();
      ctx.strokeStyle = lineColor;
      ctx.lineWidth = 1.1;
      ctx.beginPath();
      ctx.moveTo(leftX, yBr);
      ctx.lineTo(rightX, yBr);
      ctx.moveTo(leftX, yBr);
      ctx.lineTo(leftX, yBr + tickDir);
      if (!b.extendRight) {
        ctx.moveTo(rightX, yBr);
        ctx.lineTo(rightX, yBr + tickDir);
      }
      ctx.stroke();

      var bLabel = String(b.label || '');
      ctx.font = 'italic 700 10px -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
      var tw = ctx.measureText(bLabel).width;
      var cxMid = Math.max(tw * 0.5 + 4, Math.min(plotW - tw * 0.5 - 4, (leftX + rightX) * 0.5));
      var ty = (b.side === 'below') ? (yBr + 9) : (yBr - 8);
      ty = Math.max(10, Math.min(plotH - 8, ty));

      var tbox = {
        x1: cxMid - tw * 0.5 - 3,
        x2: cxMid + tw * 0.5 + 3,
        y1: ty - 6,
        y2: ty + 6,
      };
      var collides = false;
      for (var c = 0; c < usedTextBoxes.length; c++) {
        if (boxesOverlap(tbox, usedTextBoxes[c])) {
          collides = true;
          break;
        }
      }
      if (!collides) {
        usedTextBoxes.push(tbox);
        ctx.textAlign = 'center';
        ctx.textBaseline = 'middle';
        ctx.lineJoin = 'round';
        ctx.lineWidth = 3.2;
        ctx.strokeStyle = haloColor;
        ctx.strokeText(bLabel, cxMid, ty);
        ctx.fillStyle = textColor;
        ctx.fillText(bLabel, cxMid, ty);
      }
      ctx.restore();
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
        var opts = {
          price: l.price,
          color: l.color || '#F3C978',
          lineWidth: l.lineWidth || 1,
          lineStyle: typeof l.lineStyle === 'number' ? l.lineStyle : 2,
          lineVisible: l.lineVisible !== false,
          axisLabelVisible: true,
          title: l.title || '',
        };
        if (l.axisLabelColor) opts.axisLabelColor = l.axisLabelColor;
        if (l.axisLabelTextColor) opts.axisLabelTextColor = l.axisLabelTextColor;
        var pl = candleSeries.createPriceLine(opts);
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
      activeBrackets = Array.isArray(payload.brackets) ? payload.brackets : [];
      activeZones = Array.isArray(payload.zones) ? payload.zones : [];
      activeSetupBox = payload.setupBox || null;

      applyChartTheme(payload.theme || 'dark');

      candleSeries.setData(currentBars);
      if (ema9Series) ema9Series.setData(Array.isArray(payload.ema9) ? payload.ema9 : []);
      if (ema21Series) ema21Series.setData(Array.isArray(payload.ema21) ? payload.ema21 : []);
      if (bbUpperSeries) bbUpperSeries.setData(Array.isArray(payload.bbUpper) ? payload.bbUpper : []);
      if (bbLowerSeries) bbLowerSeries.setData(Array.isArray(payload.bbLower) ? payload.bbLower : []);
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
        vertLines: { color: 'rgba(255, 255, 255, 0.03)' },
        horzLines: { color: 'rgba(255, 255, 255, 0.04)' },
      },
      crosshair: {
        mode: LightweightCharts.CrosshairMode.Normal,
      },
      rightPriceScale: {
        borderColor: 'rgba(255, 255, 255, 0.10)',
        scaleMargins: { top: 0.12, bottom: 0.12 },
      },
      timeScale: {
        borderColor: 'rgba(255, 255, 255, 0.10)',
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 9,
        barSpacing: 7.5,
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

    bbUpperSeries = chart.addLineSeries({
      color: 'rgba(56, 189, 248, 0.55)',
      lineWidth: 1,
      lineStyle: 2,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerVisible: false,
    });

    bbLowerSeries = chart.addLineSeries({
      color: 'rgba(56, 189, 248, 0.55)',
      lineWidth: 1,
      lineStyle: 2,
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

    setInterval(function() {
      if (!candleSeries || currentBars.length === 0) return;
      var refPrice = activeZones.length > 0 ? activeZones[0].high : (activeBrackets.length > 0 ? activeBrackets[0].price : currentBars[0].close);
      var yA = candleSeries.priceToCoordinate(refPrice);
      var xEnd = xForBarIndex(currentBars.length - 1);
      var sig = String(yA) + '|' + String(xEnd);
      if (sig !== lastRefSig) {
        lastRefSig = sig;
        scheduleOverlayDraw();
      }
    }, 180);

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
