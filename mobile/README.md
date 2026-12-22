# اپلیکیشن موبایل (فاز سوم سند) — Flutter

کلاینت موبایل باریک روی همان API وب (`/api/...` و `/ws/room/{id}`): ورود با شماره موبایل و کد یک‌بارمصرف، لابی، اتاق انتظار و صفحه بازی (شب/روز/رأی‌گیری/دفاعیه/وصیت/چالش). اسکلت کامل این پوشه آماده است و با `flutter create .` بیلد می‌شود.

## پیش‌نیاز (روی ویندوز سرور یا سیستم توسعه)

1. نصب Flutter SDK: https://docs.flutter.dev/get-started/install/windows
2. `flutter doctor` باید بدون خطای Android toolchain باشد (Android Studio / SDK).

## اجرا و بیلد APK

```powershell
cd C:\mafiaparsa\mobile
flutter create . --platforms=android   # یک بار: فایل‌های پلتفرم android/ ساخته می‌شوند
flutter pub get

# آدرس سرور خودتان (پیش‌فرض: http://130.185.73.157:8030)
flutter run --dart-define=MAFIA_BASE_URL=http://130.185.73.157:8030

# بیلد نهایی
flutter build apk --release --dart-define=MAFIA_BASE_URL=http://130.185.73.157:8030
# خروجی: build/app/outputs/flutter-apk/app-release.apk
```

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
