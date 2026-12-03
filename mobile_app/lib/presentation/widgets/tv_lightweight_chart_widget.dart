import 'package:flutter/material.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';
import '../../core/constants/app_colors.dart';
import '../../core/utils/wib_date_time.dart';
import '../../data/models/price_candle_model.dart';
import '../../data/models/technical_indicators_model.dart';
import '../../data/models/trade_setup_model.dart';
import 'ios_glass_card.dart';
import 'ios_segmented_control.dart';
import 'tv_lightweight_embed.dart' as tv_lw;

class TvLightweightChartWidget extends StatefulWidget {
  final List<PriceCandleModel> candles;
  final TechnicalIndicatorsModel? indicators;
  final String activeTimeframe;
  final ValueChanged<String> onTimeframeChanged;
  final TradeSetupModel? tradeSetup;
  final AnalyzedZoneEntry? previewZone;
  final VoidCallback? onClearPreviewZone;
  final String feedSource;

  const TvLightweightChartWidget({
    super.key,
    required this.candles,
    this.indicators,
    required this.activeTimeframe,
    required this.onTimeframeChanged,
    this.tradeSetup,
    this.previewZone,
    this.onClearPreviewZone,
    this.feedSource = 'FOREX.com • Spot',
  });

  @override
  State<TvLightweightChartWidget> createState() =>
      _TvLightweightChartWidgetState();
}

class _TvLightweightChartWidgetState extends State<TvLightweightChartWidget> {
  Color _priceFlashColor = Colors.transparent;

  bool _showStructure = true;
  bool _showSmcObFvg = true;
  bool _showOteLiq = true;
  bool _showSetupOverlay = true;
  bool _showSnrFlip = false;
  bool _showPivotBb = false;
  bool _showEmaVwap = false;
  bool _isLightTheme = false;

