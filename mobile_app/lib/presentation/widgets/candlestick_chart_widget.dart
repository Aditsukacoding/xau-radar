import 'dart:math';
import 'dart:ui' as ui;
import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:flutter/material.dart';
import '../../core/constants/app_colors.dart';
import '../../core/utils/wib_date_time.dart';
import '../../data/models/price_candle_model.dart';
import '../../data/models/technical_indicators_model.dart';
import '../../data/models/trade_setup_model.dart';
import 'ios_glass_card.dart';
import 'ios_segmented_control.dart';

class CandlestickChartWidget extends StatefulWidget {
  final List<PriceCandleModel> candles;
  final TechnicalIndicatorsModel? indicators;
  final List<double> supportLevels;
  final List<double> resistanceLevels;
  final String activeTimeframe;
  final Function(String) onTimeframeChanged;
  final TradeSetupModel? tradeSetup;

  // Optional legacy fields retained for runtime compatibility
  final double? resistanceZoneHigh;
  final double? resistanceZoneLow;
  final double? targetZoneHigh;
  final double? targetZoneLow;
  final double? tp1;
  final double? tp2;
  final double? majorSupport;
  final double? sellPrice;
  final double? buyPrice;
  final int spread;
  final double? high24h;
  final double? low24h;
  final double? changePct24h;
  final String feedSource;

  const CandlestickChartWidget({
    super.key,
    required this.candles,
    this.indicators,
    this.supportLevels = const [],
    this.resistanceLevels = const [],
    required this.activeTimeframe,
    required this.onTimeframeChanged,
    this.tradeSetup,
    this.resistanceZoneHigh,
    this.resistanceZoneLow,
    this.targetZoneHigh,
    this.targetZoneLow,
    this.tp1,
    this.tp2,
    this.majorSupport,
    this.sellPrice,
    this.buyPrice,
    this.spread = 69,
    this.high24h,
    this.low24h,
    this.changePct24h,
    this.feedSource = 'FOREX.com • Spot',
  });

  @override
  State<CandlestickChartWidget> createState() => _CandlestickChartWidgetState();
}

class _CandlestickChartWidgetState extends State<CandlestickChartWidget> {
  int? _selectedIndex;
  Color _priceFlashColor = Colors.transparent;

  bool _showSetupOverlay = true;
  bool _showSmcObFvg = true;
  bool _showSnrFlip = true;
  bool _showOteLiq = true;
  bool _showEmaVwap = true;

