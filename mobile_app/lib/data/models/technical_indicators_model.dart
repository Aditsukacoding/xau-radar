class ChartZoneItem {
  final double low;
  final double high;
  final double price;
  final String zoneType;
  final String label;
  final int touches;
  final int rejections;
  final double distancePips;
  final int? startTs;

  const ChartZoneItem({
    required this.low,
    required this.high,
    required this.price,
    required this.zoneType,
    required this.label,
    this.touches = 1,
    this.rejections = 0,
    this.distancePips = 0.0,
    this.startTs,
  });

  factory ChartZoneItem.fromJson(Map<String, dynamic> json, {String defaultLabel = 'ZONA'}) {
    final p = (json['price'] as num?)?.toDouble() ?? 0.0;
    final l = (json['low'] as num?)?.toDouble() ?? (p - 0.6);
    final h = (json['high'] as num?)?.toDouble() ?? (p + 0.6);
    final zType = json['zone_type']?.toString() ?? defaultLabel;
    return ChartZoneItem(
      low: l <= h ? l : h,
      high: h >= l ? h : l,
      price: p > 0 ? p : (l + h) / 2.0,
      zoneType: zType,
      label: defaultLabel,
      touches: (json['touches'] as num?)?.toInt() ?? 1,
      rejections: (json['rejections'] as num?)?.toInt() ?? 0,
      distancePips: (json['distance_pips'] as num?)?.toDouble() ?? 0.0,
      startTs: (json['start_ts'] as num?)?.toInt(),
    );
  }
}

class ChartBracketItem {
  final String type; // BOS, MSS, IDM, EQL, EQH, BUY SIDE LIQUIDITY, SELL SIDE LIQUIDITY
  final String bias; // BULLISH, BEARISH
  final double price;
  final int fromTs;
  final int toTs;
  final String side; // above | below
  final bool extendRight;

  const ChartBracketItem({
    required this.type,
    required this.bias,
    required this.price,
    required this.fromTs,
    required this.toTs,
    this.side = 'above',
    this.extendRight = false,
  });

  factory ChartBracketItem.fromJson(Map<String, dynamic> json) {
    return ChartBracketItem(
      type: json['type']?.toString() ?? 'BOS',
      bias: json['bias']?.toString() ?? 'BULLISH',
      price: (json['price'] as num?)?.toDouble() ?? 0.0,
      fromTs: (json['from_ts'] as num?)?.toInt() ?? 0,
      toTs: (json['to_ts'] as num?)?.toInt() ?? 0,
      side: json['side']?.toString() ?? 'above',
      extendRight: json['extend_right'] == true,
    );
  }
}

class AnalyzedZoneEntry {
  final int? id;
  final bool isLocked;
  final String lockStatus;
  final String action; // BUY | SELL
  final String executionType; // INSTANT | LIMIT
  final String status; // RUNNING | RUNNING TP1 | ENTRY NOW | SIAP LIMIT | PANTAU
  final double price;
  final double low;
  final double high;
  final double entryPrice;
  final double stopLoss;
  final double takeProfit1;
  final double takeProfit2;
  final double riskPips;
  final double rewardTp1Pips;
  final double rewardTp2Pips;
  final String rrr;
  final double distancePips;
  final int score;
  final double floatingPips;
  final double maxFavorablePips;
  final String? lockedAtWib;
  final String? filledAtWib;
  final List<String> methods;
  final List<String> confirmations;
  final String technicalAnalysis;
  final int? startTs;

  const AnalyzedZoneEntry({
    this.id,
    this.isLocked = false,
    this.lockStatus = '',
    required this.action,
    required this.executionType,
    required this.status,
    required this.price,
    required this.low,
    required this.high,
    required this.entryPrice,
    required this.stopLoss,
    required this.takeProfit1,
    required this.takeProfit2,
    required this.riskPips,
    required this.rewardTp1Pips,
    required this.rewardTp2Pips,
    required this.rrr,
    required this.distancePips,
    required this.score,
    this.floatingPips = 0.0,
    this.maxFavorablePips = 0.0,
    this.lockedAtWib,
    this.filledAtWib,
    this.methods = const [],
    this.confirmations = const [],
    this.technicalAnalysis = '',
    this.startTs,
  });