  @override
  void didUpdateWidget(covariant TvLightweightChartWidget oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.candles.isNotEmpty && oldWidget.candles.isNotEmpty) {
      final oldClose = oldWidget.candles.last.close;
      final newClose = widget.candles.last.close;
      if (newClose != oldClose) {
        setState(() {
          _priceFlashColor = newClose > oldClose
              ? AppColors.bullish.withValues(alpha: 0.28)
              : AppColors.bearish.withValues(alpha: 0.28);
        });
        Future.delayed(const Duration(milliseconds: 380), () {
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
        height: 430,
        alignment: Alignment.center,
        child: const Text(
          'Memuat TradingView Zona AI...',
          style: TextStyle(color: AppColors.textMuted),
        ),
      );
    }

    final latestCandle = widget.candles.last;
    final double diff = latestCandle.close - latestCandle.open;
    final double diffPct =
        latestCandle.open != 0 ? (diff / latestCandle.open) * 100 : 0.0;
    final ind = widget.indicators;

    return IosGlassCard(
      padding: EdgeInsets.zero,
      borderRadius: 22,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // 1. Header: Title, Theme Switcher, Timeframe Selector
          Padding(
            padding: const EdgeInsets.fromLTRB(14, 14, 14, 8),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Container(
                      padding: const EdgeInsets.symmetric(
                          horizontal: 7, vertical: 3),
                      decoration: BoxDecoration(
                        color: AppColors.primary.withValues(alpha: 0.14),
                        borderRadius: BorderRadius.circular(6),
                        border: Border.all(
                          color: AppColors.primary.withValues(alpha: 0.4),
                          width: 0.8,
                        ),
                      ),
                      child: const Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Icon(LucideIcons.candlestickChart,
                              size: 12, color: AppColors.primary),
                          SizedBox(width: 4),
                          Text(
                            'XAU/USD',
                            style: TextStyle(
                              color: AppColors.primary,
                              fontSize: 11,
                              fontWeight: FontWeight.w800,
                              letterSpacing: 0.4,
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(width: 8),
                    Flexible(
                      child: Container(
                        padding: const EdgeInsets.symmetric(
                            horizontal: 7, vertical: 3),
                        decoration: BoxDecoration(
                          color: const Color(0x2010B981),
                          borderRadius: BorderRadius.circular(6),
                          border: Border.all(
                              color: const Color(0x6010B981), width: 0.8),
                        ),
                        child: Text(
                          '${widget.feedSource} • Multi-TV',
                          style: const TextStyle(
                            color: Color(0xFF10B981),
                            fontSize: 9.5,
                            fontWeight: FontWeight.w700,
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                    ),
                    const SizedBox(width: 6),
                    GestureDetector(
                      onTap: () =>
                          setState(() => _isLightTheme = !_isLightTheme),
                      child: AnimatedContainer(
                        duration: const Duration(milliseconds: 160),
                        padding: const EdgeInsets.symmetric(
                            horizontal: 8, vertical: 3.5),
                        decoration: BoxDecoration(
                          color: _isLightTheme
                              ? Colors.white
                              : AppColors.surfaceInset,
                          borderRadius: BorderRadius.circular(7),
                          border: Border.all(
                            color: _isLightTheme
                                ? const Color(0xFF2563EB)
                                : AppColors.border,
                            width: 0.9,
                          ),
                        ),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(
                              _isLightTheme
                                  ? LucideIcons.sun
                                  : LucideIcons.moon,
                              size: 11,
                              color: _isLightTheme
                                  ? const Color(0xFF2563EB)
                                  : AppColors.gold,
                            ),
                            const SizedBox(width: 4),
                            Text(
                              _isLightTheme ? 'Light' : 'Dark',
                              style: TextStyle(
                                color: _isLightTheme
                                    ? const Color(0xFF0F172A)
                                    : AppColors.textPrimary,
                                fontSize: 10,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ],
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

          // 2. Live Price Bar + Setup Mini Badges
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
                      duration: const Duration(milliseconds: 240),
                      padding: const EdgeInsets.symmetric(
                          horizontal: 5, vertical: 1),
                      decoration: BoxDecoration(
                        color: _priceFlashColor,
                        borderRadius: BorderRadius.circular(6),
                      ),
                      child: Text(
                        '\$${latestCandle.close.toStringAsFixed(2)}',
                        style: TextStyle(
                          color: latestCandle.isBullish
                              ? AppColors.bullish
                              : AppColors.bearish,
                          fontSize: 22.5,
                          fontWeight: FontWeight.w800,
                          letterSpacing: -0.5,
                          fontFamily: 'DMSans',
                          fontFeatures: const [FontFeature.tabularFigures()],
                        ),
                      ),
                    ),
                    const SizedBox(height: 2),
                    Row(
                      children: [
                        Text(
                          latestCandle.timestamp.formatWibFull(),
                          style: const TextStyle(
                              color: AppColors.textMuted, fontSize: 10.5),
                        ),
                        const SizedBox(width: 6),
                        Text(
                          '${diff >= 0 ? '+' : ''}${diff.toStringAsFixed(2)} (${diffPct >= 0 ? '+' : ''}${diffPct.toStringAsFixed(2)}%)',
                          style: TextStyle(
                            color: diff >= 0
                                ? AppColors.bullish
                                : AppColors.bearish,
                            fontSize: 10,
                            fontWeight: FontWeight.w700,
                            fontFamily: 'DMSans',
                          ),
                        ),
                      ],
                    ),
                  ],
                ),
                if (widget.previewZone != null)
                  Row(
                    children: [
                      if (widget.previewZone!.isRunning) ...[
                        Builder(
                          builder: (_) {
                            final p = widget.previewZone!.livePips(latestCandle.close);
                            return _buildMetricPill(
                              '${p >= 0 ? '+' : ''}${p.toStringAsFixed(1)}p',
                              p >= 0 ? const Color(0xFF10B981) : AppColors.bearish,
                            );
                          },
                        ),
                        const SizedBox(width: 4),
                      ],
                      _buildMiniLevelBadge(
                          'SL', widget.previewZone!.stopLoss, AppColors.bearish),
                      const SizedBox(width: 4),
                      _buildMiniLevelBadge('TP1',
                          widget.previewZone!.takeProfit1, AppColors.bullish),
                    ],
                  )
                else if (widget.tradeSetup != null &&
                    widget.tradeSetup!.entryPrice > 0)
                  Row(
                    children: [
                      _buildMiniLevelBadge(
                          'SL', widget.tradeSetup!.stopLoss, AppColors.bearish),
                      const SizedBox(width: 4),
                      _buildMiniLevelBadge('TP1',
                          widget.tradeSetup!.takeProfit1, AppColors.bullish),
                    ],
                  ),
              ],
            ),
          ),

          // 3. Interactive Multi-Technical Layer Toggles
          Padding(
            padding: const EdgeInsets.fromLTRB(14, 2, 14, 8),
            child: SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: Row(
                children: [
                  _buildLayerChip(
                    label: 'BOS / MSS / IDM',
                    active: _showStructure,
                    color: AppColors.textPrimary,
                    onTap: () =>
                        setState(() => _showStructure = !_showStructure),
                  ),
                  const SizedBox(width: 6),
                  _buildLayerChip(
                    label: 'OB / FVG',
                    active: _showSmcObFvg,
                    color: const Color(0xFF3B82F6),
                    onTap: () =>
                        setState(() => _showSmcObFvg = !_showSmcObFvg),
                  ),
                  const SizedBox(width: 6),
                  _buildLayerChip(
                    label: 'Liq / EQL / OTE',
                    active: _showOteLiq,
                    color: AppColors.gold,
                    onTap: () => setState(() => _showOteLiq = !_showOteLiq),
                  ),
                  const SizedBox(width: 6),
                  _buildLayerChip(
                    label: 'Pivot / BB',
                    active: _showPivotBb,
                    color: const Color(0xFF38BDF8),
                    onTap: () => setState(() => _showPivotBb = !_showPivotBb),
                  ),
                  const SizedBox(width: 6),
                  _buildLayerChip(
                    label: 'SNR / Flip',
                    active: _showSnrFlip,
                    color: const Color(0xFF10B981),
                    onTap: () => setState(() => _showSnrFlip = !_showSnrFlip),
                  ),
                  const SizedBox(width: 6),
                  _buildLayerChip(
                    label: 'EMA / VWAP',
                    active: _showEmaVwap,
                    color: AppColors.purple,
                    onTap: () => setState(() => _showEmaVwap = !_showEmaVwap),
                  ),
                  if (widget.tradeSetup != null &&
                      widget.tradeSetup!.entryPrice > 0) ...[
                    const SizedBox(width: 6),
                    _buildLayerChip(
                      label: 'Setup ${widget.tradeSetup!.action}',
                      active: _showSetupOverlay,
                      color: const Color(0xFF06B6D4),
                      onTap: () => setState(
                          () => _showSetupOverlay = !_showSetupOverlay),
                    ),
                  ],
                ],
              ),
            ),
          ),

          // Preview Zone Banner if user clicked a zone card below
          if (widget.previewZone != null)
            Container(
              margin: const EdgeInsets.fromLTRB(14, 0, 14, 8),
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
              decoration: BoxDecoration(
                color: AppColors.gold.withValues(alpha: 0.14),
                borderRadius: BorderRadius.circular(9),
                border: Border.all(color: AppColors.gold.withValues(alpha: 0.45)),
              ),
              child: Row(
                children: [
                  const Icon(LucideIcons.crosshair, size: 13, color: AppColors.gold),
                  const SizedBox(width: 6),
                  Expanded(
                    child: Text(
                      'Preview Zona: ${widget.previewZone!.action} @ \$${widget.previewZone!.entryPrice.toStringAsFixed(2)} • SL -${widget.previewZone!.riskPips.toStringAsFixed(0)}p • ${widget.previewZone!.methods.join(' + ')}',
                      style: const TextStyle(
                        color: AppColors.gold,
                        fontSize: 10.5,
                        fontWeight: FontWeight.w700,
                      ),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                  const SizedBox(width: 8),
                  GestureDetector(
                    onTap: widget.onClearPreviewZone,
                    child: const Text(
                      'Reset',
                      style: TextStyle(
                        color: AppColors.textPrimary,
                        fontSize: 10.5,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                  ),
                ],
              ),
            ),

          const Divider(height: 1, color: AppColors.borderSubtle),

          // 4. TradingView Lightweight Engine + Multi-Technical Overlay
          ClipRect(
            child: tv_lw.buildTvLightweightWidget(
              candles: widget.candles,
              indicators: ind,
              tradeSetup: widget.tradeSetup,
              previewZone: widget.previewZone,
              timeframe: widget.activeTimeframe,
              showStructure: _showStructure,
              showSmcObFvg: _showSmcObFvg,
              showSnrFlip: _showSnrFlip,
              showOteLiq: _showOteLiq,
              showEmaVwap: _showEmaVwap,
              showPivotBb: _showPivotBb,
              showSetup: _showSetupOverlay,
              isLightTheme: _isLightTheme,
              onTimeframeChanged: widget.onTimeframeChanged,
              height: 430,
            ),
          ),
          const Divider(height: 1, color: AppColors.borderSubtle),

          // 5. Institutional + Classical Telemetry Strip (8 Pillars)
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
                        : (ind.smcBias == 'BEARISH'
                            ? AppColors.bearish
                            : AppColors.gold),
                  ),
                  _buildMetricPill(
                    'MMXM: ${ind.mmxmModel}',
                    ind.mmxmBias == 'BULLISH'
                        ? AppColors.bullish
                        : (ind.mmxmBias == 'BEARISH'
                            ? AppColors.bearish
                            : AppColors.cyan),
                  ),
                  if (ind.stochK != null)
                    _buildMetricPill(
                      'Stoch: ${ind.stochK!.toStringAsFixed(0)}/${(ind.stochD ?? 50).toStringAsFixed(0)} (${ind.stochSignal})',
                      ind.stochSignal.contains('OVERSOLD')
                          ? AppColors.bullish
                          : (ind.stochSignal.contains('OVERBOUGHT')
                              ? AppColors.bearish
                              : AppColors.textMuted),
                    ),
                  _buildMetricPill(
                    'BB: ${ind.bbPosition}',
                    ind.bbPosition == 'LOWER_BAND'
                        ? AppColors.bullish
                        : (ind.bbPosition == 'UPPER_BAND'
                            ? AppColors.bearish
                            : AppColors.cyan),
                  ),
                  if (ind.chartPatternName != 'CONSOLIDATION')
                    _buildMetricPill(
                      'Pattern: ${ind.chartPatternName}',
                      ind.chartPatternBias == 'BULLISH'
                          ? AppColors.bullish
                          : (ind.chartPatternBias == 'BEARISH'
                              ? AppColors.bearish
                              : AppColors.gold),
                    ),
                  _buildMetricPill(
                    '${ind.rangeZone} ${ind.rangePct.toStringAsFixed(0)}%',
                    ind.rangeZone == 'DISCOUNT'
                        ? AppColors.bullish
                        : (ind.rangeZone == 'PREMIUM'
                            ? AppColors.bearish
                            : AppColors.gold),
                  ),
                  _buildMetricPill(
                    'MACD: ${ind.macdBias}',
                    ind.macdBias == 'BULLISH'
                        ? AppColors.bullish
                        : (ind.macdBias == 'BEARISH'
                            ? AppColors.bearish
                            : AppColors.textMuted),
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

          // 6. Gesture Hint + Clean Legend Footer
          Padding(
            padding: const EdgeInsets.fromLTRB(14, 6, 14, 12),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Wrap(
                  spacing: 10,
                  runSpacing: 4,
                  children: [
                    _buildLegendItem('BOS / MSS / IDM', AppColors.textPrimary),
                    _buildLegendItem('Order Block', const Color(0xFF3B82F6)),
                    _buildLegendItem('Pivot / BB', const Color(0xFF38BDF8)),
                    _buildLegendItem('Setup Target', const Color(0xFF06B6D4)),
                  ],
                ),
                const SizedBox(height: 5),
                const Text(
                  'Cubit / scroll zoom • Geser pan • Tarik skala harga kanan • Tombol Dark/Light di kanan atas',
                  style: TextStyle(
                    color: AppColors.textTertiary,
                    fontSize: 10,
                    fontWeight: FontWeight.w500,
                  ),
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
        duration: const Duration(milliseconds: 160),
        padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4.5),
        decoration: BoxDecoration(
          color: active ? color.withValues(alpha: 0.16) : AppColors.surfaceInset,
          borderRadius: BorderRadius.circular(8),
          border: Border.all(
            color: active ? color.withValues(alpha: 0.55) : AppColors.border,
            width: 0.9,
          ),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 6,
              height: 6,
              decoration: BoxDecoration(
                color: active ? color : AppColors.textTertiary,
                shape: BoxShape.circle,
              ),
            ),
            const SizedBox(width: 5),
            Text(
              label,
              style: TextStyle(
                color: active ? color : AppColors.textMuted,
                fontSize: 10,
                fontWeight: active ? FontWeight.w700 : FontWeight.w500,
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
        color: color.withValues(alpha: 0.10),
        borderRadius: BorderRadius.circular(6),
        border: Border.all(color: color.withValues(alpha: 0.30), width: 0.7),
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

  Widget _buildMiniLevelBadge(String tag, double price, Color color) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 3),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(6),
        border: Border.all(color: color.withValues(alpha: 0.35), width: 0.7),
      ),
      child: Text(
        '$tag \$${price.toStringAsFixed(1)}',
        style: TextStyle(
          color: color,
          fontSize: 9.5,
          fontWeight: FontWeight.w800,
          fontFamily: 'DMSans',
          fontFeatures: const [FontFeature.tabularFigures()],
        ),
      ),
    );
  }

  Widget _buildLegendItem(String label, Color color) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: 8,
          height: 2.5,
          decoration: BoxDecoration(
            color: color,
            borderRadius: BorderRadius.circular(2),
          ),
        ),
        const SizedBox(width: 4),
        Text(
          label,
          style: const TextStyle(
            color: AppColors.textMuted,
            fontSize: 9.5,
            fontWeight: FontWeight.w600,
          ),
        ),
      ],
    );
  }
}