  @override
  void didUpdateWidget(covariant CandlestickChartWidget oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.candles.isNotEmpty && oldWidget.candles.isNotEmpty) {
      final oldClose = oldWidget.candles.last.close;
      final newClose = widget.candles.last.close;
      if (newClose != oldClose) {
        setState(() {
          _priceFlashColor = newClose > oldClose
              ? AppColors.bullish.withValues(alpha: 0.3)
              : AppColors.bearish.withValues(alpha: 0.3);
        });
        Future.delayed(const Duration(milliseconds: 400), () {
          if (mounted) {
            setState(() {
              _priceFlashColor = Colors.transparent;
            });
          }
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    if (widget.candles.isEmpty) {
      return Container(
        height: 360,
        alignment: Alignment.center,
        child: const Text('Memuat grafik & zona institusional...', style: TextStyle(color: AppColors.textMuted)),
      );
    }

    final selectedCandle = _selectedIndex != null && _selectedIndex! < widget.candles.length
        ? widget.candles[_selectedIndex!]
        : widget.candles.last;

    final double candleDiff = selectedCandle.close - selectedCandle.open;
    final double candleDiffPct = selectedCandle.open != 0 ? (candleDiff / selectedCandle.open) * 100 : 0.0;
    final ind = widget.indicators;

    return IosGlassCard(
      padding: EdgeInsets.zero,
      borderRadius: 22,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // 1. Header: Asset Title & Timeframe Selector
          Padding(
            padding: const EdgeInsets.fromLTRB(14, 14, 14, 8),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    const Flexible(
                      child: Text(
                        'XAU/USD Spot + Zona Teknikal',
                        style: TextStyle(
                          color: AppColors.textPrimary,
                          fontSize: 13.5,
                          fontWeight: FontWeight.w800,
                          letterSpacing: -0.2,
                        ),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                    const SizedBox(width: 8),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                      decoration: BoxDecoration(
                        color: const Color(0x2010B981),
                        borderRadius: BorderRadius.circular(5),
                        border: Border.all(color: const Color(0x6010B981), width: 0.8),
                      ),
                      child: Text(
                        widget.feedSource,
                        style: const TextStyle(
                          color: Color(0xFF10B981),
                          fontSize: 9.5,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: IosSegmentedControl<String>(
                    items: const {
                      '5m': '5M',
                      '15m': '15M',
                      '30m': '30M',
                      '1h': '1H',
                      '4h': '4H',
                      '1d': '1D',
                    },
                    selectedValue: widget.activeTimeframe.toLowerCase(),
                    onValueChanged: widget.onTimeframeChanged,
                  ),
                ),
              ],
            ),
          ),

          // 2. Price Bar & 24h Range
          Padding(
            padding: const EdgeInsets.fromLTRB(14, 0, 14, 8),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    AnimatedContainer(
                      duration: const Duration(milliseconds: 250),
                      padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 1),
                      decoration: BoxDecoration(
                        color: _priceFlashColor,
                        borderRadius: BorderRadius.circular(6),
                      ),
                      child: Text(
                        '\$${selectedCandle.close.toStringAsFixed(2)}',
                        style: TextStyle(
                          color: selectedCandle.isBullish ? AppColors.bullish : AppColors.bearish,
                          fontSize: 23,
                          fontWeight: FontWeight.w800,
                          letterSpacing: -0.5,
                          fontFamily: 'DMSans',
                        ),
                      ),
                    ),
                    const SizedBox(height: 2),
                    Row(
                      children: [
                        Text(
                          selectedCandle.timestamp.formatWibFull(),
                          style: const TextStyle(color: AppColors.textMuted, fontSize: 10.5),
                        ),
                        const SizedBox(width: 8),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 1.5),
                          decoration: BoxDecoration(
                            color: AppColors.bullish.withValues(alpha: 0.14),
                            borderRadius: BorderRadius.circular(4),
                            border: Border.all(color: AppColors.bullish.withValues(alpha: 0.45), width: 0.8),
                          ),
                          child: const Text(
                            'SPOT SYNCED',
                            style: TextStyle(
                              color: AppColors.bullish,
                              fontSize: 8.5,
                              fontWeight: FontWeight.w800,
                              letterSpacing: 0.4,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
                if (widget.tradeSetup != null && widget.tradeSetup!.entryPrice > 0)
                  Row(
                    children: [
                      _buildMiniLevelBadge('SL', widget.tradeSetup!.stopLoss, AppColors.bearish),
                      const SizedBox(width: 4),
                      _buildMiniLevelBadge('TP1', widget.tradeSetup!.takeProfit1, AppColors.bullish),
                    ],
                  ),
              ],
            ),
          ),

          // 3. OHLC Telemetry Strip
          Container(
            margin: const EdgeInsets.symmetric(horizontal: 14, vertical: 2),
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
            decoration: BoxDecoration(
              color: const Color(0x351F2636),
              borderRadius: BorderRadius.circular(10),
            ),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                _buildOhlcTag('O', selectedCandle.open),
                _buildOhlcTag('H', selectedCandle.high),
                _buildOhlcTag('L', selectedCandle.low),
                _buildOhlcTag('C', selectedCandle.close),
                Text(
                  '${candleDiff >= 0 ? '+' : ''}${candleDiff.toStringAsFixed(2)} (${candleDiffPct >= 0 ? '+' : ''}${candleDiffPct.toStringAsFixed(2)}%)',
                  style: TextStyle(
                    color: candleDiff >= 0 ? AppColors.bullish : AppColors.bearish,
                    fontSize: 10,
                    fontWeight: FontWeight.w700,
                    fontFamily: 'DMSans',
                  ),
                ),
              ],
            ),
          ),

          // 3.5 Interactive Technical Layer Toggle Chips
          Padding(
            padding: const EdgeInsets.fromLTRB(14, 6, 14, 6),
            child: SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: Row(
                children: [
                  _buildLayerChip(
                    label: 'OB / FVG',
                    active: _showSmcObFvg,
                    color: const Color(0xFF10B981),
                    onTap: () => setState(() => _showSmcObFvg = !_showSmcObFvg),
                  ),
                  const SizedBox(width: 6),
                  _buildLayerChip(
                    label: 'SNR / Flip',
                    active: _showSnrFlip,
                    color: AppColors.cyan,
                    onTap: () => setState(() => _showSnrFlip = !_showSnrFlip),
                  ),
                  const SizedBox(width: 6),
                  _buildLayerChip(
                    label: 'OTE / Liq',
                    active: _showOteLiq,
                    color: AppColors.gold,
                    onTap: () => setState(() => _showOteLiq = !_showOteLiq),
                  ),
                  const SizedBox(width: 6),
                  _buildLayerChip(
                    label: 'EMA / VWAP',
                    active: _showEmaVwap,
                    color: AppColors.purple,
                    onTap: () => setState(() => _showEmaVwap = !_showEmaVwap),
                  ),
                  if (widget.tradeSetup != null && widget.tradeSetup!.entryPrice > 0) ...[
                    const SizedBox(width: 6),
                    _buildLayerChip(
                      label: 'Setup ${widget.tradeSetup!.action}',
                      active: _showSetupOverlay,
                      color: widget.tradeSetup!.action == 'BUY' ? AppColors.bullish : AppColors.bearish,
                      onTap: () => setState(() => _showSetupOverlay = !_showSetupOverlay),
                    ),
                  ],
                ],
              ),
            ),
          ),
          const Divider(height: 1, color: AppColors.borderSubtle),

          // 4. Candlestick + Multi-Methodology Visual Zone Canvas
          SizedBox(
            height: 360,
            child: GestureDetector(
              onHorizontalDragUpdate: (details) => _handleTouch(details.localPosition),
              onTapDown: (details) => _handleTouch(details.localPosition),
              child: CustomPaint(
                painter: _PureCandlePainter(
                  candles: widget.candles,
                  indicators: ind,
                  supportLevels: widget.supportLevels,
                  resistanceLevels: widget.resistanceLevels,
                  selectedIndex: _selectedIndex,
                  tradeSetup: widget.tradeSetup,
                  showSetupOverlay: _showSetupOverlay,
                  showSmcObFvg: _showSmcObFvg,
                  showSnrFlip: _showSnrFlip,
                  showOteLiq: _showOteLiq,
                  showEmaVwap: _showEmaVwap,
                ),
                size: const Size(double.infinity, 360),
              ),
            ),
          ),
          const Divider(height: 1, color: AppColors.borderSubtle),

          // 5. Institutional Telemetry Strip (SMC, MMXM, Range, MACD, VWAP, Sweep)
          if (ind != null)
            Padding(
              padding: const EdgeInsets.fromLTRB(12, 8, 12, 4),
              child: Wrap(
                spacing: 6,
                runSpacing: 6,
                children: [
                  _buildMetricPill(
                    'SMC: ${ind.smcEvent}',
                    ind.smcBias == 'BULLISH'
                        ? AppColors.bullish
                        : (ind.smcBias == 'BEARISH' ? AppColors.bearish : AppColors.gold),
                  ),
                  _buildMetricPill(
                    'MMXM: ${ind.mmxmModel}',
                    ind.mmxmBias == 'BULLISH'
                        ? AppColors.bullish
                        : (ind.mmxmBias == 'BEARISH' ? AppColors.bearish : AppColors.cyan),
                  ),
                  _buildMetricPill(
                    '${ind.rangeZone} ${ind.rangePct.toStringAsFixed(0)}%',
                    ind.rangeZone == 'DISCOUNT'
                        ? AppColors.bullish
                        : (ind.rangeZone == 'PREMIUM' ? AppColors.bearish : AppColors.gold),
                  ),
                  _buildMetricPill(
                    'MACD: ${ind.macdBias}',
                    ind.macdBias == 'BULLISH'
                        ? AppColors.bullish
                        : (ind.macdBias == 'BEARISH' ? AppColors.bearish : AppColors.textMuted),
                  ),
                  if (ind.vwap != null)
                    _buildMetricPill(
                      'VWAP: \$${ind.vwap!.toStringAsFixed(1)} (${ind.priceVsVwap})',
                      AppColors.purple,
                    ),
                  if (ind.sweepSignal != 'NONE')
                    _buildMetricPill('SWEEP: ${ind.sweepSignal}', AppColors.gold),
                  if (ind.rsiDivergence != 'NONE')
                    _buildMetricPill(ind.rsiDivergence, AppColors.cyan),
                ],
              ),
            ),

          // 6. Clean Legend Footer
          Padding(
            padding: const EdgeInsets.fromLTRB(14, 6, 14, 12),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Expanded(
                  child: Wrap(
                    spacing: 10,
                    runSpacing: 4,
                    children: [
                      _buildLegendItem('EMA 9', AppColors.maSlow),
                      _buildLegendItem('EMA 21', AppColors.maFast),
                      _buildLegendItem('VWAP', AppColors.purple),
                      _buildLegendItem('OB', AppColors.bullish),
                      _buildLegendItem('FVG', AppColors.cyan),
                      _buildLegendItem('OTE', AppColors.gold),
                    ],
                  ),
                ),
                const SizedBox(width: 6),
                const Text(
                  'Tap candle',
                  style: TextStyle(color: AppColors.textTertiary, fontSize: 9.5, fontStyle: FontStyle.italic),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildLayerChip({
    required String label,
    required bool active,
    required Color color,
    required VoidCallback onTap,
  }) {
    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 140),
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
        decoration: BoxDecoration(
          color: active ? color.withValues(alpha: 0.16) : const Color(0x281F2636),
          borderRadius: BorderRadius.circular(8),
          border: Border.all(
            color: active ? color.withValues(alpha: 0.55) : AppColors.borderSubtle,
            width: 0.85,
          ),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              active ? LucideIcons.eye : LucideIcons.eyeOff,
              size: 11,
              color: active ? color : AppColors.textTertiary,
            ),
            const SizedBox(width: 4),
            Text(
              label,
              style: TextStyle(
                color: active ? color : AppColors.textTertiary,
                fontSize: 10,
                fontWeight: FontWeight.w700,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildMetricPill(String text, Color color) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(7),
        border: Border.all(color: color.withValues(alpha: 0.35), width: 0.7),
      ),
      child: Text(
        text,
        style: TextStyle(
          color: color,
          fontSize: 9.5,
          fontWeight: FontWeight.w700,
          fontFamily: 'DMSans',
        ),
      ),
    );
  }

  Widget _buildOhlcTag(String label, double val) {
    return Row(
      children: [
        Text(
          '$label ',
          style: const TextStyle(color: AppColors.textMuted, fontSize: 10, fontWeight: FontWeight.w600),
        ),
        Text(
          val.toStringAsFixed(2),
          style: const TextStyle(
            color: AppColors.textPrimary,
            fontSize: 10,
            fontWeight: FontWeight.w600,
            fontFamily: 'DMSans',
          ),
        ),
      ],
    );
  }

  void _handleTouch(Offset localPos) {
    if (widget.candles.isEmpty) return;
    final chartWidth = (context.size?.width ?? 320) - 68.0;
    if (chartWidth <= 0) return;
    final candleWidth = chartWidth / widget.candles.length;
    final index = (localPos.dx / candleWidth).clamp(0, widget.candles.length - 1).toInt();
    setState(() {
      _selectedIndex = index;
    });
  }

  Widget _buildLegendItem(String label, Color color) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 9,
          height: 3,
          decoration: BoxDecoration(
            color: color,
            borderRadius: BorderRadius.circular(2),
          ),
        ),
        const SizedBox(width: 4),
        Text(
          label,
          style: const TextStyle(color: AppColors.textMuted, fontSize: 9.5, fontWeight: FontWeight.w600),
        ),
      ],
    );
  }

