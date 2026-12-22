/// Lobby: live room list sorted by occupancy + join by invite code.
library;

import 'package:flutter/material.dart';

import '../api_client.dart';

class LobbyScreen extends StatefulWidget {
  const LobbyScreen({super.key});

  @override
  State<LobbyScreen> createState() => _LobbyScreenState();
}

class _LobbyScreenState extends State<LobbyScreen> {
  List<dynamic> _rooms = [];
  String? _error;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final rooms = await ApiClient.get('/rooms') as List<dynamic>;
      setState(() => _rooms = rooms);
    } catch (e) {
      setState(() => _error = e.toString());
    }
  }

  Future<void> _join(int roomId) async {
    setState(() => _busy = true);
    try {
      await ApiClient.post('/rooms/$roomId/join', {'password': null});
      if (mounted) Navigator.of(context).pushNamed('/room', arguments: roomId);
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _busy = false);
    }
  }

  Future<void> _joinByCode(String code) async {
    setState(() => _busy = true);
    try {
      final data = await ApiClient.post('/rooms/join-by-code', {'invite_code': code, 'password': null});
      final roomId = (data['id'] ?? data['room_id']) as int?;
      if (mounted && roomId != null) Navigator.of(context).pushNamed('/room', arguments: roomId);
    } catch (e) {
      setState(() => _error = e.toString());
    } finally {
      setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final code = TextEditingController();
    return Scaffold(
      appBar: AppBar(title: const Text('لابی بازی مافیا'), actions: [
        IconButton(onPressed: _load, icon: const Icon(Icons.refresh)),
      ]),
      body: RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Row(children: [
              Expanded(
                child: TextField(
                  controller: code,
                  decoration: const InputDecoration(hintText: 'کد دعوت (مثلاً ABC123)'),
                ),
              ),
              const SizedBox(width: 8),
              FilledButton(
                onPressed: _busy ? null : () => _joinByCode(code.text.trim().toUpperCase()),
                child: const Text('پیوستن'),
              ),
            ]),
            if (_error != null)
              Padding(
                padding: const EdgeInsets.only(top: 12),
                child: Text(_error!, style: const TextStyle(color: Colors.redAccent)),
              ),
            const SizedBox(height: 12),
            ..._rooms.map((room) => Card(
                  child: ListTile(
                    title: Text(room['name'] ?? ''),
                    subtitle: Text(
                        'میزبان: ${room['host_username'] ?? '—'} • ${room['scenario_name'] ?? 'استاندارد'} • '
                        '${room['player_count']}/${room['max_players']} نفر'),
                    trailing: room['status'] == 'in_game'
                        ? const Chip(label: Text('در حال بازی'))
                        : FilledButton(
                            onPressed: _busy ? null : () => _join(room['id'] as int),
                            child: const Text('ورود'),
                          ),
                  ),
                )),
            if (_rooms.isEmpty) const Center(child: Padding(padding: EdgeInsets.all(24), child: Text('اتاقی نیست'))),
          ],
        ),
      ),
    );
  }
}