  bool get isRunning =>
      lockStatus == 'RUNNING' ||
      lockStatus == 'RUNNING_TP1_HIT' ||
      status.startsWith('RUNNING');

  bool get isTp1Hit =>
      lockStatus == 'RUNNING_TP1_HIT' || status.contains('TP1');

  double livePips(double? spotPrice) {
    if (!isRunning) return 0.0;
    if (spotPrice != null && spotPrice > 500 && entryPrice > 0) {
      final raw = action == 'BUY'
          ? (spotPrice - entryPrice) * 10.0
          : (entryPrice - spotPrice) * 10.0;
      return (raw * 10.0).roundToDouble() / 10.0;
    }
    return floatingPips;
  }

  double liveDistancePips(double? spotPrice) {
    if (spotPrice != null && spotPrice > 500 && entryPrice > 0) {
      final raw = (spotPrice - entryPrice).abs() * 10.0;
      return (raw * 10.0).roundToDouble() / 10.0;
    }
    return distancePips;
  }

  factory AnalyzedZoneEntry.fromJson(Map<String, dynamic> json) {
    return AnalyzedZoneEntry(
      id: (json['id'] as num?)?.toInt(),
      isLocked: json['is_locked'] == true,
      lockStatus: json['lock_status']?.toString().toUpperCase() ?? '',
      action: json['action']?.toString().toUpperCase() ?? 'BUY',
      executionType: json['execution_type']?.toString().toUpperCase() ?? 'LIMIT',
      status: json['status']?.toString().toUpperCase() ?? 'SIAP LIMIT',
      price: (json['price'] as num?)?.toDouble() ?? 0.0,
      low: (json['low'] as num?)?.toDouble() ?? 0.0,
      high: (json['high'] as num?)?.toDouble() ?? 0.0,
      entryPrice: (json['entry_price'] as num?)?.toDouble() ?? 0.0,
      stopLoss: (json['stop_loss'] as num?)?.toDouble() ?? 0.0,
      takeProfit1: (json['take_profit_1'] as num?)?.toDouble() ?? 0.0,
      takeProfit2: (json['take_profit_2'] as num?)?.toDouble() ?? 0.0,
      riskPips: (json['risk_pips'] as num?)?.toDouble() ?? 40.0,
      rewardTp1Pips: (json['reward_tp1_pips'] as num?)?.toDouble() ?? 55.0,
      rewardTp2Pips: (json['reward_tp2_pips'] as num?)?.toDouble() ?? 110.0,
      rrr: json['rrr']?.toString() ?? '1 : 2.8',
      distancePips: (json['distance_pips'] as num?)?.toDouble() ?? 0.0,
      score: (json['score'] as num?)?.toInt() ?? 75,
      floatingPips: (json['floating_pips'] as num?)?.toDouble() ?? 0.0,
      maxFavorablePips: (json['max_favorable_pips'] as num?)?.toDouble() ?? 0.0,
      lockedAtWib: json['locked_at_wib']?.toString(),
      filledAtWib: json['filled_at_wib']?.toString(),
      methods: (json['methods'] as List<dynamic>?)?.map((e) => e.toString()).toList() ?? const [],
      confirmations: (json['confirmations'] as List<dynamic>?)?.map((e) => e.toString()).toList() ?? const [],
      technicalAnalysis: json['technical_analysis']?.toString() ?? '',
      startTs: (json['start_ts'] as num?)?.toInt(),
    );
  }
}

class TechnicalIndicatorsModel {
  final String symbol;
  final String timeframe;
  final double latestPrice;
  final double? rsi14;
  final String? rsiCondition;
  final double? sma20;
  final double? sma50;
  final double? sma200;
  final double? ema9;
  final double? ema21;
  final String trendDirection;
  final List<double> supportLevels;
  final List<double> resistanceLevels;
  final String summary;

