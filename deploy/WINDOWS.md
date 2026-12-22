# راهنمای اجرا روی ویندوز سرور ۲۰۲۵ (بدون Docker)

این راهنما دقیقاً برای سناریوی شماست: مخزن در `C:\mafiaparsa`، ویندوز سرور ۲۰۲۵، PowerShell.

## ۱) به‌روزرسانی کد و اجرا — دستورهای صحیح

```powershell
cd C:\mafiaparsa
git pull --no-edit
.\deploy\run.ps1 -Port 8030
```

⚠️ خطاهایی که دیدید فقط غلط تایپی بودند، نه مشکل سرور:

| اشتباه | درست |
|---|---|
| `.\depoy\runps1` | `.\deploy\run.ps1` (d و l جا افتاده بود) |
| `-ort 800` | `-Port 8030` (P جا افتاده بود) |
| اجرا از `C:\mafiaparsa\frontend` | اول `cd C:\mafiaparsa` (ریشه مخزن) |

اگر از هر پوشه‌ای می‌خواهید اجرا کنید، مسیر مطلق بدهید:

```powershell
& C:\mafiaparsa\deploy\run.ps1 -Port 8030
```

## ۲) حالت دائمی/تولیدی (پیشنهادی برای سرور)

`run.ps1` برای تست است و پنجره باز می‌ماند. برای اجرای واقعی با لاگ دائمی:

```powershell
& C:\mafiaparsa\deploy\start-mafiaparsa.ps1          # پورت پیش‌فرض 8030
& C:\mafiaparsa\deploy\start-mafiaparsa.ps1 -Port 8000   # یا پورت دلخواه
```

- تنظیمات از `C:\mafiaparsa\backend\.env` خوانده می‌شود (اتصال PostgreSQL، حالت OTP و ...).
- لاگ‌ها: `C:\mafiaparsa\logs\uvicorn.log`
- اگر venv نباشد، خودش اول `install.ps1` را اجرا می‌کند.

## ۳) باز کردن فایروال برای بازیکن‌ها

```powershell
New-NetFirewallRule -DisplayName "MafiaParsa 8030" -Direction Inbound -Protocol TCP -LocalPort 8030 -Action Allow
```

بعد از این، بازیکن‌ها با `http://<IP-سرور>:8030` وارد می‌شوند.

## ۴) صوت در NAT سخت (TURN) روی ویندوز

به `deploy\turn\README_TURN.md` بخش «ویندوز سرور ۲۰۲۵» مراجعه کنید — خلاصه:
ساده‌ترین راه یک خط به `backend\.env` است:

```
VOICE_ICE_SERVERS_JSON=[{"urls":"turn:<آدرس-سرویس-or-VPS>:3478","username":"mafia","credential":"<رمز>"}]
```

و ری‌استارت بک‌اند. STUN عمومی گوگل تا وقتی TURN ست نشده همیشه فعال است.

## ۵) چک سلامت

```powershell
curl.exe http://localhost:8030/api/health
curl.exe http://localhost:8030/api/seasons/current
```

پاسخ `"status":"ok"` یعنی بک‌اند و پایگاه‌داده سالم‌اند.

## ۶) اپ موبایل (اختیاری)

```powershell
cd C:\mafiaparsa\mobile
flutter create . --platforms=android
flutter pub get
flutter build apk --release --dart-define=MAFIA_BASE_URL=http://<IP-سرور>:8030
```

(نیازمند نصب Flutter SDK — جزئیات در `mobile\README.md`)
