import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';
import '../../core/constants/app_colors.dart';
import '../../core/utils/external_url.dart';
import '../../core/utils/pine_script_generator.dart';
import '../../data/models/technical_indicators_model.dart';
import '../../data/models/trade_setup_model.dart';
import 'tradingview_embed.dart' as tv_embed;

class TradingViewChartWidget extends StatefulWidget {
  final String symbol;
  final String activeTimeframe;
  final ValueChanged<String>? onTimeframeChanged;
  final TechnicalIndicatorsModel? indicators;
  final TradeSetupModel? tradeSetup;
  final AnalyzedZoneEntry? selectedZone;
  final VoidCallback? onSwitchToZoneChart;

  const TradingViewChartWidget({
    super.key,
    this.symbol = 'FOREXCOM:XAUUSD',
    this.activeTimeframe = '1h',
    this.onTimeframeChanged,
    this.indicators,
    this.tradeSetup,
    this.selectedZone,
    this.onSwitchToZoneChart,
  });

  @override
  State<TradingViewChartWidget> createState() => _TradingViewChartWidgetState();
}

class _TradingViewChartWidgetState extends State<TradingViewChartWidget> {
  late String _currentTimeframe;
  final List<String> _timeframes = ['1m', '5m', '15m', '30m', '1h', '4h', '1D'];

  @override
  void initState() {
    super.initState();
    _currentTimeframe = widget.activeTimeframe;
  }

