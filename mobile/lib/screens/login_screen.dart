/// Login: phone number + OTP (dev mode shows the code).
library;

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../api_client.dart';
import '../main.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _phone = TextEditingController();
  final _code = TextEditingController();
  bool _otpSent = false;
  bool _busy = false;

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthState>();
    if (auth.isAuthed) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        Navigator.of(context).pushReplacementNamed('/lobby');
      });
    }
    return Scaffold(
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Text('مافیا پارسا',
                  textAlign: TextAlign.center,
                  style: TextStyle(fontSize: 32, fontWeight: FontWeight.w900, color: Color(0xFFFBBF24))),
              const SizedBox(height: 8),
              Text(auth.error ?? 'با شماره موبایل وارد شوید',
                  textAlign: TextAlign.center,
                  style: const TextStyle(color: Colors.white70)),
              const SizedBox(height: 24),
              TextField(
                controller: _phone,
                keyboardType: TextInputType.phone,
                decoration: const InputDecoration(labelText: 'شماره موبایل', border: OutlineInputBorder()),
              ),
              if (_otpSent) ...[
                const SizedBox(height: 12),
                TextField(
                  controller: _code,
                  keyboardType: TextInputType.number,
                  decoration: InputDecoration(
                    labelText: 'کد یک‌بارمصرف',
                    helperText: ApiClient.lastDevOtp != null ? 'کد آزمایشی: ${ApiClient.lastDevOtp}' : null,
                    border: const OutlineInputBorder(),
                  ),
                ),
              ],
              const SizedBox(height: 16),
              FilledButton(
                onPressed: _busy ? null : () async {
                  setState(() => _busy = true);
                  if (!_otpSent) {
                    final sent = await auth.login(_phone.text.trim());
                    // فقط اگر درخواست کد موفق بود به مرحله کد برویم.
                    setState(() => _otpSent = sent);
                  } else {
                    final ok = await auth.verify(_phone.text.trim(), _code.text.trim());
                    if (ok && context.mounted) {
                      Navigator.of(context).pushReplacementNamed('/lobby');
                    }
                  }
                  setState(() => _busy = false);
                },
                child: Text(_busy ? '...' : (_otpSent ? 'تأیید کد' : 'دریافت کد')),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
