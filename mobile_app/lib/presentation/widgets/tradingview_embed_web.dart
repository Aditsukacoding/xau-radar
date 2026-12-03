import 'dart:convert';
import 'dart:ui_web' as ui_web;
import 'package:flutter/material.dart';
import 'package:web/web.dart' as web;

web.HTMLIFrameElement? _activeIframe;
bool _viewFactoryRegistered = false;
const String _singletonViewType = 'tradingview-embed-singleton';
String _lastRenderKey = '';
String _currentEmbedUrl = '';

Widget buildTradingViewWidget({
  required String symbol,
  required String interval,
  double height = 490,
}) {
  final tvInterval = _mapTimeframe(interval);
  final renderKey = '$symbol|$tvInterval';
  final embedUrl = _buildAdvancedChartUrl(symbol: symbol, tvInterval: tvInterval);
  _currentEmbedUrl = embedUrl;

  if (!_viewFactoryRegistered) {
    _viewFactoryRegistered = true;
    _lastRenderKey = renderKey;
    ui_web.platformViewRegistry.registerViewFactory(
      _singletonViewType,
      (int viewId) {
        final iframe = web.HTMLIFrameElement()
          ..src = _currentEmbedUrl
          ..style.border = 'none'
          ..style.width = '100%'
          ..style.height = '100%'
          ..style.backgroundColor = '#131722'
          ..setAttribute('allowtransparency', 'true');
        _activeIframe = iframe;
        return iframe;
      },
    );
  } else if (_activeIframe != null && _lastRenderKey != renderKey) {
    _lastRenderKey = renderKey;
    _activeIframe!.src = embedUrl;
  }

  return Container(
    height: height,
    width: double.infinity,
    decoration: BoxDecoration(
      color: const Color(0xFF131722),
      borderRadius: BorderRadius.circular(16),
      border: Border.all(color: Colors.white.withValues(alpha: 0.1)),
    ),
    clipBehavior: Clip.antiAlias,
    child: const HtmlElementView(viewType: _singletonViewType),
  );
}

String _buildAdvancedChartUrl({
  required String symbol,
  required String tvInterval,
}) {
  final host = web.window.location.hostname.isNotEmpty
      ? web.window.location.hostname
      : 'xau.ditzy.biz.id';
  final path = web.window.location.pathname;
  final config = <String, dynamic>{
    'autosize': true,
    'width': '100%',
    'height': '100%',
    'symbol': symbol,
    'interval': tvInterval,
    'timezone': 'Asia/Jakarta',
    'theme': 'dark',
    'style': '1',
    'locale': 'id',
    'backgroundColor': '#131722',
    'gridColor': 'rgba(255, 255, 255, 0.05)',
    'hide_top_toolbar': false,
    'hide_side_toolbar': false,
    'allow_symbol_change': true,
    'save_image': false,
    'calendar': false,
    'support_host': 'https://www.tradingview.com',
    'studies': [
      'PivotPointsStandard@tv-basicstudies',
      'STD;EMA',
      'STD;VWAP',
    ],
    'utm_source': host,
    'utm_medium': 'widget_new',
    'utm_campaign': 'advanced-chart',
    'page-uri': '$host$path',
  };
  return 'https://www.tradingview-widget.com/embed-widget/advanced-chart/?locale=id#${Uri.encodeComponent(jsonEncode(config))}';
}

String _mapTimeframe(String tf) {
  switch (tf.toLowerCase()) {
    case '1m':
      return '1';
    case '5m':
      return '5';
    case '15m':
      return '15';
    case '30m':
      return '30';
    case '1h':
      return '60';
    case '4h':
      return '240';
    case '1d':
    case 'd':
      return 'D';
    default:
      return '60';
  }
}