  Widget _buildMiniLevelBadge(String label, double val, Color color) {
    if (val <= 0) return const SizedBox.shrink();
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 2),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.15),
        borderRadius: BorderRadius.circular(6),
        border: Border.all(color: color.withValues(alpha: 0.35), width: 0.7),
      ),
      child: Text(
        '$label \$${val.toStringAsFixed(1)}',
        style: TextStyle(
          color: color,
          fontSize: 9,
          fontWeight: FontWeight.w800,
          fontFamily: 'DMSans',
        ),
      ),
    );
  }
}

class _PureCandlePainter extends CustomPainter {
  final List<PriceCandleModel> candles;
  final TechnicalIndicatorsModel? indicators;
  final List<double> supportLevels;
  final List<double> resistanceLevels;
  final int? selectedIndex;
  final TradeSetupModel? tradeSetup;
  final bool showSetupOverlay;
  final bool showSmcObFvg;
  final bool showSnrFlip;
  final bool showOteLiq;
  final bool showEmaVwap;

  _PureCandlePainter({
    required this.candles,
    this.indicators,
    this.supportLevels = const [],
    this.resistanceLevels = const [],
    this.selectedIndex,
    this.tradeSetup,
    this.showSetupOverlay = true,
    this.showSmcObFvg = true,
    this.showSnrFlip = true,
    this.showOteLiq = true,
    this.showEmaVwap = true,
  });

