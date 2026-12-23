/// Waiting room: members, readiness, start; navigates to the game on game.started.
library;

import 'dart:async';

import 'package:flutter/material.dart';

import '../api_client.dart';
import '../ws_service.dart';

class RoomScreen extends StatefulWidget {
  const RoomScreen({super.key, required this.roomId});

  final int roomId;

  @override
  State<RoomScreen> createState() => _RoomScreenState();
}

/// استخراج امن شناسه بازی از پیام game.started (با هر شکل payload کار می‌کند).
int? extractGameId(Object? payload) {
  if (payload is! Map) return null;
  for (final key in const ['game_id', 'id']) {
    final v = payload[key];
    if (v is int && v > 0) return v;
    if (v is String) {
      final n = int.tryParse(v);
      if (n != null && n > 0) return n;
    }
  }
  final game = payload['game'];
  if (game is Map) return extractGameId(game);
  return null;
}

class _RoomScreenState extends State<RoomScreen> {
  Map<String, dynamic>? _room;
  final _socket = RoomSocketService();
  StreamSubscription? _sub;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
    _socket.connect(widget.roomId);
    _sub = _socket.events.listen((event) {
      final name = event['event'];
      if (name == 'game.started') {
        final gameId = extractGameId(event['data']);
        if (gameId != null && mounted) {
          Navigator.of(context).pushReplacementNamed('/game', arguments: gameId);
        }
      } else if (name.toString().startsWith('room.')) {
        _load();
      }
    });
  }

  @override
  void dispose() {
    _sub?.cancel();
    _socket.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final room = await ApiClient.get('/rooms/${widget.roomId}');
      setState(() => _room = room);
    } catch (e) {
      setState(() => _error = e.toString());
    }
  }

  Future<void> _action(String path) async {
    try {
      await ApiClient.post(path);
      await _load();
    } catch (e) {
      setState(() => _error = e.toString());
    }
  }

  @override
  Widget build(BuildContext context) {
    final room = _room;
    return Scaffold(
      appBar: AppBar(title: Text(room?['name'] ?? 'اتاق')),
      body: room == null
          ? Center(child: Text(_error ?? 'در حال بارگذاری…'))
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                Text('سناریو: ${room['scenario_name'] ?? 'استاندارد'} • '
                    '${room['player_count']}/${room['max_players']}'),
                const SizedBox(height: 8),
                if (room['invite_code'] != null)
                  Text('کد دعوت: ${room['invite_code']}',
                      style: const TextStyle(color: Color(0xFFFBBF24), fontWeight: FontWeight.bold)),
                const Divider(height: 24),
                ...(room['members'] as List<dynamic>).map((m) => ListTile(
                      leading: Icon(m['is_ready'] == true ? Icons.check_circle : Icons.radio_button_unchecked,
                          color: m['is_ready'] == true ? Colors.greenAccent : Colors.white38),
                      title: Text(m['username'] ?? 'کاربر ${m['user_id']}'),
                      trailing: m['is_moderator'] == true ? const Chip(label: Text('ناظر')) : null,
                    )),
                const SizedBox(height: 16),
                FilledButton(
                  onPressed: () => _action('/rooms/${widget.roomId}/ready'),
                  child: const Text('اعلام آمادگی'),
                ),
                const SizedBox(height: 8),
                FilledButton(
                  onPressed: () => _action('/rooms/${widget.roomId}/start'),
                  child: const Text('شروع بازی (میزبان/ناظر)'),
                ),
                const SizedBox(height: 8),
                OutlinedButton(
                  onPressed: () => Navigator.of(context).pop(),
                  child: const Text('خروج'),
                ),
              ],
            ),
    );
  }
}
