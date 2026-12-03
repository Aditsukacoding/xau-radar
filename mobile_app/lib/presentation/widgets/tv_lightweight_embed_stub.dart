import 'package:flutter/material.dart';
import '../../data/models/price_candle_model.dart';
import '../../data/models/technical_indicators_model.dart';
import '../../data/models/trade_setup_model.dart';
import 'candlestick_chart_widget.dart';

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
  return CandlestickChartWidget(
    candles: candles,
    indicators: indicators,
    supportLevels: indicators?.supportLevels ?? const [],
    resistanceLevels: indicators?.resistanceLevels ?? const [],
    activeTimeframe: timeframe,
    onTimeframeChanged: onTimeframeChanged,
    tradeSetup: tradeSetup,
    feedSource: 'FOREX.com • Spot',
  );
}