  @override
  void paint(Canvas canvas, Size size) {
    if (candles.isEmpty) return;

    const double paddingRight = 68.0;
    final double chartWidth = max(40.0, size.width - paddingRight);
    final double priceAreaHeight = size.height * 0.80;
    final double volumeAreaHeight = size.height * 0.14;

    // 1. Frame min/max around candle range + nearby setup/nearest zones (keeps candles tall!)
    double rawMin = candles.map((c) => c.low).reduce(min);
    double rawMax = candles.map((c) => c.high).reduce(max);
    double minPrice = rawMin;
    double maxPrice = rawMax;

    if (showSetupOverlay && tradeSetup != null && tradeSetup!.entryPrice > 0) {
      if ((tradeSetup!.entryPrice - rawMax).abs() <= 35.0 && (rawMin - tradeSetup!.entryPrice).abs() <= 35.0) {
        if (tradeSetup!.stopLoss > 0 && (tradeSetup!.stopLoss - rawMin).abs() <= 40.0) {
          minPrice = min(minPrice, tradeSetup!.stopLoss - 1.2);
          maxPrice = max(maxPrice, tradeSetup!.stopLoss + 1.2);
        }
        minPrice = min(minPrice, tradeSetup!.entryPrice - 1.2);
        maxPrice = max(maxPrice, tradeSetup!.entryPrice + 1.2);
        if (tradeSetup!.takeProfit1 > 0 && (tradeSetup!.takeProfit1 - rawMax).abs() <= 40.0) {
          minPrice = min(minPrice, tradeSetup!.takeProfit1 - 1.2);
          maxPrice = max(maxPrice, tradeSetup!.takeProfit1 + 1.2);
        }
      }
    }

    final double pricePadding = max(0.80, (maxPrice - minPrice) * 0.06);
    minPrice -= pricePadding;
    maxPrice += pricePadding;

    final double priceRange = (maxPrice - minPrice) == 0 ? 1.0 : (maxPrice - minPrice);
    final double candleStep = chartWidth / candles.length;
    final double candleWidth = max(2.2, candleStep * 0.70);

    // 2. Horizontal Grid & Price Y-Axis Labels
    final gridPaint = Paint()
      ..color = AppColors.borderSubtle.withValues(alpha: 0.6)
      ..strokeWidth = 0.6;
    const coordStyle = TextStyle(color: AppColors.textMuted, fontSize: 9.0, fontFamily: 'DMSans');

    const int gridLines = 5;
    for (int i = 0; i <= gridLines; i++) {
      final double y = priceAreaHeight * (i / gridLines);
      canvas.drawLine(Offset(0, y), Offset(chartWidth, y), gridPaint);
      final double p = maxPrice - (priceRange * (i / gridLines));
      final tp = TextPainter(
        text: TextSpan(text: p.toStringAsFixed(1), style: coordStyle),
        textDirection: ui.TextDirection.ltr,
      )..layout();
      tp.paint(canvas, Offset(chartWidth + 6, y - 5));
    }

    // 3. Draw Background Zones (Clip cleanly inside chartWidth x priceAreaHeight)
    canvas.save();
    canvas.clipRect(Rect.fromLTWH(0, 0, chartWidth, priceAreaHeight));

    final ind = indicators;
    if (ind != null) {
      // 3a. SNR / Flip Supply & Demand Zones
      if (showSnrFlip) {
        for (final z in ind.demandZones.take(2)) {
          _drawZoneBox(
            canvas,
            chartWidth,
            priceAreaHeight,
            minPrice,
            priceRange,
            low: z.low,
            high: z.high,
            fillColor: AppColors.bullish.withValues(alpha: 0.09),
            borderColor: AppColors.bullish.withValues(alpha: 0.35),
            label: z.zoneType.contains('FLIP')
                ? 'Flip RBS \$${z.price.toStringAsFixed(1)}'
                : 'Demand \$${z.price.toStringAsFixed(1)}',
            labelColor: AppColors.bullish,
            alignLeft: true,
          );
        }
        for (final z in ind.supplyZones.take(2)) {
          _drawZoneBox(
            canvas,
            chartWidth,
            priceAreaHeight,
            minPrice,
            priceRange,
            low: z.low,
            high: z.high,
            fillColor: AppColors.bearish.withValues(alpha: 0.09),
            borderColor: AppColors.bearish.withValues(alpha: 0.35),
            label: z.zoneType.contains('FLIP')
                ? 'Flip SBR \$${z.price.toStringAsFixed(1)}'
                : 'Supply \$${z.price.toStringAsFixed(1)}',
            labelColor: AppColors.bearish,
            alignLeft: true,
          );
        }
      }

      // 3b. Fibonacci OTE (0.618 - 0.786), Equilibrium 50%, BSL/SSL Pools, BOS/CHoCH Line
      if (showOteLiq) {
        final ote = ind.bullishOte;
        if (ote != null) {
          _drawZoneBox(
            canvas,
            chartWidth,
            priceAreaHeight,
            minPrice,
            priceRange,
            low: ote.low,
            high: ote.high,
            fillColor: AppColors.gold.withValues(alpha: 0.09),
            borderColor: AppColors.gold.withValues(alpha: 0.45),
            label: 'Bull OTE 0.618–0.786',
            labelColor: AppColors.gold,
            alignLeft: false,
            dashed: true,
          );
        }
        final sOte = ind.bearishOte;
        if (sOte != null) {
          _drawZoneBox(
            canvas,
            chartWidth,
            priceAreaHeight,
            minPrice,
            priceRange,
            low: sOte.low,
            high: sOte.high,
            fillColor: AppColors.gold.withValues(alpha: 0.09),
            borderColor: AppColors.gold.withValues(alpha: 0.45),
            label: 'Bear OTE 0.618–0.786',
            labelColor: AppColors.gold,
            alignLeft: false,
            dashed: true,
          );
        }

        // Liquidity BSL / SSL pools
        for (final bsl in ind.bslPools.take(2)) {
          _drawLabeledHorizLine(
            canvas,
            chartWidth,
            priceAreaHeight,
            minPrice,
            priceRange,
            price: bsl,
            label: 'BSL \$\$\$ ${bsl.toStringAsFixed(1)}',
            color: const Color(0xFFF59E0B),
            alignLeft: true,
          );
        }
        for (final ssl in ind.sslPools.take(2)) {
          _drawLabeledHorizLine(
            canvas,
            chartWidth,
            priceAreaHeight,
            minPrice,
            priceRange,
            price: ssl,
            label: 'SSL \$\$\$ ${ssl.toStringAsFixed(1)}',
            color: AppColors.cyan,
            alignLeft: true,
          );
        }

        // SMC BOS / CHoCH break level
        if (ind.smcBreakLevel != null && ind.smcBreakLevel! > 0) {
          final isBullSmc = ind.smcBias == 'BULLISH';
          _drawLabeledHorizLine(
            canvas,
            chartWidth,
            priceAreaHeight,
            minPrice,
            priceRange,
            price: ind.smcBreakLevel!,
            label: '${ind.smcEvent} ${ind.smcBreakLevel!.toStringAsFixed(1)}',
            color: isBullSmc ? AppColors.bullish : AppColors.bearish,
            alignLeft: false,
          );
        }
      }

      // 3c. SMC Unmitigated Order Blocks (OB) & Unfilled Fair Value Gaps (FVG)
      if (showSmcObFvg) {
        for (final ob in ind.bullishObs.take(2)) {
          _drawZoneBox(
            canvas,
            chartWidth,
            priceAreaHeight,
            minPrice,
            priceRange,
            low: ob.low,
            high: ob.high,
            fillColor: const Color(0xFF10B981).withValues(alpha: 0.18),
            borderColor: const Color(0xFF10B981).withValues(alpha: 0.70),
            label: 'Bull OB \$${ob.price.toStringAsFixed(1)}',
            labelColor: const Color(0xFF34D399),
            alignLeft: false,
          );
        }
        for (final ob in ind.bearishObs.take(2)) {
          _drawZoneBox(
            canvas,
            chartWidth,
            priceAreaHeight,
            minPrice,
            priceRange,
            low: ob.low,
            high: ob.high,
            fillColor: AppColors.bearish.withValues(alpha: 0.18),
            borderColor: AppColors.bearish.withValues(alpha: 0.70),
            label: 'Bear OB \$${ob.price.toStringAsFixed(1)}',
            labelColor: const Color(0xFFFCA5A5),
            alignLeft: false,
          );
        }
        for (final fvg in ind.bullishFvgs.take(2)) {
          _drawZoneBox(
            canvas,
            chartWidth,
            priceAreaHeight,
            minPrice,
            priceRange,
            low: fvg.low,
            high: fvg.high,
            fillColor: AppColors.cyan.withValues(alpha: 0.14),
            borderColor: AppColors.cyan.withValues(alpha: 0.65),
            label: 'Bull FVG',
            labelColor: AppColors.cyan,
            alignLeft: true,
            dashed: true,
          );
        }
        for (final fvg in ind.bearishFvgs.take(2)) {
          _drawZoneBox(
            canvas,
            chartWidth,
            priceAreaHeight,
            minPrice,
            priceRange,
            low: fvg.low,
            high: fvg.high,
            fillColor: const Color(0xFFF59E0B).withValues(alpha: 0.14),
            borderColor: const Color(0xFFF59E0B).withValues(alpha: 0.65),
            label: 'Bear FVG',
            labelColor: const Color(0xFFFCD34D),
            alignLeft: true,
            dashed: true,
          );
        }
      }

      // 3d. Session VWAP Dashed Line
      if (showEmaVwap && ind.vwap != null && ind.vwap! > 0) {
        _drawLabeledHorizLine(
          canvas,
          chartWidth,
          priceAreaHeight,
          minPrice,
          priceRange,
          price: ind.vwap!,
          label: 'VWAP ${ind.vwap!.toStringAsFixed(1)}',
          color: AppColors.purple,
          alignLeft: false,
        );
      }
    }

    // 3e. Active Setup AI Risk/Reward Shaded Regions
    if (showSetupOverlay && tradeSetup != null && tradeSetup!.entryPrice > 0) {
      final double? eY = _getY(tradeSetup!.entryPrice, minPrice, priceRange, priceAreaHeight);
      final double? tp2Y = _getY(tradeSetup!.takeProfit2, minPrice, priceRange, priceAreaHeight);
      final double? slY = _getY(tradeSetup!.stopLoss, minPrice, priceRange, priceAreaHeight);
      if (eY != null && tp2Y != null) {
        canvas.drawRect(
          Rect.fromLTRB(0, min(eY, tp2Y), chartWidth, max(eY, tp2Y)),
          Paint()..color = AppColors.bullish.withValues(alpha: 0.06),
        );
      }
      if (eY != null && slY != null) {
        canvas.drawRect(
          Rect.fromLTRB(0, min(eY, slY), chartWidth, max(eY, slY)),
          Paint()..color = AppColors.bearish.withValues(alpha: 0.07),
        );
      }
    }

    // 4. Volume Bars at Bottom
    final double maxVolume = candles.map((c) => c.volume).reduce(max);
    if (maxVolume > 0) {
      for (int i = 0; i < candles.length; i++) {
        final c = candles[i];
        final double x = (i * candleStep) + (candleStep / 2);
        final double vHeight = (c.volume / maxVolume) * volumeAreaHeight;
        final double vTop = size.height - vHeight;
        final Color vColor = c.isBullish
            ? AppColors.bullish.withValues(alpha: 0.24)
            : AppColors.bearish.withValues(alpha: 0.24);
        canvas.drawRect(
          Rect.fromLTWH(x - (candleWidth / 2), vTop, candleWidth, vHeight),
          Paint()..color = vColor,
        );
      }
    }

    // 5. Candlesticks (Always Crisp On Top of Background Zones)
    final upPaint = Paint()..color = AppColors.candleUp;
    final downPaint = Paint()..color = AppColors.candleDown;
    final wickUpPaint = Paint()
      ..color = AppColors.candleUp
      ..strokeWidth = 1.2;
    final wickDownPaint = Paint()
      ..color = AppColors.candleDown
      ..strokeWidth = 1.2;

    for (int i = 0; i < candles.length; i++) {
      final c = candles[i];
      final double x = (i * candleStep) + (candleStep / 2);
      final double openY = priceAreaHeight - ((c.open - minPrice) / priceRange * priceAreaHeight);
      final double closeY = priceAreaHeight - ((c.close - minPrice) / priceRange * priceAreaHeight);
      final double highY = priceAreaHeight - ((c.high - minPrice) / priceRange * priceAreaHeight);
      final double lowY = priceAreaHeight - ((c.low - minPrice) / priceRange * priceAreaHeight);

      final bool isUp = c.isBullish;
      canvas.drawLine(Offset(x, highY), Offset(x, lowY), isUp ? wickUpPaint : wickDownPaint);

      final double top = min(openY, closeY);
      final double bottom = max(openY, closeY);
      final double bodyH = max(2.0, bottom - top);
      canvas.drawRRect(
        RRect.fromRectAndRadius(
          Rect.fromCenter(center: Offset(x, top + (bodyH / 2)), width: candleWidth, height: bodyH),
          const Radius.circular(1.5),
        ),
        isUp ? upPaint : downPaint,
      );
    }

    // 6. EMA 9 (Gold) & EMA 21 (Cyan) Curves
    if (showEmaVwap && candles.length >= 21) {
      _drawEmaCurve(canvas, candles, 9, candleStep, minPrice, priceRange, priceAreaHeight, AppColors.maSlow, 1.35);
      _drawEmaCurve(canvas, candles, 21, candleStep, minPrice, priceRange, priceAreaHeight, AppColors.maFast, 1.35);
    }

    // 7. Selected Candle Crosshair
    if (selectedIndex != null && selectedIndex! < candles.length) {
      final double cx = (selectedIndex! * candleStep) + (candleStep / 2);
      canvas.drawLine(
        Offset(cx, 0),
        Offset(cx, priceAreaHeight),
        Paint()
          ..color = Colors.white.withValues(alpha: 0.40)
          ..strokeWidth = 0.8,
      );
    }

    canvas.restore();

    // 8. Live Spot Price Line + Right-Axis Pill & Beacon Dot
    final lastCandle = candles.last;
    final double liveCloseY = (priceAreaHeight - ((lastCandle.close - minPrice) / priceRange * priceAreaHeight))
        .clamp(8.0, priceAreaHeight - 8.0);
    final double lastCandleX = ((candles.length - 1) * candleStep) + (candleStep / 2);
    final Color liveColor = lastCandle.isBullish ? AppColors.bullish : AppColors.bearish;

    _drawDashedLine(
      canvas,
      Offset(0, liveCloseY),
      Offset(chartWidth, liveCloseY),
      Paint()
        ..color = liveColor.withValues(alpha: 0.70)
        ..strokeWidth = 1.0,
      dashWidth: 5,
      dashSpace: 3,
    );

    final pillRect = RRect.fromRectAndRadius(
      Rect.fromCenter(center: Offset(chartWidth + 33, liveCloseY), width: 62, height: 18),
      const Radius.circular(4),
    );
    canvas.drawRRect(pillRect, Paint()..color = liveColor);

    final livePricePainter = TextPainter(
      text: TextSpan(
        text: lastCandle.close.toStringAsFixed(2),
        style: const TextStyle(color: Colors.black, fontSize: 9.2, fontWeight: FontWeight.w900, fontFamily: 'DMSans'),
      ),
      textDirection: ui.TextDirection.ltr,
    )..layout();
    livePricePainter.paint(
      canvas,
      Offset(chartWidth + 33 - (livePricePainter.width / 2), liveCloseY - (livePricePainter.height / 2)),
    );

    canvas.drawCircle(Offset(lastCandleX, liveCloseY), 3.2, Paint()..color = liveColor);
    canvas.drawCircle(
      Offset(lastCandleX, liveCloseY),
      6.5,
      Paint()
        ..color = liveColor.withValues(alpha: 0.35)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.3,
    );

    // 9. Active Trade Setup Lines & Right-Axis Pill Badges (SL, ENTRY, TP1, TP2)
    if (showSetupOverlay && tradeSetup != null && tradeSetup!.entryPrice > 0) {
      _drawTradeSetupLevel(canvas, chartWidth, priceAreaHeight, minPrice, priceRange,
          price: tradeSetup!.stopLoss, label: 'SL', color: AppColors.bearish);
      _drawTradeSetupLevel(canvas, chartWidth, priceAreaHeight, minPrice, priceRange,
          price: tradeSetup!.entryPrice, label: 'ENT', color: const Color(0xFF38BDF8));
      _drawTradeSetupLevel(canvas, chartWidth, priceAreaHeight, minPrice, priceRange,
          price: tradeSetup!.takeProfit1, label: 'TP1', color: AppColors.bullish);
      _drawTradeSetupLevel(canvas, chartWidth, priceAreaHeight, minPrice, priceRange,
          price: tradeSetup!.takeProfit2, label: 'TP2', color: const Color(0xFF00E676));
    }
  }

