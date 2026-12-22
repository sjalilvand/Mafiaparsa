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

## ۲-الف) ویندوز سرور ۲۰۲۵ (بدون Docker) — سه راه

**راه ۱ — ساده‌ترین: سرویس TURN آماده (بدون نصب چیزی روی سرور)**
از یک سرویس TURN ابری استفاده کنید (مثلاً metered.ca یا Cloudflare Calls TURN یا Twilio NTS). فقط خط زیر را به
`C:\mafiaparsa\backend\.env` اضافه کنید (مقادیر را از پنل سرویس کپی کنید) و بک‌اند را ری‌استارت کنید:

```
VOICE_ICE_SERVERS_JSON=[{"urls":"turn:standard.relay.metered.ca:443","username":"<user>","credential":"<pass>"}]
```

مزیت: پورت‌های UDP را روی ویندوز باز نمی‌کنید و WSL لازم نیست. برای ۲–۳ اتاق هم‌زمان کاملاً کافی است.

**راه ۲ — coturn داخل WSL2 روی همان سرور**

```powershell
wsl --install -d Ubuntu     # سپس ری‌استارت و ساخت کاربر لینوکسی
```

در اوبونتو: `sudo apt install coturn` و کپی `turnserver.conf` همین پوشه به `/etc/turnserver.conf`.
**نکته مهم ویندوز:** WSL2 به‌صورت پیش‌فرض NAT است و پورت‌های UDP را به داخل پاس نمی‌دهد؛ در فایل
`C:\Users\<you>\.wslconfig` حالت mirrored را فعال کنید (در Windows Server 2025 پشتیبانی می‌شود):

```ini
[wsl2]
networkingMode=mirrored
```

بعد: `wsl --shutdown` و بازکردن فایروال ویندوز برای UDP/TCP 3478 و UDP 49152-65535:

```powershell
New-NetFirewallRule -DisplayName "TURN 3478" -Direction Inbound -Protocol Any -LocalPort 3478 -Action Allow
New-NetFirewallRule -DisplayName "TURN relay range" -Direction Inbound -Protocol UDP -LocalPort 49152-65535 -Action Allow
```

**راه ۳ — VPS لینوکس کوچک جدا** (طبق بخش ۱ همین فایل) و باز هم فقط خط `.env` را روی ویندوز ست کنید.

**چطور مقدار را روی ویندوز ست کنیم؟** بهترین روش خط `.env` است (بدون دردسر کوتیشن PowerShell). بعد از تغییر:

```powershell
& C:\mafiaparsa\deploy\start-mafiaparsa.ps1        # یا run.ps1 برای تست
# بررسی:
curl.exe http://localhost:8030/api/health
```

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
