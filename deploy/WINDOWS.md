# راهنمای اجرا روی ویندوز سرور ۲۰۲۵ (بدون Docker)

این راهنما دقیقاً برای سناریوی شماست: مخزن در `C:\mafiaparsa`، ویندوز سرور ۲۰۲۵، PowerShell.

## ۱) به‌روزرسانی کد و اجرا — یک دستور

اسکریپت تعمیر همه‌کاره (حل تضاد git + بیلد فرانت‌اند + آزاد کردن پورت) و بعد اجرا:

```powershell
cd C:\mafiaparsa
.\deploy\fix-server.ps1 -Start -Port 8030
```

این اسکریپت به‌ترتیب:
1. مخزن را با آخرین نسخه گیت‌هاب یکی می‌کند (`git fetch` + `git reset --hard origin/main`) — تضاد `git pull` را خودکار حل می‌کند و `backend\.env`، `.venv` و لاگ‌ها دست‌نخورده می‌مانند.
2. اگر بیلد فرانت‌اند نبود یا قدیمی‌تر از کد فعلی بود → خودکار `npm install` + `npm run build`.
3. اگر پورت اشغال باشد و پروسه python قدیمی باشد → آن را می‌بندد (پروسه‌های غیر python را فقط هشدار می‌دهد).
4. بازی را روی `http://localhost:8030` بالا می‌آورد.

⚠️ **علت خطای `git pull` شما:** فایل ZIP را داخل خود مخزن extract کرده بودید؛ ZIP فقط برای یک پوشهٔ تازهٔ بدون git است. بعد از این به‌روزرسانی دیگر به ZIP نیازی نیست — همیشه همین اسکریپت را اجرا کنید.

معادل دستی همان کار:

```powershell
git fetch origin
git reset --hard origin/main
.\deploy\run.ps1 -Port 8030
```

و اگر فقط پورت اشغال است: `.\deploy\run.ps1 -Port 8030 -KillPort`

خطاهای قبلی فقط غلط تایپی بودند، نه مشکل سرور: `depoy/runps1` → `deploy\run.ps1`، `-ort` → `-Port`، و اجرا از ریشهٔ مخزن (`cd C:\mafiaparsa`).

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
