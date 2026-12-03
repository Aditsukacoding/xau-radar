import 'dart:async';
import 'dart:math';
import 'package:flutter/cupertino.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:flutter/material.dart';
import '../../core/constants/app_colors.dart';
import '../../core/network/api_service.dart';
import '../../data/models/price_candle_model.dart';
import '../../data/models/technical_indicators_model.dart';
import '../../data/models/trade_setup_model.dart';
import '../widgets/ios_glass_card.dart';
import '../widgets/ios_segmented_control.dart';
import '../widgets/candlestick_chart_widget.dart';
import '../widgets/tradingview_chart_widget.dart';
import '../widgets/trade_setup_card.dart';
import '../widgets/market_analysis_card.dart';

class TechnicalScreen extends StatefulWidget {
  const TechnicalScreen({super.key});

  @override
  State<TechnicalScreen> createState() => _TechnicalScreenState();
}

class _TechnicalScreenState extends State<TechnicalScreen> {
  final ApiService _api = ApiService();
  List<PriceCandleModel> _candles = [];
  TechnicalIndicatorsModel? _indicators;
  TradeSetupModel? _tradeSetup;
  bool _isLoading = true;
  String? _error;
  String _activeTimeframe = '15m';
  String _chartMode = 'ZONA'; // 'ZONA' (Chart Zona AI) | 'TRADINGVIEW'

  Timer? _livePricePollTimer;
  Timer? _indicatorsAutoSyncTimer;
  bool _isPollingTick = false;

  @override
  void initState() {
    super.initState();
    _loadTechnicalData();
    _startRealtimeStreaming();
  }

  @override
  void dispose() {
    _livePricePollTimer?.cancel();
    _indicatorsAutoSyncTimer?.cancel();
    super.dispose();
  }

  void _startRealtimeStreaming() {
    _livePricePollTimer?.cancel();
    _indicatorsAutoSyncTimer?.cancel();

    // Smooth 5s live spot tick update when rendering Chart Zona AI
    _livePricePollTimer = Timer.periodic(const Duration(seconds: 5), (_) async {
      if (!mounted || _isPollingTick || _chartMode != 'ZONA' || _candles.isEmpty) return;
      _isPollingTick = true;
      try {
        final tick = await _api.getLivePriceTick(symbol: 'XAUUSD');
        final double? price = (tick['current_price'] as num?)?.toDouble();
        if (price != null && price > 500 && mounted) {
          _applyPriceTick(price);
        }
      } catch (_) {
      } finally {
        _isPollingTick = false;
      }
    });

    // Periodic background silent sync of indicators, candles & trade setup every 60s
    _indicatorsAutoSyncTimer = Timer.periodic(const Duration(seconds: 60), (_) {
      _loadTechnicalData(silent: true);
    });
  }

  void _applyPriceTick(double newPrice) {
    if (_candles.isEmpty) return;
    final last = _candles.last;
    setState(() {
      _candles[_candles.length - 1] = last.copyWith(
        close: newPrice,
        high: max(last.high, newPrice),
        low: min(last.low, newPrice),
      );
    });
  }

  Future<void> _loadTechnicalData({bool silent = false}) async {
    if (!silent && _indicators == null) {
      setState(() {
        _isLoading = true;
        _error = null;
      });
    }
    final tfQuery = _activeTimeframe.toLowerCase();
    try {
      final results = await Future.wait([
        _api.getTechnicalIndicators('XAUUSD', timeframe: tfQuery),
        _api.getCandles('XAUUSD', timeframe: tfQuery, limit: 70).catchError((_) => <PriceCandleModel>[]),
        _api.getLatestAnalysis(symbol: 'XAUUSD').then<TradeSetupModel?>((rep) => rep.tradeSetup).catchError((_) => null),
      ]);

      final indicators = results[0] as TechnicalIndicatorsModel;
      final candles = results[1] as List<PriceCandleModel>;
      final tradeSetup = results[2] as TradeSetupModel?;

      if (mounted) {
        setState(() {
          _indicators = indicators;
          if (candles.isNotEmpty) {
            _candles = candles;
          }
          _tradeSetup = tradeSetup;
          _isLoading = false;
          _error = null;
        });
      }
    } catch (e) {
      if (mounted && _indicators == null) {
        setState(() {
          _error = e.toString().replaceFirst('Exception: ', '');
          _isLoading = false;
        });
      }
    }
  }

