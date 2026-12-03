import 'dart:math';
import '../../data/models/technical_indicators_model.dart';
import '../../data/models/trade_setup_model.dart';

class PineScriptGenerator {
  static String generate({
    required String symbol,
    required String timeframe,
    TechnicalIndicatorsModel? indicators,
    TradeSetupModel? tradeSetup,
    AnalyzedZoneEntry? selectedZone,
  }) {
    final tfSec = _timeframeSeconds(timeframe);
    final nowSec = DateTime.now().toUtc().millisecondsSinceEpoch ~/ 1000;

    int barsBackFromTs(int? ts, int fallback) {
      if (ts == null || ts <= 0) return fallback;
      final diffBars = ((nowSec - ts) / tfSec).round();
      return max(4, min(115, diffBars));
    }

    String cleanTxt(String s) => s.replaceAll('"', "'").replaceAll('\n', ' ').trim();

    final buf = StringBuffer();
    buf.writeln('//@version=5');
    buf.writeln(
        'indicator("XAU/USD Radar — Multi-Teknikal ($timeframe)", overlay=true, max_boxes_count=40, max_lines_count=60, max_labels_count=40)');
    buf.writeln('');
    buf.writeln('// === Opsi Tampilan Indikator Live ===');
    buf.writeln('showEma   = input.bool(true,  "EMA 9 / 21 / 50", group="Indikator Live")');
    buf.writeln('showBB    = input.bool(true,  "Bollinger Bands (20, 2)", group="Indikator Live")');
    buf.writeln('showVwap  = input.bool(true,  "Session VWAP", group="Indikator Live")');
    buf.writeln('showPiv   = input.bool(true,  "Classic Pivot (P/S1/R1)", group="Zona & Level AI")');
    buf.writeln('showSmc   = input.bool(true,  "SMC BOS/MSS/IDM & EQL/BSL", group="Zona & Level AI")');
    buf.writeln('showZones = input.bool(true,  "Order Block / FVG / SNR / OTE", group="Zona & Level AI")');
    buf.writeln('showSetup = input.bool(true,  "Setup Entry / SL / TP AI", group="Zona & Level AI")');
    buf.writeln('');
    buf.writeln('// === Plot Indikator Teknikal Real-Time ===');
    buf.writeln('plot(showEma ? ta.ema(close, 9)  : na, "EMA 9",  color=color.new(#F3C978, 0), linewidth=1)');
    buf.writeln('plot(showEma ? ta.ema(close, 21) : na, "EMA 21", color=color.new(#38BDF8, 0), linewidth=1)');
    buf.writeln('plot(showEma ? ta.ema(close, 50) : na, "EMA 50", color=color.new(#A78BFA, 35), linewidth=1)');
    buf.writeln('[bbMid, bbUp, bbLo] = ta.bb(close, 20, 2.0)');
    buf.writeln('pBbU = plot(showBB ? bbUp  : na, "BB Upper", color=color.new(#38BDF8, 55))');
    buf.writeln('pBbM = plot(showBB ? bbMid : na, "BB Mid",   color=color.new(#94A3B8, 70))');
    buf.writeln('pBbL = plot(showBB ? bbLo  : na, "BB Lower", color=color.new(#38BDF8, 55))');
    buf.writeln('fill(pBbU, pBbL, color=showBB ? color.new(#38BDF8, 92) : na, title="BB Channel")');
    buf.writeln('plot(showVwap ? ta.vwap(hlc3) : na, "VWAP", color=color.new(#C084FC, 15), linewidth=2)');
    buf.writeln('');
    buf.writeln('// === Helper Gambar Zona & Bracket dari Radar AI ===');
    buf.writeln('var box[]   _zBoxes  = array.new_box()');
    buf.writeln('var line[]  _zLines  = array.new_line()');
    buf.writeln('var label[] _zLabels = array.new_label()');
    buf.writeln('');
    buf.writeln('f_box(float hi, float lo, int bBack, int fFwd, string txt, color bgC, color bdC, color txtC) =>');
    buf.writeln('    bx = box.new(bar_index - bBack, hi, bar_index + fFwd, lo, bgcolor=bgC, border_color=bdC, border_width=1, text=txt, text_color=txtC, text_size=size.small)');
    buf.writeln('    array.push(_zBoxes, bx)');
    buf.writeln('');
    buf.writeln('f_line(float px, int bFrom, int bTo, string txt, color lc, string st, bool lblUp) =>');
    buf.writeln('    ln = line.new(bar_index - bFrom, px, bar_index - bTo, px, color=lc, width=1, style=st)');
    buf.writeln('    array.push(_zLines, ln)');
    buf.writeln('    midX = math.round((bar_index - bFrom + bar_index - bTo) / 2)');
    buf.writeln('    lb = label.new(midX, px, txt, color=color.new(#000000, 100), textcolor=lc, style=lblUp ? label.style_label_down : label.style_label_up, size=size.small)');
    buf.writeln('    array.push(_zLabels, lb)');
    buf.writeln('');
    buf.writeln('if barstate.islast');
    buf.writeln('    while array.size(_zBoxes) > 0');
    buf.writeln('        box.delete(array.pop(_zBoxes))');
    buf.writeln('    while array.size(_zLines) > 0');
    buf.writeln('        line.delete(array.pop(_zLines))');
    buf.writeln('    while array.size(_zLabels) > 0');
    buf.writeln('        label.delete(array.pop(_zLabels))');

    if (indicators != null) {
      // Classic Pivots
      if (indicators.pivotP != null || indicators.pivotS1 != null || indicators.pivotR1 != null) {
        buf.writeln('');
        buf.writeln('    if showPiv');
        if (indicators.pivotR1 != null) {
          buf.writeln(
              '        f_line(${indicators.pivotR1!.toStringAsFixed(2)}, 26, -6, "Pivot R1", color.new(#FB923C, 20), line.style_dashed, true)');
        }
        if (indicators.pivotP != null) {
          buf.writeln(
              '        f_line(${indicators.pivotP!.toStringAsFixed(2)}, 26, -6, "Pivot P", color.new(#F3C978, 25), line.style_dotted, true)');
        }
        if (indicators.pivotS1 != null) {
          buf.writeln(
              '        f_line(${indicators.pivotS1!.toStringAsFixed(2)}, 26, -6, "Pivot S1", color.new(#38BDF8, 20), line.style_dashed, false)');
        }
      }

      // Zones: Order Blocks, FVGs, SNR, Fib OTE
      buf.writeln('');
      buf.writeln('    if showZones');
      for (final ob in indicators.bullishObs.take(2)) {
        final back = barsBackFromTs(ob.startTs, 28);
        buf.writeln(
            '        f_box(${ob.high.toStringAsFixed(2)}, ${ob.low.toStringAsFixed(2)}, $back, 6, "BULL OB", color.new(#2563EB, 80), color.new(#3B82F6, 35), color.white)');
      }
      for (final ob in indicators.bearishObs.take(2)) {
        final back = barsBackFromTs(ob.startTs, 28);
        buf.writeln(
            '        f_box(${ob.high.toStringAsFixed(2)}, ${ob.low.toStringAsFixed(2)}, $back, 6, "BEAR OB", color.new(#EF4444, 82), color.new(#EF4444, 35), color.white)');
      }
      for (final fvg in indicators.bullishFvgs.take(1)) {
        final back = barsBackFromTs(fvg.startTs, 20);
        buf.writeln(
            '        f_box(${fvg.high.toStringAsFixed(2)}, ${fvg.low.toStringAsFixed(2)}, $back, 5, "BULL FVG", color.new(#22D3EE, 86), color.new(#22D3EE, 40), #22D3EE)');
      }
      for (final fvg in indicators.bearishFvgs.take(1)) {
        final back = barsBackFromTs(fvg.startTs, 20);
        buf.writeln(
            '        f_box(${fvg.high.toStringAsFixed(2)}, ${fvg.low.toStringAsFixed(2)}, $back, 5, "BEAR FVG", color.new(#E879F9, 86), color.new(#E879F9, 40), #E879F9)');
      }
      for (final z in indicators.demandZones.take(2)) {
        final back = barsBackFromTs(z.startTs, 36);
        final lbl = cleanTxt(z.zoneType.toUpperCase().contains('RBS') ? 'FLIP RBS' : 'SNR DEMAND');
        buf.writeln(
            '        f_box(${z.high.toStringAsFixed(2)}, ${z.low.toStringAsFixed(2)}, $back, 4, "$lbl", color.new(#10B981, 86), color.new(#10B981, 45), #34D399)');
      }
      for (final z in indicators.supplyZones.take(2)) {
        final back = barsBackFromTs(z.startTs, 36);
        final lbl = cleanTxt(z.zoneType.toUpperCase().contains('SBR') ? 'FLIP SBR' : 'SNR SUPPLY');
        buf.writeln(
            '        f_box(${z.high.toStringAsFixed(2)}, ${z.low.toStringAsFixed(2)}, $back, 4, "$lbl", color.new(#F97316, 86), color.new(#F97316, 45), #FB923C)');
      }
      final ote = indicators.trendDirection == 'BEARISH' && indicators.bearishOte != null
          ? indicators.bearishOte
          : indicators.bullishOte;
      if (ote != null) {
        final back = barsBackFromTs(ote.startTs, 35);
        buf.writeln(
            '        f_box(${ote.high.toStringAsFixed(2)}, ${ote.low.toStringAsFixed(2)}, $back, 4, "FIB OTE", color.new(#F59E0B, 88), color.new(#F59E0B, 45), #F3C978)');
      }

      // SMC & Liquidity Brackets
      final allBrackets = [
        ...indicators.smcEvents,
        ...indicators.liquidityBrackets,
      ];
      if (allBrackets.isNotEmpty) {
        buf.writeln('');
        buf.writeln('    if showSmc');
        for (final b in allBrackets.take(10)) {
          final bFrom = barsBackFromTs(b.fromTs, 30);
          final bTo = b.extendRight ? -5 : max(-4, min(bFrom - 2, barsBackFromTs(b.toTs, 5)));
          final col = b.bias == 'BULLISH' ? 'color.new(#38BDF8, 10)' : 'color.new(#FB7185, 10)';
          final up = b.side != 'below' ? 'true' : 'false';
          buf.writeln(
              '        f_line(${b.price.toStringAsFixed(2)}, $bFrom, $bTo, "${cleanTxt(b.type)}", $col, line.style_solid, $up)');
        }
      }
    }

    // Active Entry / SL / TP Position Tool (selectedZone takes priority if user tapped one!)
    final double entryP = selectedZone?.entryPrice ?? tradeSetup?.entryPrice ?? 0.0;
    final double slP = selectedZone?.stopLoss ?? tradeSetup?.stopLoss ?? 0.0;
    final double tp1P = selectedZone?.takeProfit1 ?? tradeSetup?.takeProfit1 ?? 0.0;
    final double tp2P = selectedZone?.takeProfit2 ?? tradeSetup?.takeProfit2 ?? tp1P;
    final double riskP = selectedZone?.riskPips ?? tradeSetup?.riskPips ?? 40.0;
    final double rw2P = selectedZone?.rewardTp2Pips ?? tradeSetup?.rewardTp2Pips ?? 110.0;
    final String act = selectedZone?.action ?? tradeSetup?.action ?? 'WAIT';

    if (entryP > 0 && slP > 0 && act != 'WAIT') {
      buf.writeln('');
      buf.writeln('    if showSetup');
      if (tp2P > 0) {
        final rwHi = max(entryP, tp2P);
        final rwLo = min(entryP, tp2P);
        buf.writeln(
            '        f_box(${rwHi.toStringAsFixed(2)}, ${rwLo.toStringAsFixed(2)}, 4, 8, "TARGET +${rw2P.toStringAsFixed(0)}p", color.new(#06B6D4, 78), color.new(#06B6D4, 20), color.white)');
      }
      final rkHi = max(entryP, slP);
      final rkLo = min(entryP, slP);
      buf.writeln(
          '        f_box(${rkHi.toStringAsFixed(2)}, ${rkLo.toStringAsFixed(2)}, 4, 8, "RISK -${riskP.toStringAsFixed(0)}p", color.new(#EF4444, 78), color.new(#EF4444, 20), color.white)');
      buf.writeln(
          '        f_line(${entryP.toStringAsFixed(2)}, 4, -8, "ENTRY $act @ ${entryP.toStringAsFixed(2)}", #F3C978, line.style_solid, true)');
      if (tp1P > 0) {
        buf.writeln(
            '        f_line(${tp1P.toStringAsFixed(2)}, 4, -8, "TP1 @ ${tp1P.toStringAsFixed(2)}", #34D399, line.style_dashed, true)');
      }
    }

    return buf.toString();
  }

  static int _timeframeSeconds(String tf) {
    switch (tf.toLowerCase()) {
      case '1m':
        return 60;
      case '5m':
        return 300;
      case '15m':
        return 900;
      case '30m':
        return 1800;
      case '1h':
        return 3600;
      case '4h':
        return 14400;
      case '1d':
      case 'd':
        return 86400;
      default:
        return 900;
    }
  }
}
