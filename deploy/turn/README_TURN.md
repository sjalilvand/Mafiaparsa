# TURN server برای صوت زنده (NAT سخت) — coturn

WebRTC صوت Mafiaparsa به‌صورت P2P است؛ در NAT های سخت (سیم‌کارت، شبکه‌های شرکتی)
نیاز به TURN دارید. بک‌اند و فرانت از today آماده‌اند:

- بک‌اند: `GET /api/voice/ice-servers` — مقدار متغیر محیطی
  `VOICE_ICE_SERVERS_JSON` را برمی‌گرداند (در غیر این صورت STUN عمومی گوگل).
- فرانت: `voice.ts` این تنظیمات را یک‌بار fetch و به همه RTCPeerConnection ها می‌دهد.

## ۱) نصب coturn روی یک سرور لینوکس (پیشنهادی — VPS کوچک کافی است)

```bash
sudo apt install coturn
sudo systemctl enable coturn
```

`turnserver.conf` این پوشه را در `/etc/turnserver.conf` کپی کنید و مقادیر را عوض کنید:

- `realm=mafia.example.com` (دامنه یا IP سرور صوت)
- `static-auth-secret=...` (یک رشته تصادفی بلند؛ همان را به کلاینت نمی‌دهیم، برای REST auth است — برای سادگی می‌توانید user/credential ثابت بدهید)

ساده‌ترین حالت (کاربر/رمز ثابت):

```conf
listening-port=3478
fingerprint
lt-cred-mech
user=mafia:StrongPass123
realm=mafia.example.com
min-port=49152
max-port=65535
no-cli
```

فایروال: باز کردن UDP/TCP **3478** و بازه **49152-65535/UDP**.

## ۲) تنظیم بک‌اند

در محیط اجرای بک‌اند (سرور ویندوز: `run.ps1` یا متغیر سیستم):

```
VOICE_ICE_SERVERS_JSON=[{"urls":"turn:5.6.7.8:3478","username":"mafia","credential":"StrongPass123"},{"urls":"stun:5.6.7.8:3478"}]
```

سپس بک‌اند را ری‌استارت کنید. بررسی: `GET /api/voice/ice-servers` باید همان مقدار را برگرداند.

## ۳) اجرا با Docker (اختیاری)

```bash
docker compose -f docker-compose.turn.yml up -d
```

## ۴) ویندوز سرور بدون Docker

cotun نسخه ویندوزی رسمی ندارد؛ دو راه:
1. **WSL2** روی همان سرور: `apt install coturn` و port-forward از ویندوز به WSL (netsh portproxy) برای 3478 + بازه RTP.
2. **VPS لینوکس جدا** (پیشنهادی): پینگ کم به ایران + پهنای باند صوت (~۵۰ کیلوبیت/ثانیه به ازای هر بازیکن در هر اتاق).

## ۵) تست

- https://icetest.info یا `webrtc.github.io/samples/src/content/peerconnection/trickle-ice` — آدرس TURN را بدهید و `relay` بودن candidate را ببینید.
- در بازی واقعی: دو کلاینت پشت NAT سخت → تماس صوتی باید برقرار شود؛ لاگ coturn: `journalctl -u coturn -f`.
