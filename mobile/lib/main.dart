/// Mafiaparsa mobile app — thin Flutter client over the same REST/WS API as
/// the web app. Login is the phone+OTP flow; lobby, room wait and the game
/// screen mirror the browser experience.
library;

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'api_client.dart';
import 'screens/game_screen.dart';
import 'screens/lobby_screen.dart';
import 'screens/login_screen.dart';
import 'screens/room_screen.dart';

void main() {
  runApp(const MafiaParsaApp());
}

class MafiaParsaApp extends StatelessWidget {
  const MafiaParsaApp({super.key});

  @override
  Widget build(BuildContext context) {
    return ChangeNotifierProvider(
      create: (_) => AuthState()..restore(),
      child: MaterialApp(
        title: 'مافیا پارسا',
        debugShowCheckedModeBanner: false,
        theme: ThemeData(
          useMaterial3: true,
          brightness: Brightness.dark,
          colorScheme: const ColorScheme.dark(
            primary: Color(0xFFFBBF24),
            secondary: Color(0xFFEF4444),
            surface: Color(0xFF171419),
          ),
          scaffoldBackgroundColor: const Color(0xFF0E0C10),
          // فونت پکیج‌نشده را حذف کردیم؛ فارسی با فونت سیستمی (Noto) رندر می‌شود.
        ),
        builder: (context, child) => Directionality(
          textDirection: TextDirection.rtl,
          child: child ?? const SizedBox.shrink(),
        ),
        initialRoute: '/',
        routes: {
          '/': (_) => const LoginScreen(),
          '/lobby': (_) => const LobbyScreen(),
          '/game': (_) => const GameScreen(),
        },
        onGenerateRoute: (settings) {
          if (settings.name == '/room') {
            final roomId = settings.arguments as int;
            return MaterialPageRoute(builder: (_) => RoomScreen(roomId: roomId));
          }
          return null;
        },
      ),
    );
  }
}

/// Holds the bearer token + basic profile; persists in shared_preferences.
class AuthState extends ChangeNotifier {
  String? token;
  int? userId;
  String? username;
  int? level;
  String? error;

  bool get isAuthed => token != null;

  Future<void> restore() async {
    final saved = await ApiClient.restoreToken();
    if (saved != null) {
      token = saved;
      await _loadMe();
    }
    notifyListeners();
  }

  Future<bool> login(String phone) async {
    error = null;
    try {
      final otp = await ApiClient.requestOtp(phone);
      return otp; // OTP shown by server in dev mode; second step via verify
    } catch (e) {
      error = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<bool> verify(String phone, String code) async {
    error = null;
    try {
      final data = await ApiClient.verifyOtp(phone, code);
      token = data['access_token'] as String?;
      userId = data['user_id'] as int?;
      await _loadMe();
      notifyListeners();
      return isAuthed;
    } catch (e) {
      error = e.toString();
      notifyListeners();
      return false;
    }
  }

  Future<void> _loadMe() async {
    if (token == null) return;
    try {
      final me = await ApiClient.get('/users/me');
      username = me['username'] as String?;
      level = me['level'] as int?;
    } catch (_) {
      /* offline — keep cached */
    }
  }

  Future<void> logout() async {
    token = null;
    userId = null;
    await ApiClient.clearToken();
    notifyListeners();
  }
}
