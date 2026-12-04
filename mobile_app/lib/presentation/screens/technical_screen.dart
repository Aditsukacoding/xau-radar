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
import '../widgets/tv_lightweight_chart_widget.dart';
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
  final ScrollController _scrollController = ScrollController();
  List<PriceCandleModel> _candles = [];
  TechnicalIndicatorsModel? _indicators;
  TradeSetupModel? _tradeSetup;
  bool _isLoading = true;
  String? _error;
  String _activeTimeframe = '15m';
  String _chartMode = 'ZONA'; // 'ZONA' (TV Zona AI) | 'TRADINGVIEW'
  AnalyzedZoneEntry? _selectedZone;

  Timer? _livePricePollTimer;
  Timer? _indicatorsAutoSyncTimer;
  bool _isPollingTick = false;
  DateTime? _lastThresholdSyncAt;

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
    _scrollController.dispose();
    super.dispose();
  }

  void _startRealtimeStreaming() {
    _livePricePollTimer?.cancel();
    _indicatorsAutoSyncTimer?.cancel();

    // Smooth 5s live spot tick update for real-time chart & PATEN running pips
    _livePricePollTimer = Timer.periodic(const Duration(seconds: 5), (_) async {
      if (!mounted || _isPollingTick || _candles.isEmpty) return;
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

    // Periodic background silent sync of indicators, candles & trade setup every 30s
    _indicatorsAutoSyncTimer = Timer.periodic(const Duration(seconds: 30), (_) {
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

    final zones = _indicators?.analyzedZones;
    if (zones == null || zones.isEmpty) return;
    bool needsSync = false;
    for (final z in zones) {
      if (!z.isRunning && (z.lockStatus == 'PENDING_LIMIT' || z.status == 'SIAP LIMIT')) {
        if ((z.action == 'BUY' && newPrice <= z.entryPrice) ||
            (z.action == 'SELL' && newPrice >= z.entryPrice)) {
          needsSync = true;
          break;
        }
      } else if (z.isRunning) {
        final bool hitExit = z.action == 'BUY'
            ? (newPrice <= z.stopLoss ||
                (z.takeProfit2 > 0 && newPrice >= z.takeProfit2) ||
                (!z.isTp1Hit && z.takeProfit1 > 0 && newPrice >= z.takeProfit1))
            : (newPrice >= z.stopLoss ||
                (z.takeProfit2 > 0 && newPrice <= z.takeProfit2) ||
                (!z.isTp1Hit && z.takeProfit1 > 0 && newPrice <= z.takeProfit1));
        if (hitExit) {
          needsSync = true;
          break;
        }
      }
    }
    if (needsSync &&
        (_lastThresholdSyncAt == null ||
            DateTime.now().difference(_lastThresholdSyncAt!).inSeconds >= 6)) {
      _lastThresholdSyncAt = DateTime.now();
      _loadTechnicalData(silent: true);
    }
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
        _api.getCandles('XAUUSD', timeframe: tfQuery, limit: 120).catchError((_) => <PriceCandleModel>[]),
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
          if (_selectedZone != null) {
            final prev = _selectedZone!;
            AnalyzedZoneEntry? matched;
            for (final candidate in indicators.analyzedZones) {
              if ((prev.id != null && candidate.id == prev.id) ||
                  (candidate.action == prev.action &&
                      (candidate.entryPrice - prev.entryPrice).abs() < 0.50)) {
                matched = candidate;
                break;
              }
            }
            _selectedZone = matched;
          }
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
        _selectedZone = null;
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
                    controller: _scrollController,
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

                        // Mode Chart Toggle: TradingView Zona AI (SMC/OB/FVG/SNR/OTE) vs TradingView Full
                        Row(
                          children: [
                            Expanded(
                              child: IosSegmentedControl<String>(
                                items: const {
                                  'ZONA': 'TV Zona AI',
                                  'TRADINGVIEW': 'TradingView Full',
                                },
                                selectedValue: _chartMode,
                                onValueChanged: (mode) => setState(() => _chartMode = mode),
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 12),

                        // Interactive Chart: TradingView Lightweight + Institutional Zones OR TradingView Full
                        if (_chartMode == 'ZONA' && _candles.isNotEmpty)
                          TvLightweightChartWidget(
                            candles: _candles,
                            indicators: _indicators,
                            activeTimeframe: _activeTimeframe,
                            onTimeframeChanged: _onTimeframeChanged,
                            tradeSetup: _tradeSetup,
                            previewZone: _selectedZone,
                            onClearPreviewZone: () => setState(() => _selectedZone = null),
                            feedSource: 'FOREX.com • Spot',
                          )
                        else
                          TradingViewChartWidget(
                            symbol: 'FOREXCOM:XAUUSD',
                            activeTimeframe: _activeTimeframe,
                            onTimeframeChanged: _onTimeframeChanged,
                            indicators: _indicators,
                            tradeSetup: _tradeSetup,
                            selectedZone: _selectedZone,
                            onSwitchToZoneChart: () => setState(() => _chartMode = 'ZONA'),
                          ),
                        const SizedBox(height: 16),

                        // Analisa Otomatis Setiap Zona -> Siap Entry (Multi-Teknikal)
                        if (_indicators != null && _indicators!.analyzedZones.isNotEmpty) ...[
                          _buildAnalyzedZonesCard(_indicators!),
                          const SizedBox(height: 16),
                        ],

                        // Peta Zona Institusional Summary Card (SMC • MMXM • SNR • OTE • Pivot • BB)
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

  Widget _buildAnalyzedZonesCard(TechnicalIndicatorsModel ind) {
    final double livePrice =
        _candles.isNotEmpty ? _candles.last.close : ind.latestPrice;
    final int runningCount =
        ind.analyzedZones.where((z) => z.isRunning).length;

    return IosGlassCard(
      borderRadius: 20,
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              const Icon(LucideIcons.radar, size: 15, color: AppColors.gold),
              const SizedBox(width: 6),
              const Expanded(
                child: Text(
                  'ZONA PATEN • ANALISA & ENTRY OTOMATIS',
                  style: TextStyle(
                    color: AppColors.textMuted,
                    fontSize: 11,
                    fontWeight: FontWeight.w700,
                    letterSpacing: 0.6,
                  ),
                ),
              ),
              Text(
                '${runningCount > 0 ? '$runningCount Running • ' : ''}${ind.analyzedZones.length} Zona • Ketuk Chart',
                style: const TextStyle(
                  color: AppColors.cyan,
                  fontSize: 10,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          ...ind.analyzedZones.map((z) {
            final bool isSelected = _selectedZone != null &&
                ((z.id != null && _selectedZone!.id == z.id) ||
                    (_selectedZone!.action == z.action &&
                        (_selectedZone!.entryPrice - z.entryPrice).abs() < 0.05));
            final bool isBuy = z.action == 'BUY';
            final bool isRunning = z.isRunning;
            final double livePips = z.livePips(livePrice);
            final double livePeak = max(
              z.maxFavorablePips,
              livePips > 0 ? livePips : 0.0,
            );
            final double liveDist = z.liveDistancePips(livePrice);
            final Color sideColor = isBuy ? AppColors.bullish : AppColors.bearish;
            final Color statusColor = isRunning
                ? const Color(0xFF10B981)
                : (z.status == 'ENTRY NOW'
                    ? const Color(0xFF10B981)
                    : (z.status == 'UJI ZONA'
                        ? AppColors.cyan
                        : (z.status == 'SIAP LIMIT'
                            ? AppColors.gold
                            : AppColors.textMuted)));
            final Color pipsColor =
                livePips >= 0 ? const Color(0xFF10B981) : AppColors.bearish;

            return GestureDetector(
              onTap: () {
                setState(() {
                  _selectedZone = isSelected ? null : z;
                  if (!isSelected) {
                    _chartMode = 'ZONA';
                  }
                });
                if (!isSelected && _scrollController.hasClients) {
                  _scrollController.animateTo(
                    0,
                    duration: const Duration(milliseconds: 320),
                    curve: Curves.easeOutCubic,
                  );
                }
              },
              child: AnimatedContainer(
                duration: const Duration(milliseconds: 160),
                margin: const EdgeInsets.only(bottom: 10),
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: isSelected
                      ? sideColor.withValues(alpha: 0.12)
                      : (isRunning
                          ? pipsColor.withValues(alpha: 0.05)
                          : AppColors.surfaceInset),
                  borderRadius: BorderRadius.circular(14),
                  border: Border.all(
                    color: isSelected
                        ? sideColor
                        : (isRunning
                            ? pipsColor.withValues(alpha: 0.45)
                            : sideColor.withValues(alpha: 0.25)),
                    width: isSelected ? 1.3 : (isRunning ? 1.1 : 0.8),
                  ),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Expanded(
                          child: Wrap(
                            spacing: 6,
                            runSpacing: 5,
                            crossAxisAlignment: WrapCrossAlignment.center,
                            children: [
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3),
                                decoration: BoxDecoration(
                                  color: sideColor.withValues(alpha: 0.16),
                                  borderRadius: BorderRadius.circular(6),
                                ),
                                child: Text(
                                  '${z.action} ${z.executionType}',
                                  style: TextStyle(
                                    color: sideColor,
                                    fontSize: 10.5,
                                    fontWeight: FontWeight.w800,
                                  ),
                                ),
                              ),
                              Container(
                                padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3),
                                decoration: BoxDecoration(
                                  color: statusColor.withValues(alpha: 0.14),
                                  borderRadius: BorderRadius.circular(6),
                                  border: Border.all(color: statusColor.withValues(alpha: 0.40), width: 0.7),
                                ),
                                child: Text(
                                  z.status == 'UJI ZONA' ? 'UJI ZONA • TUNGGU CLOSE' : z.status,
                                  style: TextStyle(
                                    color: statusColor,
                                    fontSize: 9.5,
                                    fontWeight: FontWeight.w800,
                                  ),
                                ),
                              ),
                              if (z.isLocked)
                                Container(
                                  padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 3),
                                  decoration: BoxDecoration(
                                    color: AppColors.cyan.withValues(alpha: 0.12),
                                    borderRadius: BorderRadius.circular(6),
                                    border: Border.all(color: AppColors.cyan.withValues(alpha: 0.35), width: 0.7),
                                  ),
                                  child: const Text(
                                    'PATEN',
                                    style: TextStyle(
                                      color: AppColors.cyan,
                                      fontSize: 9,
                                      fontWeight: FontWeight.w800,
                                    ),
                                  ),
                                ),
                            ],
                          ),
                        ),
                        const SizedBox(width: 8),
                        Text(
                          'Q=${z.score}/100 • ${z.rrr}',
                          textAlign: TextAlign.right,
                          style: const TextStyle(
                            color: AppColors.gold,
                            fontSize: 10.5,
                            fontWeight: FontWeight.w800,
                            fontFamily: 'DMSans',
                          ),
                        ),
                      ],
                    ),
                    if (isRunning) ...[
                      const SizedBox(height: 8),
                      Container(
                        width: double.infinity,
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 7),
                        decoration: BoxDecoration(
                          color: pipsColor.withValues(alpha: 0.12),
                          borderRadius: BorderRadius.circular(9),
                          border: Border.all(color: pipsColor.withValues(alpha: 0.38), width: 0.8),
                        ),
                        child: Wrap(
                          spacing: 8,
                          runSpacing: 4,
                          crossAxisAlignment: WrapCrossAlignment.center,
                          alignment: WrapAlignment.spaceBetween,
                          children: [
                            Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Icon(LucideIcons.activity, size: 13, color: pipsColor),
                                const SizedBox(width: 6),
                                Text(
                                  'RUNNING ${livePips >= 0 ? '+' : ''}${livePips.toStringAsFixed(1)} pips',
                                  style: TextStyle(
                                    color: pipsColor,
                                    fontSize: 11.5,
                                    fontWeight: FontWeight.w800,
                                    fontFamily: 'DMSans',
                                    fontFeatures: const [FontFeature.tabularFigures()],
                                  ),
                                ),
                                if (z.isTp1Hit) ...[
                                  const SizedBox(width: 6),
                                  Container(
                                    padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 1.5),
                                    decoration: BoxDecoration(
                                      color: const Color(0xFF10B981).withValues(alpha: 0.18),
                                      borderRadius: BorderRadius.circular(5),
                                    ),
                                    child: const Text(
                                      'TP1 HIT • SL→BEP+5p',
                                      style: TextStyle(
                                        color: Color(0xFF10B981),
                                        fontSize: 9,
                                        fontWeight: FontWeight.w800,
                                      ),
                                    ),
                                  ),
                                ],
                              ],
                            ),
                            Text(
                              'Peak +${livePeak.toStringAsFixed(1)}p${z.filledAtWib != null ? ' • ${z.filledAtWib}' : ''}',
                              style: const TextStyle(
                                color: AppColors.textSecondary,
                                fontSize: 9.5,
                                fontWeight: FontWeight.w700,
                                fontFamily: 'DMSans',
                                fontFeatures: [FontFeature.tabularFigures()],
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                    const SizedBox(height: 8),
                    Wrap(
                      spacing: 5,
                      runSpacing: 5,
                      children: z.methods
                          .map(
                            (m) => Container(
                              padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
                              decoration: BoxDecoration(
                                color: Colors.white.withValues(alpha: 0.05),
                                borderRadius: BorderRadius.circular(5),
                                border: Border.all(color: AppColors.borderSubtle),
                              ),
                              child: Text(
                                m,
                                style: const TextStyle(
                                  color: AppColors.textSecondary,
                                  fontSize: 9.5,
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                            ),
                          )
                          .toList(),
                    ),
                    const SizedBox(height: 8),
                    Row(
                      children: [
                        Expanded(child: _buildZoneLevelCol('ENTRY', '\$${z.entryPrice.toStringAsFixed(2)}', AppColors.gold)),
                        const SizedBox(width: 4),
                        Expanded(child: _buildZoneLevelCol('SL (-${z.riskPips.toStringAsFixed(0)}p)', '\$${z.stopLoss.toStringAsFixed(2)}', AppColors.bearish)),
                        const SizedBox(width: 4),
                        Expanded(child: _buildZoneLevelCol('TP1 (+${z.rewardTp1Pips.toStringAsFixed(0)}p)', '\$${z.takeProfit1.toStringAsFixed(2)}', AppColors.bullish)),
                        const SizedBox(width: 4),
                        Expanded(child: _buildZoneLevelCol('TP2 (+${z.rewardTp2Pips.toStringAsFixed(0)}p)', '\$${z.takeProfit2.toStringAsFixed(2)}', const Color(0xFF10B981))),
                      ],
                    ),
                    const SizedBox(height: 8),
                    Text(
                      z.technicalAnalysis,
                      style: const TextStyle(
                        color: AppColors.textSecondary,
                        fontSize: 11,
                        height: 1.35,
                      ),
                    ),
                    if (!isRunning && z.isLocked) ...[
                      const SizedBox(height: 6),
                      Text(
                        'Terkunci${z.lockedAtWib != null ? ' ${z.lockedAtWib}' : ''} • Jarak ${liveDist.toStringAsFixed(0)}p ke Entry • Ganti hanya jika kena SL / TP2',
                        style: const TextStyle(
                          color: AppColors.textMuted,
                          fontSize: 9.5,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ],
                    if (isSelected) ...[
                      const SizedBox(height: 6),
                      const Text(
                        '✓ Ditampilkan di Chart TV Zona AI & Pine Script v5 (ketuk lagi untuk reset)',
                        style: TextStyle(
                          color: AppColors.cyan,
                          fontSize: 10,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                    ],
                  ],
                ),
              ),
            );
          }),
        ],
      ),
    );
  }

  Widget _buildZoneLevelCol(String label, String value, Color col) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
          style: const TextStyle(color: AppColors.textMuted, fontSize: 9.5, fontWeight: FontWeight.w600),
        ),
        const SizedBox(height: 2),
        FittedBox(
          fit: BoxFit.scaleDown,
          alignment: Alignment.centerLeft,
          child: Text(
            value,
            style: TextStyle(
              color: col,
              fontSize: 11.5,
              fontWeight: FontWeight.w800,
              fontFamily: 'DMSans',
              fontFeatures: const [FontFeature.tabularFigures()],
            ),
          ),
        ),
      ],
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
          _buildZoneRow('Pivot P / S1 / R1',
              'P ${ind.pivotP?.toStringAsFixed(1) ?? '-'} | S1 ${ind.pivotS1?.toStringAsFixed(1) ?? '-'} | R1 ${ind.pivotR1?.toStringAsFixed(1) ?? '-'}', AppColors.cyan),
          const Divider(height: 14, color: AppColors.borderSubtle),
          _buildZoneRow('BB(20,2) & Stoch',
              'BB ${ind.bbLower?.toStringAsFixed(1) ?? '-'}–${ind.bbUpper?.toStringAsFixed(1) ?? '-'} (${ind.bbPosition}) • Stoch ${ind.stochK?.toStringAsFixed(0) ?? '-'} (${ind.stochSignal})', AppColors.textPrimary),
          const Divider(height: 14, color: AppColors.borderSubtle),
          _buildZoneRow('Chart Pattern', '${ind.chartPatternName} (${ind.chartPatternBias})', AppColors.gold),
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
