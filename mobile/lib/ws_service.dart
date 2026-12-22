/// Room realtime channel over WebSocket (room.player_joined, game.phase_changed…).
library;

import 'dart:async';
import 'dart:convert';

import 'package:web_socket_channel/web_socket_channel.dart';

import 'api_client.dart';

class RoomSocketService {
  WebSocketChannel? _channel;
  final _events = StreamController<Map<String, dynamic>>.broadcast();

  Stream<Map<String, dynamic>> get events => _events.stream;

  void connect(int roomId) {
    final url = ApiClient.roomWsUrl(roomId);
    _channel = WebSocketChannel.connect(Uri.parse(url));
    _channel!.stream.listen(
      (raw) {
        try {
          final msg = jsonDecode(raw as String) as Map<String, dynamic>;
          _events.add(msg);
        } catch (_) {/* ignore malformed frames */}
      },
      onError: (_) {},
      onDone: () {},
    );
  }

  void dispose() {
    _channel?.sink.close();
    _events.close();
  }
}