  // Institutional Multi-Methodology Overlays (SMC, OB, FVG, SNR/Flip, OTE, MMXM, MACD/VWAP)
  final List<ChartZoneItem> bullishObs;
  final List<ChartZoneItem> bearishObs;
  final List<ChartZoneItem> bullishFvgs;
  final List<ChartZoneItem> bearishFvgs;
  final List<ChartZoneItem> demandZones;
  final List<ChartZoneItem> supplyZones;

  final String smcEvent;
  final String smcBias;
  final double? smcBreakLevel;
  final double? smcLastSwingHigh;
  final double? smcLastSwingLow;
  final List<ChartBracketItem> smcEvents;

  final String mmxmModel;
  final String mmxmPhase;
  final String mmxmBias;
  final String mmxmNote;
  final double? mmxmDrawTarget;

  final String rangeZone;
  final double rangePct;
  final double? dealingHigh;
  final double? dealingLow;
  final ChartZoneItem? bullishOte;
  final ChartZoneItem? bearishOte;

  final List<double> bslPools;
  final List<double> sslPools;
  final String sweepSignal;
  final double? sweepPrice;
  final List<ChartBracketItem> liquidityBrackets;

  final String macdBias;
  final double? macdHist;
  final double? vwap;
  final String priceVsVwap;
  final String rsiDivergence;
  final double? psychSupport;
  final double? psychResistance;

  // Classic Pivots, Bollinger Bands, Stochastic, Chart Patterns & Per-Zone Analyzed Entries
  final double? pivotP;
  final double? pivotR1;
  final double? pivotR2;
  final double? pivotS1;
  final double? pivotS2;
  final double? bbUpper;
  final double? bbMiddle;
  final double? bbLower;
  final String bbPosition;
  final double? stochK;
  final double? stochD;
  final String stochSignal;
  final String chartPatternName;
  final String chartPatternBias;
  final String chartPatternNote;
  final List<AnalyzedZoneEntry> analyzedZones;

  TechnicalIndicatorsModel({
    required this.symbol,
    required this.timeframe,
    required this.latestPrice,
    this.rsi14,
    this.rsiCondition,
    this.sma20,
    this.sma50,
    this.sma200,
    this.ema9,
    this.ema21,
    required this.trendDirection,
    required this.supportLevels,
    required this.resistanceLevels,
    required this.summary,
    this.bullishObs = const [],
    this.bearishObs = const [],
    this.bullishFvgs = const [],
    this.bearishFvgs = const [],
    this.demandZones = const [],
    this.supplyZones = const [],
    this.smcEvent = 'CONSOLIDATION',
    this.smcBias = 'SIDEWAYS',
    this.smcBreakLevel,
    this.smcLastSwingHigh,
    this.smcLastSwingLow,
    this.smcEvents = const [],
    this.mmxmModel = 'NEUTRAL',
    this.mmxmPhase = 'CONSOLIDATION_ORIGINAL',
    this.mmxmBias = 'NEUTRAL',
    this.mmxmNote = '',
    this.mmxmDrawTarget,
    this.rangeZone = 'EQUILIBRIUM',
    this.rangePct = 50.0,
    this.dealingHigh,
    this.dealingLow,
    this.bullishOte,
    this.bearishOte,
    this.bslPools = const [],
    this.sslPools = const [],
    this.sweepSignal = 'NONE',
    this.sweepPrice,
    this.liquidityBrackets = const [],
    this.macdBias = 'NEUTRAL',
    this.macdHist,
    this.vwap,
    this.priceVsVwap = 'AT',
    this.rsiDivergence = 'NONE',
    this.psychSupport,
    this.psychResistance,
    this.pivotP,
    this.pivotR1,
    this.pivotR2,
    this.pivotS1,
    this.pivotS2,
    this.bbUpper,
    this.bbMiddle,
    this.bbLower,
    this.bbPosition = 'MIDDLE',
    this.stochK,
    this.stochD,
    this.stochSignal = 'NEUTRAL',
    this.chartPatternName = 'CONSOLIDATION',
    this.chartPatternBias = 'NEUTRAL',
    this.chartPatternNote = '',
    this.analyzedZones = const [],
  });

