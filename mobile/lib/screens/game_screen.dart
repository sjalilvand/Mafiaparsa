/// Game screen: phase banner + timer, players (seat numbers), night actions,
/// votes, defense-nomination votes, will, challenges.
library;

import 'dart:async';

import 'package:flutter/material.dart';

import '../api_client.dart';
import '../ws_service.dart';

class GameScreen extends StatefulWidget {
  const GameScreen({super.key});

  @override
  State<GameScreen> createState() => _GameScreenState();
}

class _GameScreenState extends State<GameScreen> {
  Map<String, dynamic>? _state;
  final _socket = RoomSocketService();
  StreamSubscription? _sub;
  Timer? _pollTimer;
  bool _socketConnected = false;
  String? _error;
  int? _selectedGp;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_state == null) {
      final args = ModalRoute.of(context)?.settings.arguments;
      if (args is int) {
        () async {
          try {
            final s = await ApiClient.get('/games/$args/state') as Map<String, dynamic>;
            _apply(s);
          } catch (e) {
            if (mounted) setState(() => _error = e.toString());
          }
        }();
        // NOTE: the room socket needs room_id (not game_id) — connected in _apply.
      }
    }
  }

  void _apply(Map<String, dynamic> s) {
    if (!mounted) return;
    setState(() => _state = s);
    final roomId = s['room_id'];
    if (roomId is int && !_socketConnected) {
      _socketConnected = true;
      _socket.connect(roomId);
      _sub = _socket.events.listen((event) {
        final name = event['event']?.toString();
        if (name == 'game.phase_changed' ||
            name == 'game.started' ||
            name == 'game.finished' ||
            name == 'game.vote_result' ||
            name == 'game.action_registered') {
          _refresh();
        }
      });
    }
  }

  Future<void> _refresh() async {
    final id = ModalRoute.of(context)?.settings.arguments as int?;
    if (id == null) return;
    try {
      _apply(await ApiClient.get('/games/$id/state'));
    } catch (e) {
      setState(() => _error = e.toString());
    }
  }

  @override
  void initState() {
    super.initState();
    _pollTimer = Timer.periodic(const Duration(seconds: 5), (_) => _refresh());
  }

  @override
  void dispose() {
    _pollTimer?.cancel();
    _sub?.cancel();
    _socket.dispose();
    super.dispose();
  }

  Future<void> _post(String path, [Map<String, dynamic>? body]) async {
    try {
      await ApiClient.post(path, body ?? {});
      await _refresh();
    } catch (e) {
      setState(() => _error = e.toString());
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = _state;
    if (s == null) return const Scaffold(body: Center(child: CircularProgressIndicator()));
    final phase = s['phase'] as String;
    final players = (s['players'] as List<dynamic>)
        .where((p) => p['is_spectator'] != true)
        .cast<Map<String, dynamic>>()
        .toList();
    final me = s['my_gp_id'];
    final myAction = s['my_action'] as Map<String, dynamic>?;
    final pending = s['my_pending_challenge'] as Map<String, dynamic>?;

    return Scaffold(
      appBar: AppBar(title: Text('${phaseLabel(phase)} — دور ${s['round']}')),
      body: Column(
        children: [
          if (_error != null) Text(_error!, style: const TextStyle(color: Colors.redAccent)),
          Padding(
            padding: const EdgeInsets.all(8),
            child: Text('⏱ ${s['seconds']} ثانیه',
                style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
          ),
          Expanded(
            child: GridView.count(
              crossAxisCount: 3,
              children: players.map((p) {
                final selected = _selectedGp == p['gp_id'];
                return GestureDetector(
                  onTap: () => setState(() => _selectedGp = p['gp_id'] as int),
                  child: Card(
                    color: selected
                        ? const Color(0xFF1D4ED8)
                        : (p['alive'] == true ? null : Colors.grey.shade900),
                    child: Center(
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Text('#${p['seat']}',
                              style: const TextStyle(color: Color(0xFFFBBF24), fontWeight: FontWeight.w900)),
                          Text(p['username'] ?? ''),
                          Text(p['alive'] == true ? '' : 'حذف‌شده',
                              style: const TextStyle(fontSize: 10, color: Colors.redAccent)),
                        ],
                      ),
                    ),
                  ),
                );
              }).toList(),
            ),
          ),
          if (myAction != null)
            Padding(
              padding: const EdgeInsets.all(8),
              child: FilledButton(
                onPressed: _selectedGp == null
                    ? null
                    : () => _post('/games/${s['game_id']}/actions',
                        {'action_type': myAction['action_type'], 'target_gp_id': _selectedGp}),
                child: Text(actionLabel(myAction['action_type'] as String)),
              ),
            ),
          if (phase == 'voting')
            Row(children: [
              Expanded(
                child: FilledButton(
                  onPressed: _selectedGp == null
                      ? null
                      : () => _post('/games/${s['game_id']}/votes', {'target_gp_id': _selectedGp}),
                  child: const Text('رأی به انتخاب‌شده'),
                ),
              ),
              Expanded(
                child: OutlinedButton(
                  onPressed: () => _post('/games/${s['game_id']}/votes', {'target_gp_id': null}),
                  child: const Text('ممتنع'),
                ),
              ),
            ]),
          if (phase == 'defense_nomination')
            Padding(
              padding: const EdgeInsets.all(8),
              child: FilledButton(
                onPressed: _selectedGp == null
                    ? null
                    : () => _post('/games/${s['game_id']}/defense-votes', {'target_gp_id': _selectedGp}),
                child: const Text('این بازیکن به دفاعیه برود'),
              ),
            ),
          if (phase == 'will' && pending == null && (s['my_will'] ?? '').isEmpty)
            const Padding(padding: EdgeInsets.all(8), child: Text('📜 فرصت وصیت — از وب ثبت کنید یا منتظر بمانید')),
          if (pending != null)
            Row(children: [
              Expanded(child: Text('چالش برای شما ثبت شد!')),
              FilledButton(
                onPressed: () => _post('/games/${s['game_id']}/challenges/${pending['challenge_id']}/answer',
                    {'accept': true}),
                child: const Text('پذیرفتن'),
              ),
            ]),
          const SizedBox(height: 8),
        ],
      ),
    );
  }

  String phaseLabel(String p) => const {
        'night': '🌙 شب',
        'day': '☀️ روز',
        'defense_nomination': '🗳️ رأی‌گیری دفاعیه',
        'defense': '🛡️ دفاعیه',
        'voting': '🗳️ رأی‌گیری',
        'will': '📜 وصیت',
        'introduction': '🌙 شب معارفه',
        'finished': '🏁 پایان',
        'paused': '⏸️ توقف',
      }[p] ?? p;

  String actionLabel(String a) => const {
        'kill': 'حذف شبانه',
        'heal': 'نجات شبانه',
        'interrogate': 'استعلام',
        'silence': 'سکوت',
        'protect': 'محافظت',
        'shoot': 'شلیک تفنگدار',
        'investigate': 'نشان‌گذاری',
        'info': 'استعلام بازپرس',
        'falsify': 'کلک شیاد',
        'hostage': 'گروگان‌گیری',
      }[a] ?? a;
}