  @override
  void didUpdateWidget(covariant TradingViewChartWidget oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.activeTimeframe != widget.activeTimeframe) {
      _currentTimeframe = widget.activeTimeframe;
    }
  }

  void _setTimeframe(String tf) {
    if (_currentTimeframe != tf) {
      setState(() {
        _currentTimeframe = tf;
      });
      widget.onTimeframeChanged?.call(tf);
    }
  }

  void _openPineScriptModal(BuildContext context) {
    final code = PineScriptGenerator.generate(
      symbol: widget.symbol,
      timeframe: _currentTimeframe,
      indicators: widget.indicators,
      tradeSetup: widget.tradeSetup,
      selectedZone: widget.selectedZone,
    );
    bool copied = false;

    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: const Color(0xFF0E121B),
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(22)),
      ),
      builder: (sheetCtx) {
        return StatefulBuilder(
          builder: (ctx, setModalState) {
            return SafeArea(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(16, 14, 16, 16),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Center(
                      child: Container(
                        width: 40,
                        height: 4,
                        decoration: BoxDecoration(
                          color: Colors.white.withValues(alpha: 0.2),
                          borderRadius: BorderRadius.circular(4),
                        ),
                      ),
                    ),
                    const SizedBox(height: 12),
                    Row(
                      children: [
                        const Icon(LucideIcons.codeXml, color: AppColors.gold, size: 18),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            'Pine Script v5 (${_currentTimeframe.toUpperCase()})',
                            style: const TextStyle(
                              color: AppColors.textPrimary,
                              fontSize: 15,
                              fontWeight: FontWeight.w800,
                            ),
                          ),
                        ),
                        IconButton(
                          onPressed: () => Navigator.of(sheetCtx).pop(),
                          icon: const Icon(LucideIcons.x, color: AppColors.textMuted, size: 18),
                          visualDensity: VisualDensity.compact,
                        ),
                      ],
                    ),
                    Container(
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(
                        color: AppColors.gold.withValues(alpha: 0.10),
                        borderRadius: BorderRadius.circular(10),
                        border: Border.all(color: AppColors.gold.withValues(alpha: 0.35)),
                      ),
                      child: const Text(
                        'Catatan penting: Widget TradingView di halaman ini adalah embed gratis tanpa menu Pine Editor. Klik "1. Salin Pine Script v5", lalu klik "2. Buka tradingview.com ↗" dan paste ke tab Pine Editor di bagian bawah chart asli. Untuk melihat OB/BOS/MSS/Entry AI langsung di sini tanpa copy-paste, pilih tab "TV Zona AI".',
                        style: TextStyle(color: AppColors.textSecondary, fontSize: 11, height: 1.38),
                      ),
                    ),
                    const SizedBox(height: 10),
                    Row(
                      children: [
                        Expanded(
                          child: ElevatedButton.icon(
                            style: ElevatedButton.styleFrom(
                              backgroundColor: copied ? AppColors.bullish : AppColors.gold,
                              foregroundColor: const Color(0xFF0B0E14),
                              padding: const EdgeInsets.symmetric(vertical: 11),
                              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(11)),
                            ),
                            onPressed: () async {
                              await Clipboard.setData(ClipboardData(text: code));
                              setModalState(() => copied = true);
                            },
                            icon: Icon(copied ? LucideIcons.check : LucideIcons.copy, size: 15),
                            label: Text(
                              copied ? 'Tersalin!' : '1. Salin Pine v5',
                              style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 12),
                            ),
                          ),
                        ),
                        const SizedBox(width: 8),
                        Expanded(
                          child: OutlinedButton.icon(
                            style: OutlinedButton.styleFrom(
                              foregroundColor: AppColors.cyan,
                              side: BorderSide(color: AppColors.cyan.withValues(alpha: 0.60)),
                              padding: const EdgeInsets.symmetric(vertical: 11),
                              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(11)),
                            ),
                            onPressed: () {
                              openExternalUrl(
                                'https://www.tradingview.com/chart/?symbol=${Uri.encodeComponent(widget.symbol)}',
                              );
                            },
                            icon: const Icon(LucideIcons.externalLink, size: 14),
                            label: const Text(
                              '2. tradingview.com',
                              style: TextStyle(fontWeight: FontWeight.w800, fontSize: 12),
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    ConstrainedBox(
                      constraints: BoxConstraints(
                        maxHeight: MediaQuery.of(ctx).size.height * 0.34,
                      ),
                      child: Container(
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: const Color(0xFF07090F),
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(color: Colors.white.withValues(alpha: 0.08)),
                        ),
                        child: SingleChildScrollView(
                          child: SelectableText(
                            code,
                            style: const TextStyle(
                              color: Color(0xFFBAE6FD),
                              fontSize: 10.5,
                              fontFamily: 'monospace',
                              height: 1.35,
                            ),
                          ),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            );
          },
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      decoration: BoxDecoration(
        color: const Color(0xFF131722),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: Colors.white.withValues(alpha: 0.12)),
        boxShadow: [
          BoxShadow(
            color: Colors.black.withValues(alpha: 0.45),
            blurRadius: 20,
            offset: const Offset(0, 8),
          ),
        ],
      ),
      clipBehavior: Clip.antiAlias,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Header Bar
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
            decoration: BoxDecoration(
              color: const Color(0xFF1C2030),
              border: Border(
                bottom: BorderSide(color: Colors.white.withValues(alpha: 0.08)),
              ),
            ),
            child: Row(
              children: [
                // Symbol Badge
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                  decoration: BoxDecoration(
                    color: AppColors.primary.withValues(alpha: 0.15),
                    borderRadius: BorderRadius.circular(6),
                    border: Border.all(color: AppColors.primary.withValues(alpha: 0.4)),
                  ),
                  child: const Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(LucideIcons.chartColumn, size: 13, color: AppColors.primary),
                      SizedBox(width: 5),
                      Text(
                        'XAU/USD',
                        style: TextStyle(
                          color: AppColors.primary,
                          fontSize: 12,
                          fontWeight: FontWeight.w800,
                          letterSpacing: 0.5,
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 8),

                // Source indicator (FOREX.com)
                Flexible(
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3.5),
                    decoration: BoxDecoration(
                      color: const Color(0x2010B981),
                      borderRadius: BorderRadius.circular(6),
                      border: Border.all(color: const Color(0x6010B981)),
                    ),
                    child: const Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(Icons.circle, size: 7, color: Color(0xFF10B981)),
                        SizedBox(width: 4),
                        Flexible(
                          child: Text(
                            'FOREX.com • Gold Spot',
                            style: TextStyle(
                              color: Color(0xFF10B981),
                              fontSize: 10,
                              fontWeight: FontWeight.w700,
                            ),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(width: 6),
                InkWell(
                  onTap: () => _openPineScriptModal(context),
                  borderRadius: BorderRadius.circular(7),
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                    decoration: BoxDecoration(
                      color: AppColors.gold.withValues(alpha: 0.16),
                      borderRadius: BorderRadius.circular(7),
                      border: Border.all(color: AppColors.gold.withValues(alpha: 0.45), width: 0.9),
                    ),
                    child: const Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Icon(LucideIcons.codeXml, size: 11.5, color: AppColors.gold),
                        SizedBox(width: 4),
                        Text(
                          'Pine Script',
                          style: TextStyle(
                            color: AppColors.gold,
                            fontSize: 10,
                            fontWeight: FontWeight.w800,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),

          // Timeframe Ribbon
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
            color: const Color(0xFF161A25),
            child: Row(
              children: [
                const Text(
                  'TF:',
                  style: TextStyle(color: AppColors.textMuted, fontSize: 11, fontWeight: FontWeight.bold),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: SingleChildScrollView(
                    scrollDirection: Axis.horizontal,
                    child: Row(
                      children: _timeframes.map((tf) {
                        final isSelected = _currentTimeframe == tf;
                        return Padding(
                          padding: const EdgeInsets.only(right: 6),
                          child: InkWell(
                            onTap: () => _setTimeframe(tf),
                            borderRadius: BorderRadius.circular(6),
                            child: AnimatedContainer(
                              duration: const Duration(milliseconds: 150),
                              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                              decoration: BoxDecoration(
                                color: isSelected
                                    ? AppColors.primary.withValues(alpha: 0.25)
                                    : Colors.white.withValues(alpha: 0.04),
                                borderRadius: BorderRadius.circular(6),
                                border: Border.all(
                                  color: isSelected ? AppColors.primary : Colors.white.withValues(alpha: 0.08),
                                  width: 1,
                                ),
                              ),
                              child: Text(
                                tf,
                                style: TextStyle(
                                  color: isSelected ? Colors.white : AppColors.textMuted,
                                  fontSize: 11,
                                  fontWeight: isSelected ? FontWeight.w800 : FontWeight.w500,
                                ),
                              ),
                            ),
                          ),
                        );
                      }).toList(),
                    ),
                  ),
                ),
                const SizedBox(width: 4),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2.5),
                  decoration: BoxDecoration(
                    color: AppColors.gold.withValues(alpha: 0.14),
                    borderRadius: BorderRadius.circular(5),
                    border: Border.all(color: AppColors.gold.withValues(alpha: 0.35), width: 0.8),
                  ),
                  child: const Text(
                    'EMA • Bollinger • MACD',
                    style: TextStyle(
                      color: AppColors.gold,
                      fontSize: 9.5,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
              ],
            ),
          ),

          // TradingView Embedded Chart
          SizedBox(
            height: 490,
            width: double.infinity,
            key: ValueKey('tv-${widget.symbol}-$_currentTimeframe'),
            child: tv_embed.buildTradingViewWidget(
              symbol: widget.symbol,
              interval: _currentTimeframe,
              height: 490,
            ),
          ),

          if (widget.onSwitchToZoneChart != null)
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
              decoration: BoxDecoration(
                color: const Color(0xFF161A25),
                border: Border(
                  top: BorderSide(color: Colors.white.withValues(alpha: 0.08)),
                ),
              ),
              child: Row(
                children: [
                  const Expanded(
                    child: Text(
                      'Zona OB / BOS / MSS / Entry AI digambar otomatis di tab TV Zona AI.',
                      style: TextStyle(color: AppColors.textMuted, fontSize: 10.5),
                    ),
                  ),
                  const SizedBox(width: 8),
                  InkWell(
                    onTap: widget.onSwitchToZoneChart,
                    borderRadius: BorderRadius.circular(6),
                    child: Container(
                      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                      decoration: BoxDecoration(
                        color: AppColors.gold.withValues(alpha: 0.15),
                        borderRadius: BorderRadius.circular(6),
                        border: Border.all(color: AppColors.gold.withValues(alpha: 0.4)),
                      ),
                      child: const Text(
                        'Lihat TV Zona AI →',
                        style: TextStyle(
                          color: AppColors.gold,
                          fontSize: 10,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                    ),
                  ),
                ],
              ),
            ),
        ],
      ),
    );
  }
}