  static List<ChartBracketItem> _parseBrackets(dynamic raw) {
    if (raw is! List) return const [];
    return raw
        .whereType<Map<String, dynamic>>()
        .map(ChartBracketItem.fromJson)
        .where((b) => b.price > 0 && b.fromTs > 0 && b.toTs >= b.fromTs)
        .toList();
  }

  static List<ChartZoneItem> _parseZones(dynamic raw, String label) {
    if (raw is! List) return const [];
    return raw
        .whereType<Map<String, dynamic>>()
        .map((e) => ChartZoneItem.fromJson(e, defaultLabel: label))
        .where((z) => z.high > 0 && z.low > 0)
        .toList();
  }

  factory TechnicalIndicatorsModel.fromJson(Map<String, dynamic> json) {
    final smc = (json['smc_structure'] as Map<String, dynamic>?) ?? const {};
    final obs = (json['order_blocks'] as Map<String, dynamic>?) ?? const {};
    final fvgs = (json['fair_value_gaps'] as Map<String, dynamic>?) ?? const {};
    final liq = (json['liquidity'] as Map<String, dynamic>?) ?? const {};
    final pd = (json['premium_discount_ote'] as Map<String, dynamic>?) ?? const {};
    final mmxm = (json['mmxm'] as Map<String, dynamic>?) ?? const {};
    final mom = (json['macd_vwap_div'] as Map<String, dynamic>?) ?? const {};
    final piv = (json['pivot_points'] as Map<String, dynamic>?) ?? const {};
    final bb = (json['bollinger_bands'] as Map<String, dynamic>?) ?? const {};
    final stoch = (json['stochastic'] as Map<String, dynamic>?) ?? const {};
    final pat = (json['chart_pattern'] as Map<String, dynamic>?) ?? const {};
    final rawAz = json['analyzed_zones'];
    final analyzedZones = (rawAz is List)
        ? rawAz
            .whereType<Map<String, dynamic>>()
            .map(AnalyzedZoneEntry.fromJson)
            .where((z) => z.entryPrice > 0 && z.stopLoss > 0)
            .toList()
        : const <AnalyzedZoneEntry>[];

    final bOteRaw = pd['bullish_ote'];
    final sOteRaw = pd['bearish_ote'];

    return TechnicalIndicatorsModel(
      symbol: json['symbol'] ?? 'XAUUSD',
      timeframe: json['timeframe'] ?? '1h',
      latestPrice: (json['latest_price'] as num?)?.toDouble() ?? 0.0,
      rsi14: (json['rsi_14'] as num?)?.toDouble(),
      rsiCondition: json['rsi_condition'],
      sma20: (json['sma_20'] as num?)?.toDouble(),
      sma50: (json['sma_50'] as num?)?.toDouble(),
      sma200: (json['sma_200'] as num?)?.toDouble(),
      ema9: (json['ema_9'] as num?)?.toDouble(),
      ema21: (json['ema_21'] as num?)?.toDouble(),
      trendDirection: json['trend_direction'] ?? 'NEUTRAL',
      supportLevels: (json['support_levels'] as List<dynamic>?)
              ?.map((e) => (e as num).toDouble())
              .toList() ??
          const [],
      resistanceLevels: (json['resistance_levels'] as List<dynamic>?)
              ?.map((e) => (e as num).toDouble())
              .toList() ??
          const [],
      summary: json['summary'] ?? '',
      bullishObs: _parseZones(obs['bullish_obs'], 'Bull OB'),
      bearishObs: _parseZones(obs['bearish_obs'], 'Bear OB'),
      bullishFvgs: _parseZones(fvgs['bullish_fvgs'], 'Bull FVG'),
      bearishFvgs: _parseZones(fvgs['bearish_fvgs'], 'Bear FVG'),
      demandZones: _parseZones(json['structural_demand_zones'], 'Demand'),
      supplyZones: _parseZones(json['structural_supply_zones'], 'Supply'),
      smcEvent: smc['event']?.toString() ?? 'CONSOLIDATION',
      smcBias: smc['structure_bias']?.toString() ?? 'SIDEWAYS',
      smcBreakLevel: (smc['break_level'] as num?)?.toDouble(),
      smcLastSwingHigh: (smc['last_swing_high'] as num?)?.toDouble(),
      smcLastSwingLow: (smc['last_swing_low'] as num?)?.toDouble(),
      smcEvents: _parseBrackets(smc['events']),
      mmxmModel: mmxm['model']?.toString() ?? 'NEUTRAL',
      mmxmPhase: mmxm['phase']?.toString() ?? 'CONSOLIDATION_ORIGINAL',
      mmxmBias: mmxm['bias']?.toString() ?? 'NEUTRAL',
      mmxmNote: mmxm['note']?.toString() ?? '',
      mmxmDrawTarget: (mmxm['draw_on_liquidity'] as num?)?.toDouble(),
      rangeZone: pd['zone']?.toString() ?? 'EQUILIBRIUM',
      rangePct: (pd['range_pct'] as num?)?.toDouble() ?? 50.0,
      dealingHigh: (pd['dealing_high'] as num?)?.toDouble(),
      dealingLow: (pd['dealing_low'] as num?)?.toDouble(),
      bullishOte: bOteRaw is Map<String, dynamic> ? ChartZoneItem.fromJson(bOteRaw, defaultLabel: 'Fib OTE') : null,
      bearishOte: sOteRaw is Map<String, dynamic> ? ChartZoneItem.fromJson(sOteRaw, defaultLabel: 'Fib OTE') : null,
      bslPools: (liq['bsl_pools'] as List<dynamic>?)?.map((e) => (e as num).toDouble()).toList() ?? const [],
      sslPools: (liq['ssl_pools'] as List<dynamic>?)?.map((e) => (e as num).toDouble()).toList() ?? const [],
      sweepSignal: liq['sweep_signal']?.toString() ?? 'NONE',
      sweepPrice: (liq['sweep_price'] as num?)?.toDouble(),
      liquidityBrackets: _parseBrackets(liq['brackets']),
      macdBias: mom['macd_bias']?.toString() ?? 'NEUTRAL',
      macdHist: (mom['macd_hist'] as num?)?.toDouble(),
      vwap: (mom['vwap'] as num?)?.toDouble(),
      priceVsVwap: mom['price_vs_vwap']?.toString() ?? 'AT',
      rsiDivergence: mom['rsi_divergence']?.toString() ?? 'NONE',
      psychSupport: (mom['psych_support'] as num?)?.toDouble(),
      psychResistance: (mom['psych_resistance'] as num?)?.toDouble(),
      pivotP: (piv['pivot'] as num?)?.toDouble(),
      pivotR1: (piv['r1'] as num?)?.toDouble(),
      pivotR2: (piv['r2'] as num?)?.toDouble(),
      pivotS1: (piv['s1'] as num?)?.toDouble(),
      pivotS2: (piv['s2'] as num?)?.toDouble(),
      bbUpper: (bb['upper'] as num?)?.toDouble(),
      bbMiddle: (bb['middle'] as num?)?.toDouble(),
      bbLower: (bb['lower'] as num?)?.toDouble(),
      bbPosition: bb['position']?.toString() ?? 'MIDDLE',
      stochK: (stoch['k'] as num?)?.toDouble(),
      stochD: (stoch['d'] as num?)?.toDouble(),
      stochSignal: stoch['signal']?.toString() ?? 'NEUTRAL',
      chartPatternName: pat['pattern']?.toString() ?? 'CONSOLIDATION',
      chartPatternBias: pat['bias']?.toString() ?? 'NEUTRAL',
      chartPatternNote: pat['note']?.toString() ?? '',
      analyzedZones: analyzedZones,
    );
  }
}
