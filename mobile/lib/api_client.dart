/// REST + WebSocket client for the Mafiaparsa backend.
/// Change [baseUrl] to your server (e.g. http://130.185.73.157:8030).
library;

import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

class ApiClient {
  static const String baseUrl = String.fromEnvironment(
    'MAFIA_BASE_URL',
    defaultValue: 'http://130.185.73.157:8030',
  );

  static const String _tokenKey = 'mafia_token';

  static String? _token;
  static String? get token => _token;

  static Future<String?> restoreToken() async {
    final sp = await SharedPreferences.getInstance();
    _token = sp.getString(_tokenKey);
    return _token;
  }

  static Future<void> clearToken() async {
    _token = null;
    final sp = await SharedPreferences.getInstance();
    await sp.remove(_tokenKey);
  }

  static Future<void> _saveToken(String token) async {
    _token = token;
    final sp = await SharedPreferences.getInstance();
    await sp.setString(_tokenKey, token);
  }

  static Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        if (_token != null) 'Authorization': 'Bearer $_token',
      };

  // ------------------------------------------------------------- auth OTP --
  static Future<bool> requestOtp(String phone) async {
    final res = await http.post(Uri.parse('$baseUrl/api/auth/login'),
        headers: _headers, body: jsonEncode({'phone': phone}));
    _check(res);
    final data = jsonDecode(res.body) as Map<String, dynamic>;
    // In OTP_DEV_MODE the server returns dev_otp — show it to the player.
    lastDevOtp = data['dev_otp'] as String?;
    return true;
  }

  static String? lastDevOtp;

  static Future<Map<String, dynamic>> verifyOtp(String phone, String code) async {
    final res = await http.post(Uri.parse('$baseUrl/api/auth/verify-otp'),
        headers: _headers, body: jsonEncode({'phone': phone, 'code': code}));
    _check(res);
    final data = jsonDecode(res.body) as Map<String, dynamic>;
    if (data['access_token'] != null) await _saveToken(data['access_token'] as String);
    return data;
  }

  // ---------------------------------------------------------------- CRUD --
  static Future<dynamic> get(String path) async {
    final res = await http.get(Uri.parse('$baseUrl/api$path'), headers: _headers);
    _check(res);
    return jsonDecode(utf8.decode(res.bodyBytes));
  }

  static Future<dynamic> post(String path, [Map<String, dynamic>? body]) async {
    final res = await http.post(Uri.parse('$baseUrl/api$path'),
        headers: _headers, body: jsonEncode(body ?? {}));
    _check(res);
    return res.body.isEmpty ? {} : jsonDecode(utf8.decode(res.bodyBytes));
  }

  static Future<dynamic> put(String path, Map<String, dynamic> body) async {
    final res = await http.put(Uri.parse('$baseUrl/api$path'),
        headers: _headers, body: jsonEncode(body));
    _check(res);
    return jsonDecode(utf8.decode(res.bodyBytes));
  }

  static Never _check(http.Response res) {
    if (res.statusCode >= 400) {
      throw Exception('HTTP ${res.statusCode}: ${utf8.decode(res.bodyBytes)}');
    }
  }

  /// WebSocket URL for a room's realtime channel.
  static String roomWsUrl(int roomId) =>
      '${baseUrl.replaceFirst(RegExp(r'^http'), 'ws')}/ws/room/$roomId?token=$_token';
}
