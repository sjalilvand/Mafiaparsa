# اپلیکیشن موبایل (فاز سوم سند) — Flutter

کلاینت موبایل باریک روی همان API وب (`/api/...` و `/ws/room/{id}`): ورود با شماره موبایل و کد یک‌بارمصرف، لابی، اتاق انتظار و صفحه بازی (شب/روز/رأی‌گیری/دفاعیه/وصیت/چالش). اسکلت کامل این پوشه آماده است و با `flutter create .` بیلد می‌شود.

## پیش‌نیاز (روی ویندوز سرور یا سیستم توسعه)

1. نصب Flutter SDK: https://docs.flutter.dev/get-started/install/windows
2. `flutter doctor` باید بدون خطای Android toolchain باشد (Android Studio / SDK).

## ساخت APK — دو راه

### راه ۱: GitHub Actions (بدون نصب هیچ‌چیز روی سرور — توصیه‌شده)
وورک‌فلو `.github/workflows/build-apk.yml` با هر پوشی که `mobile/` را تغییر دهد، APK رلیز را می‌سازد و:

- به‌عنوان artifact با نام `mafiaparsa-apk` و در **ریلیز دائمی `apk-latest`** منتشر می‌کند.
- آدرس سرور از ورودی `base_url` (پیش‌فرض `http://130.185.73.157:8030`) داخل APK پخته می‌شود.
- اجرای دستی: تب **Actions → Build APK → Run workflow** (نسخه و آدرس سرور قابل تغییر).

بعد از بیلد: فایل APK را دانلود کنید و از صفحه **«دانلود اپ»** سایت (فرم آپلود مدیر) منتشر کنید تا QR به آن اشاره کند.

### راه ۲: بیلد روی خود سرور (نیاز به SDK)
```powershell
cd C:\mafiaparsa
.\deploy\fix-mobile.ps1 -InstallPrereqs          # یک‌بار: نصب خودکار Flutter 3.27.4 + JDK17 + Android SDK (~4GB)
.\deploy\fix-mobile.ps1 -Build                   # بیلد + انتشار خودکار در صفحه دانلود/QR
.\deploy\fix-mobile.ps1 -InstallPrereqs -GradleMirror -Build   # اگر دانلود Gradle گیر کرد (میرور)
```
- اگر دانلود Flutter از گوگل گیر کرد، اسکریپت خودکار از میرور `flutter-io.cn` می‌گیرد و پاب‌پک‌ها هم میرور می‌شوند.
- APK خروجی: `mobile\build\app\outputs\flutter-apk\app-release.apk` و همچنین `backend\uploads\app` + meta.json.

## اجرا و بیلد سریع (خلاصه)

```powershell
.\deploy\fix-mobile.ps1 -Run                                     # اجرا روی گوشی/شبیه‌ساز
.\deploy\fix-mobile.ps1 -Build -AppVersion 1.0.1 -Notes "توضیح تغییرات"  # با شماره نسخه
.\deploy\fix-mobile.ps1 -BaseUrl http://192.168.1.10:8030 -Build # آدرس دلخواه سرور
```

## QR و صفحه دانلود

- منوی سایت **«دانلود اپ»** صفحه‌ای با **QR Code** دارد؛ تا وقتی APK منتشر نشده، QR به **نسخه مرورگر موبایل** اشاره می‌کند و بعد از انتشار به خود APK می‌رسد.
- هر بار `fix-mobile.ps1 -Build` اجرا کنید، APK جدید خودکار در همان صفحه منتشر و QR به‌روز می‌شود.
- بارگذاری دستی APK هم از همان صفحه برای مدیر امکان‌پذیر است (فایل در `backend\uploads\app` ذخیره می‌شود و با git پاک نمی‌شود).

## چرا در موبایل خطا می‌داد؟

اندروید ۹ به بالا دو محدودیت دارد که اپ را روی سرورِ `http://` (بدون HTTPS) از کار می‌اندازد:

1. **مسدودی cleartext:** ترافیک `http://` به‌صورت پیش‌فرض بسته است → خطای `SocketException` / «Connection closed» هنگام ورود.
2. **نبود مجوز INTERNET در APK رلیز:** فایل‌های پیش‌فرض `flutter create` این مجوز را فقط در نسخه debug می‌دهند.

`fix-mobile.ps1` هر دو را در `AndroidManifest.xml` اصلاح می‌کند؛ بدون آن اپِ رلیز هیچ درخواستی به سرور نمی‌تواند بفرستد. اگر بعد از این هم خطا دیدید:

- مطمئن شوید گوشی به همان سرور دسترسی دارد (آدرس `MAFIA_BASE_URL` را با `-BaseUrl` بدهید؛ هرگز `localhost` نگذارید).
- خطای دقیق را از صفحه ورود کپی کنید (`error` زیر فرم نمایش داده می‌شود).

## نکته‌ها

- در حالت توسعه سرور (`OTP_DEV_MODE=true`) کد یک‌بارمصرف در خود اپ نمایش داده می‌شود.
- صوت زنده (WebRTC) در وب با مرورگر انجام می‌شود؛ در موبایل نیازمند پلاگین `flutter_webrtc` است — ساختار `api_client.dart` آماده اتصال به همان `/ws/voice/{room_id}` است و این مرحله در فاز بعد اضافه می‌شود.
- اعلان‌های Push برای دعوت به اتاق و شروع بازی: با FCM در نسخه بعدی (endpointهای اعلان سمت سرور امروز آماده شد).
- برای iOS همان دستورها با `--platforms=ios` و در macOS اجرا می‌شود.

## ساختار

```
mobile/
├── pubspec.yaml
└── lib/
    ├── main.dart            # اپ، تم تاریک RTL، AuthState
    ├── api_client.dart      # REST (OTP/اتاق‌ها/بازی) + WS URL + ذخیره توکن
    ├── ws_service.dart      # کانال WebSocket اتاق
    └── screens/
        ├── login_screen.dart
        ├── lobby_screen.dart
        ├── room_screen.dart
        └── game_screen.dart
```

## اصلاحات نسخه فعلی (۲۲ دسامبر ۲۰۲۵)

- صفحه بازی موبایل: اتصال WebSocket حالا با `room_id` درست برقرار می‌شود (قبلاً `game_id` فرستاده می‌شد و رویدادهای زنده نمی‌رسیدند) + رویدادهای فاز/رأی/نتیجه صفحه را خودکار تازه می‌کنند.
- نشت Timer در صفحه بازی رفع شد (cancel در dispose).
- بقیه جریان (ورود OTP، لابی، اتاق انتظار، رأی‌گیری و اکشن‌های شب) بررسی و تأیید شد؛ تمام اندپوینت‌ها با بک‌اند هم‌خوان است.