  void _drawEmaCurve(
    Canvas canvas,
    List<PriceCandleModel> bars,
    int span,
    double candleStep,
    double minPrice,
    double priceRange,
    double priceAreaHeight,
    Color color,
    double strokeW,
  ) {
    final k = 2.0 / (span + 1.0);
    double ema = bars.take(span).map((b) => b.close).reduce((a, b) => a + b) / span;
    final path = Path();
    bool started = false;
    for (int i = 0; i < bars.length; i++) {
      if (i >= span) {
        ema = (bars[i].close * k) + (ema * (1.0 - k));
      }
      if (i >= span - 1) {
        final double x = (i * candleStep) + (candleStep / 2);
        final double y = priceAreaHeight - ((ema - minPrice) / priceRange * priceAreaHeight);
        if (!started) {
          path.moveTo(x, y);
          started = true;
        } else {
          path.lineTo(x, y);
        }
      }
    }
    canvas.drawPath(
      path,
      Paint()
        ..color = color.withValues(alpha: 0.9)
        ..strokeWidth = strokeW
        ..style = PaintingStyle.stroke,
    );
  }

  void _drawZoneBox(
    Canvas canvas,
    double chartWidth,
    double priceAreaHeight,
    double minPrice,
    double priceRange, {
    required double low,
    required double high,
    required Color fillColor,
    required Color borderColor,
    required String label,
    required Color labelColor,
    bool alignLeft = false,
    bool dashed = false,
  }) {
    final double? topYRaw = _getY(high, minPrice, priceRange, priceAreaHeight);
    final double? botYRaw = _getY(low, minPrice, priceRange, priceAreaHeight);
    if (topYRaw == null || botYRaw == null) return;
    final double topY = min(topYRaw, botYRaw);
    final double botY = max(topYRaw, botYRaw);
    if (botY < 0 || topY > priceAreaHeight) return;

    final rect = Rect.fromLTRB(0, topY, chartWidth, max(topY + 6.0, botY));
    canvas.drawRect(rect, Paint()..color = fillColor);

    final borderPaint = Paint()
      ..color = borderColor
      ..strokeWidth = 0.85;
    if (dashed) {
      _drawDashedLine(canvas, Offset(0, rect.top), Offset(chartWidth, rect.top), borderPaint, dashWidth: 4, dashSpace: 3);
      _drawDashedLine(canvas, Offset(0, rect.bottom), Offset(chartWidth, rect.bottom), borderPaint, dashWidth: 4, dashSpace: 3);
    } else {
      canvas.drawLine(Offset(0, rect.top), Offset(chartWidth, rect.top), borderPaint);
      canvas.drawLine(Offset(0, rect.bottom), Offset(chartWidth, rect.bottom), borderPaint);
    }

    final tp = TextPainter(
      text: TextSpan(
        text: label,
        style: TextStyle(color: labelColor, fontSize: 8.5, fontWeight: FontWeight.w800, fontFamily: 'DMSans'),
      ),
      textDirection: ui.TextDirection.ltr,
    )..layout();
    final double lx = alignLeft ? 6.0 : max(6.0, chartWidth - tp.width - 8.0);
    final double ly = (rect.top + 2.0).clamp(2.0, priceAreaHeight - tp.height - 2.0);
    canvas.drawRRect(
      RRect.fromRectAndRadius(Rect.fromLTWH(lx - 3, ly - 1, tp.width + 6, tp.height + 2), const Radius.circular(3)),
      Paint()..color = const Color(0xBB08090C),
    );
    tp.paint(canvas, Offset(lx, ly));
  }