  void _onTimeframeChanged(String tf) {
    final norm = tf.toLowerCase();
    if (_activeTimeframe != norm) {
      setState(() {
        _activeTimeframe = norm;
      });
      _loadTechnicalData();
    }
  }

  @override
  Widget build(BuildContext context) {
    final mediaQuery = MediaQuery.of(context);
    const double topPadding = 14.0;
    final bottomPadding = mediaQuery.padding.bottom + 64 + 24;

    return Scaffold(
      backgroundColor: AppColors.background,
      body: _isLoading
          ? const Center(child: CupertinoActivityIndicator(radius: 14, color: AppColors.primary))
          : _error != null
              ? Center(
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 28),
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        const Icon(LucideIcons.circleAlert, color: AppColors.bearish, size: 36),
                        const SizedBox(height: 10),
                        Text(
                          'Gagal memuat: $_error',
                          textAlign: TextAlign.center,
                          style: const TextStyle(color: AppColors.textMuted),
                        ),
                        const SizedBox(height: 14),
                        CupertinoButton.filled(onPressed: _loadTechnicalData, child: const Text('Coba Lagi')),
                      ],
                    ),
                  ),
                )
              : RefreshIndicator(
                  onRefresh: _loadTechnicalData,
                  color: AppColors.primary,
                  backgroundColor: const Color(0xFF1C1C1E),
                  edgeOffset: 0,
                  child: SingleChildScrollView(
                    physics: const BouncingScrollPhysics(parent: AlwaysScrollableScrollPhysics()),
                    padding: EdgeInsets.fromLTRB(16, topPadding, 16, bottomPadding),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        // Section Label with FOREX.com indicator
                        Padding(
                          padding: const EdgeInsets.only(left: 4, bottom: 12),
                          child: Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              const Expanded(
                                child: Text(
                                  'GRAFIK TEKNIKAL REAL-TIME',
                                  style: TextStyle(
                                    color: AppColors.textMuted,
                                    fontSize: 12,
                                    fontWeight: FontWeight.w700,
                                    letterSpacing: 0.8,
                                  ),
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                ),
                              ),
                              const SizedBox(width: 8),
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3.5),
                                decoration: BoxDecoration(
                                  color: const Color(0x2010B981),
                                  borderRadius: BorderRadius.circular(8),
                                  border: Border.all(color: const Color(0x5010B981), width: 0.8),
                                ),
                                child: const Row(
                                  mainAxisSize: MainAxisSize.min,
                                  children: [
                                    Icon(Icons.circle, size: 7, color: Color(0xFF10B981)),
                                    SizedBox(width: 5),
                                    Text(
                                      'FOREX.COM • LIVE',
                                      style: TextStyle(
                                        color: Color(0xFF10B981),
                                        fontSize: 10,
                                        fontWeight: FontWeight.w700,
                                        letterSpacing: 0.4,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ],
                          ),
                        ),

                        // Mode Chart Toggle: Chart Zona AI (SMC/OB/FVG/SNR/OTE Overlay) vs TradingView
                        Row(
                          children: [
                            Expanded(
                              child: IosSegmentedControl<String>(
                                items: const {
                                  'ZONA': 'Chart Zona AI',
                                  'TRADINGVIEW': 'TradingView',
                                },
                                selectedValue: _chartMode,
                                onValueChanged: (mode) => setState(() => _chartMode = mode),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 12),

                        // Interactive Chart: Institutional Visual Zones OR TradingView Live
                        if (_chartMode == 'ZONA' && _candles.isNotEmpty)
                          CandlestickChartWidget(
                            candles: _candles,
                            indicators: _indicators,
                            supportLevels: _indicators?.supportLevels ?? const [],
                            resistanceLevels: _indicators?.resistanceLevels ?? const [],
                            activeTimeframe: _activeTimeframe,
                            onTimeframeChanged: _onTimeframeChanged,
                            tradeSetup: _tradeSetup,
                            feedSource: 'FOREX.com • Spot',
                          )
                        else
                          TradingViewChartWidget(
                            symbol: 'FOREXCOM:XAUUSD',
                            activeTimeframe: _activeTimeframe,
                            onTimeframeChanged: _onTimeframeChanged,
                          ),
                        const SizedBox(height: 16),

                        // Peta Zona Institusional Summary Card (SMC • MMXM • SNR • OTE)
                        if (_indicators != null) ...[
                          _buildInstitutionalZoneMapCard(_indicators!),
                          const SizedBox(height: 16),
                        ],

                        // Hasil Pembacaan Chart TradingView: Entry, SL, TP1, TP2
                        if (_tradeSetup != null && _tradeSetup!.entryPrice > 0) ...[
                          const Padding(
                            padding: EdgeInsets.only(left: 4, bottom: 8),
                            child: Text(
                              'HASIL SETUP TRADING (DARI CHART TRADINGVIEW)',
                              style: TextStyle(
                                color: AppColors.textMuted,
                                fontSize: 11.5,
                                fontWeight: FontWeight.w700,
                                letterSpacing: 0.8,
                              ),
                            ),
                          ),
                          TradeSetupCard(
                            setup: _tradeSetup!,
                          ),
                          const SizedBox(height: 16),
                        ],

                        // Analisis Pasar & Panduan Scalping / Intraday
                        MarketAnalysisCard(
                          bias: _indicators?.trendDirection ?? 'BULLISH',
                          confidenceScore: 82,
                          trendDirection: _indicators?.trendDirection ?? 'BULLISH',
                          rsi: _indicators?.rsi14,
                          rsiCondition: _indicators?.rsiCondition,
                          supportLevels: _indicators?.supportLevels ?? const [],
                          resistanceLevels: _indicators?.resistanceLevels ?? const [],
                          summary: _indicators?.summary,
                          technicalRationale: _tradeSetup?.technicalRationale,
                        ),
                        const SizedBox(height: 16),

                        // 2. Trend & Rationale Card
                        if (_indicators != null) ...[
                          IosGlassCard(
                            borderRadius: 20,
                            padding: const EdgeInsets.all(16),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                  children: [
                                    const Text(
                                      'STRUKTUR MOMENTUM',
                                      style: TextStyle(color: AppColors.textMuted, fontSize: 11, fontWeight: FontWeight.w700, letterSpacing: 0.6),
                                    ),
                                    Container(
                                      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 3),
                                      decoration: BoxDecoration(
                                        color: _indicators!.trendDirection == 'BULLISH'
                                            ? AppColors.bullish.withValues(alpha: 0.15)
                                            : (_indicators!.trendDirection == 'BEARISH'
                                                ? AppColors.bearish.withValues(alpha: 0.15)
                                                : AppColors.neutral.withValues(alpha: 0.15)),
                                        borderRadius: BorderRadius.circular(10),
                                        border: Border.all(
                                          color: (_indicators!.trendDirection == 'BULLISH'
                                                  ? AppColors.bullish
                                                  : (_indicators!.trendDirection == 'BEARISH' ? AppColors.bearish : AppColors.neutral))
                                              .withValues(alpha: 0.4),
                                        ),
                                      ),
                                      child: Text(
                                        _indicators!.trendDirection,
                                        style: TextStyle(
                                          color: _indicators!.trendDirection == 'BULLISH'
                                              ? AppColors.bullish
                                              : (_indicators!.trendDirection == 'BEARISH'
                                                  ? AppColors.bearish
                                                  : AppColors.neutral),
                                          fontSize: 10,
                                          fontWeight: FontWeight.w700,
                                          letterSpacing: 0.5,
                                        ),
                                      ),
                                    ),
                                  ],
                                ),
                                const SizedBox(height: 10),
                                Text(
                                  _indicators!.summary,
                                  style: const TextStyle(color: AppColors.textPrimary, fontSize: 13, height: 1.4),
                                ),
                              ],
                            ),
                          ),
                          const SizedBox(height: 16),

                          // 3. Indicators Grid (RSI & Moving Averages)
                          Row(
                            children: [
                              // RSI Card
                              Expanded(
                                child: IosGlassCard(
                                  borderRadius: 18,
                                  padding: const EdgeInsets.all(14),
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      const Text(
                                        'RSI (14)',
                                        style: TextStyle(color: AppColors.textMuted, fontSize: 11, fontWeight: FontWeight.w700),
                                      ),
                                      const SizedBox(height: 8),
                                      Text(
                                        _indicators!.rsi14?.toStringAsFixed(1) ?? '-',
                                        style: const TextStyle(
                                          color: AppColors.textPrimary,
                                          fontSize: 26,
                                          fontWeight: FontWeight.w800,
                                          fontFamily: 'DMSans', fontFeatures: [FontFeature.tabularFigures()],
                                        ),
                                      ),
                                      const SizedBox(height: 4),
                                      Text(
                                        _indicators!.rsiCondition ?? 'NEUTRAL',
                                        style: TextStyle(
                                          color: _indicators!.rsiCondition == 'OVERBOUGHT'
                                              ? AppColors.bearish
                                              : (_indicators!.rsiCondition == 'OVERSOLD'
                                                  ? AppColors.bullish
                                                  : AppColors.neutral),
                                          fontSize: 10,
                                          fontWeight: FontWeight.w700,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                              ),
                              const SizedBox(width: 12),

                              // EMA Cross Card
                              Expanded(
                                child: IosGlassCard(
                                  borderRadius: 18,
                                  padding: const EdgeInsets.all(14),
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      const Text(
                                        'EMA 9 / 21',
                                        style: TextStyle(color: AppColors.textMuted, fontSize: 11, fontWeight: FontWeight.w700),
                                      ),
                                      const SizedBox(height: 8),
                                      FittedBox(
                                        fit: BoxFit.scaleDown,
                                        alignment: Alignment.centerLeft,
                                        child: Text(
                                          '${_indicators!.ema9?.toStringAsFixed(1) ?? '-'} / ${_indicators!.ema21?.toStringAsFixed(1) ?? '-'}',
                                          style: const TextStyle(
                                            color: AppColors.primary,
                                            fontSize: 15,
                                            fontWeight: FontWeight.w800,
                                            fontFamily: 'DMSans', fontFeatures: [FontFeature.tabularFigures()],
                                          ),
                                        ),
                                      ),
                                      const SizedBox(height: 6),
                                      Text(
                                        (_indicators!.ema9 ?? 0) > (_indicators!.ema21 ?? 0)
                                            ? 'Golden Cross'
                                            : 'Death Cross',
                                        style: TextStyle(
                                          color: (_indicators!.ema9 ?? 0) > (_indicators!.ema21 ?? 0)
                                              ? AppColors.bullish
                                              : AppColors.bearish,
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
                          const SizedBox(height: 16),

                          // 4. Moving Averages Table Card
                          IosGlassCard(
                            borderRadius: 20,
                            padding: const EdgeInsets.all(16),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                const Text(
                                  'MOVING AVERAGES',
                                  style: TextStyle(color: AppColors.textMuted, fontSize: 11, fontWeight: FontWeight.w700, letterSpacing: 0.5),
                                ),
                                const SizedBox(height: 12),
                                _buildMetricRow('SMA 20 (Cepat)', '\$${_indicators!.sma20?.toStringAsFixed(2) ?? '-'}'),
                                const Divider(height: 16, color: AppColors.borderSubtle),
                                _buildMetricRow('SMA 50 (Menengah)', '\$${_indicators!.sma50?.toStringAsFixed(2) ?? '-'}'),
                                const Divider(height: 16, color: AppColors.borderSubtle),
                                _buildMetricRow('SMA 200 (Tren Utama)', '\$${_indicators!.sma200?.toStringAsFixed(2) ?? '-'}'),
                              ],
                            ),
                          ),
                          const SizedBox(height: 16),

                          // 5. Support & Resistance Key Zones
                          IosGlassCard(
                            borderRadius: 20,
                            padding: const EdgeInsets.all(16),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                const Text(
                                  'LEVEL KUNCI HARGA (SUPPORT & RESISTANCE)',
                                  style: TextStyle(color: AppColors.textMuted, fontSize: 11, fontWeight: FontWeight.w700, letterSpacing: 0.5),
                                ),
                                const SizedBox(height: 14),
                                Row(
                                  children: [
                                    Expanded(
                                      child: Column(
                                        crossAxisAlignment: CrossAxisAlignment.start,
                                        children: [
                                          const Row(
                                            children: [
                                              Icon(LucideIcons.circleArrowDown, color: AppColors.supportLine, size: 14),
                                              SizedBox(width: 5),
                                              Text('Area Support', style: TextStyle(color: AppColors.supportLine, fontSize: 11, fontWeight: FontWeight.w700)),
                                            ],
                                          ),
                                          const SizedBox(height: 8),
                                          ...(_indicators!.supportLevels.map((s) => Padding(
                                                padding: const EdgeInsets.only(bottom: 3),
                                                child: Text(
                                                  '\$${s.toStringAsFixed(2)}',
                                                  style: const TextStyle(color: AppColors.textPrimary, fontSize: 13, fontFamily: 'DMSans', fontFeatures: [FontFeature.tabularFigures()], fontWeight: FontWeight.w700),
                                                ),
                                              ))),
                                        ],
                                      ),
                                    ),
                                    Container(width: 0.8, height: 60, color: AppColors.borderSubtle),
                                    const SizedBox(width: 14),
                                    Expanded(
                                      child: Column(
                                        crossAxisAlignment: CrossAxisAlignment.start,
                                        children: [
                                          const Row(
                                            children: [
                                              Icon(LucideIcons.circleArrowUp, color: AppColors.resistanceLine, size: 14),
                                              SizedBox(width: 5),
                                              Text('Area Resistance', style: TextStyle(color: AppColors.resistanceLine, fontSize: 11, fontWeight: FontWeight.w700)),
                                            ],
                                          ),
                                          const SizedBox(height: 8),
                                          ...(_indicators!.resistanceLevels.map((r) => Padding(
                                                padding: const EdgeInsets.only(bottom: 3),
                                                child: Text(
                                                  '\$${r.toStringAsFixed(2)}',
                                                  style: const TextStyle(color: AppColors.textPrimary, fontSize: 13, fontFamily: 'DMSans', fontFeatures: [FontFeature.tabularFigures()], fontWeight: FontWeight.w700),
                                                ),
                                              ))),
                                        ],
                                      ),
                                    ),
                                  ],
                                ),
                              ],
                            ),
                          ),
                        ],
                      ],
                    ),
                  ),
                ),
    );
  }

  Widget _buildInstitutionalZoneMapCard(TechnicalIndicatorsModel ind) {
    String fmtZoneList(List<ChartZoneItem> zones, String emptyLabel) {
      if (zones.isEmpty) return emptyLabel;
      return zones
          .take(2)
          .map((z) => '\$${z.low.toStringAsFixed(2)}–\$${z.high.toStringAsFixed(2)}')
          .join('  •  ');
    }

    String fmtPools(List<double> pools, String emptyLabel) {
      if (pools.isEmpty) return emptyLabel;
      return pools.take(2).map((p) => '\$${p.toStringAsFixed(2)}').join(' • ');
    }

    return IosGlassCard(
      borderRadius: 20,
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const Expanded(
                child: Text(
                  'PETA ZONA INSTITUSIONAL (SMC • MMXM • OTE)',
                  style: TextStyle(color: AppColors.textMuted, fontSize: 11, fontWeight: FontWeight.w700, letterSpacing: 0.6),
                ),
              ),
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                decoration: BoxDecoration(
                  color: AppColors.gold.withValues(alpha: 0.14),
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: AppColors.gold.withValues(alpha: 0.35)),
                ),
                child: Text(
                  '${ind.mmxmModel} • ${ind.rangeZone} ${ind.rangePct.toStringAsFixed(0)}%',
                  style: const TextStyle(color: AppColors.gold, fontSize: 10, fontWeight: FontWeight.w800),
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          _buildZoneRow('SMC BOS / CHoCH', '${ind.smcEvent}${ind.smcBreakLevel != null ? ' @ \$${ind.smcBreakLevel!.toStringAsFixed(2)}' : ''}',
              ind.smcBias == 'BULLISH' ? AppColors.bullish : (ind.smcBias == 'BEARISH' ? AppColors.bearish : AppColors.gold)),
          const Divider(height: 14, color: AppColors.borderSubtle),
          _buildZoneRow('Bullish OB (Demand)', fmtZoneList(ind.bullishObs, 'Menunggu displacement OB baru'), const Color(0xFF34D399)),
          const Divider(height: 14, color: AppColors.borderSubtle),
          _buildZoneRow('Bearish OB (Supply)', fmtZoneList(ind.bearishObs, 'Menunggu displacement OB baru'), AppColors.bearish),
          const Divider(height: 14, color: AppColors.borderSubtle),
          _buildZoneRow('Fair Value Gap (FVG)',
              'Bull: ${fmtZoneList(ind.bullishFvgs, '-')}  |  Bear: ${fmtZoneList(ind.bearishFvgs, '-')}', AppColors.cyan),
          const Divider(height: 14, color: AppColors.borderSubtle),
          _buildZoneRow(
            'Fib OTE (0.618–0.786)',
            ind.bullishOte != null
                ? 'Bull \$${ind.bullishOte!.low.toStringAsFixed(1)}–${ind.bullishOte!.high.toStringAsFixed(1)}'
                    '${ind.bearishOte != null ? ' | Bear \$${ind.bearishOte!.low.toStringAsFixed(1)}–${ind.bearishOte!.high.toStringAsFixed(1)}' : ''}'
                : '-',
            AppColors.gold,
          ),
          const Divider(height: 14, color: AppColors.borderSubtle),
          _buildZoneRow('Likuiditas (BSL / SSL)', 'BSL: ${fmtPools(ind.bslPools, '-')}  |  SSL: ${fmtPools(ind.sslPools, '-')}', AppColors.textPrimary),
          const Divider(height: 14, color: AppColors.borderSubtle),
          _buildZoneRow('MACD / VWAP / Div', 'MACD ${ind.macdBias} • VWAP ${ind.vwap != null ? '\$${ind.vwap!.toStringAsFixed(2)}' : '-'} (${ind.priceVsVwap}) • ${ind.rsiDivergence}', AppColors.purple),
          if (ind.mmxmNote.isNotEmpty) ...[
            const SizedBox(height: 10),
            Container(
              width: double.infinity,
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
              decoration: BoxDecoration(
                color: AppColors.surfaceInset,
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: AppColors.borderSubtle),
              ),
              child: Text(
                ind.mmxmNote,
                style: const TextStyle(color: AppColors.textSecondary, fontSize: 11.5, height: 1.35),
              ),
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildZoneRow(String label, String value, Color valueColor) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SizedBox(
          width: 132,
          child: Text(label, style: const TextStyle(color: AppColors.textMuted, fontSize: 11.5, fontWeight: FontWeight.w600)),
        ),
        const SizedBox(width: 8),
        Expanded(
          child: Text(
            value,
            textAlign: TextAlign.right,
            style: TextStyle(
              color: valueColor,
              fontSize: 11.5,
              fontWeight: FontWeight.w700,
              fontFamily: 'DMSans',
              fontFeatures: const [FontFeature.tabularFigures()],
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildMetricRow(String label, String value) {
    return Row(
      mainAxisAlignment: MainAxisAlignment.spaceBetween,
      children: [
        Text(label, style: const TextStyle(color: AppColors.textSecondary, fontSize: 12)),
        Text(
          value,
          style: const TextStyle(color: AppColors.textPrimary, fontSize: 13, fontWeight: FontWeight.w700, fontFamily: 'DMSans', fontFeatures: [FontFeature.tabularFigures()]),
        ),
      ],
    );
  }
}