  void _drawLabeledHorizLine(
    Canvas canvas,
    double chartWidth,
    double priceAreaHeight,
    double minPrice,
    double priceRange, {
    required double price,
    required String label,
    required Color color,
    bool alignLeft = true,
  }) {
    final double? y = _getY(price, minPrice, priceRange, priceAreaHeight);
    if (y == null || y < 2 || y > priceAreaHeight - 2) return;

    _drawDashedLine(
      canvas,
      Offset(0, y),
      Offset(chartWidth, y),
      Paint()
        ..color = color.withValues(alpha: 0.72)
        ..strokeWidth = 0.9,
      dashWidth: 3,
      dashSpace: 3,
    );

    final tp = TextPainter(
      text: TextSpan(
        text: label,
        style: TextStyle(color: color, fontSize: 8.5, fontWeight: FontWeight.w800, fontFamily: 'DMSans'),
      ),
      textDirection: ui.TextDirection.ltr,
    )..layout();
    final double lx = alignLeft ? 6.0 : max(6.0, chartWidth - tp.width - 8.0);
    final double ly = max(2.0, y - tp.height - 2.0);
    canvas.drawRRect(
      RRect.fromRectAndRadius(Rect.fromLTWH(lx - 3, ly - 1, tp.width + 6, tp.height + 2), const Radius.circular(3)),
      Paint()..color = const Color(0xCC08090C),
    );
    tp.paint(canvas, Offset(lx, ly));
  }

  double? _getY(double price, double minPrice, double priceRange, double priceAreaHeight) {
    if (price <= 0 || priceRange <= 0) return null;
    return priceAreaHeight - ((price - minPrice) / priceRange * priceAreaHeight);
  }

  void _drawTradeSetupLevel(
    Canvas canvas,
    double chartWidth,
    double priceAreaHeight,
    double minPrice,
    double priceRange, {
    required double price,
    required String label,
    required Color color,
  }) {
    if (price <= 0) return;
    final double? y = _getY(price, minPrice, priceRange, priceAreaHeight);
    if (y == null || y < -8 || y > priceAreaHeight + 8) return;

    _drawDashedLine(
      canvas,
      Offset(0, y),
      Offset(chartWidth, y),
      Paint()
        ..color = color.withValues(alpha: 0.85)
        ..strokeWidth = 1.1,
      dashWidth: 4,
      dashSpace: 3,
    );

    final badgeRect = RRect.fromRectAndRadius(
      Rect.fromCenter(center: Offset(chartWidth + 33, y), width: 62, height: 16),
      const Radius.circular(3.5),
    );
    canvas.drawRRect(badgeRect, Paint()..color = color);

    final painter = TextPainter(
      text: TextSpan(
        text: '$label ${price.toStringAsFixed(1)}',
        style: const TextStyle(color: Colors.black, fontSize: 8.3, fontWeight: FontWeight.w900, fontFamily: 'DMSans'),
      ),
      textDirection: ui.TextDirection.ltr,
    )..layout();
    painter.paint(canvas, Offset(chartWidth + 33 - (painter.width / 2), y - (painter.height / 2)));
  }

  void _drawDashedLine(Canvas canvas, Offset start, Offset end, Paint paint, {double dashWidth = 5, double dashSpace = 4}) {
    double currentX = start.dx;
    while (currentX < end.dx) {
      canvas.drawLine(
        Offset(currentX, start.dy),
        Offset(min(currentX + dashWidth, end.dx), start.dy),
        paint,
      );
      currentX += dashWidth + dashSpace;
    }
  }

  @override
  bool shouldRepaint(covariant _PureCandlePainter oldDelegate) {
    return true;
  }
}
