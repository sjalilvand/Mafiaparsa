# راهنمای نصب و استقرار (DEPLOYMENT)

## ۱. نصب و اجرا در ویندوز (PowerShell)

پیش‌نیازها: Git، Python 3.11+ و Node.js 18+ در PATH باشند.

```powershell
# کلون و نصب کامل (venv + وابستگی‌های بک‌اند + بیلد فرانت‌اند)
git clone https://github.com/sjalilvand/Mafiaparsa.git
cd Mafiaparsa
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\deploy\install.ps1

# اجرا (بک‌اند و فرانت‌اند با هم روی پورت 8000)
.\deploy\run.ps1            # پورت دلخواه: .\deploy\run.ps1 -Port 9000
```

سرویس روی `http://localhost:8000` بالا می‌آید؛ مستندات تعاملی API روی `/docs` است.
در اجرای اول، دیتابیس SQLite (`backend/mafia.db`) به‌صورت خودکار ساخته و نقش‌ها و سناریوهای اولیه درج (seed) می‌شوند.

حالت توسعه:

```powershell
.\deploy\run-dev.ps1   # بک‌اند :8000 با reload + فرانت‌اند :5173 با hot-reload
```

## ۲. استقرار با Docker Compose

```powershell
docker compose up -d --build
```

| سرویس | آدرس | شرح |
| --- | --- | --- |
| `frontend` (nginx) | `http://localhost:8080` | وب اپلیکیشن؛ `/api` و `/ws` به بک‌اند پروکسی می‌شود |
| `backend` (uvicorn) | `http://localhost:8000` | API + مستندات؛ به PostgreSQL وصل است |
| `db` (PostgreSQL 16) | داخل شبکه compose | داده در volume `pgdata` ماندگار است |

## ۳. متغیرهای محیطی

| متغیر | پیش‌فرض | شرح |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./mafia.db` | برای PostgreSQL: `postgresql+psycopg2://user:pass@host:5432/mafia` |
| `SECRET_KEY` | `dev-secret-change-me-in-production` | **در تولید حتماً مقدار تصادفی ۳۲+ بایتی** |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | عمر توکن JWT |
| `OTP_DEV_MODE` | `true` | `false` = ارسال واقعی پیامک (باید `send_sms` را تکمیل کنید) |
| `OTP_EXPIRE_SECONDS` | `120` | انقضای کد |
| `ADMIN_PHONE` | خالی | این شماره در اولین ورود مدیر سامانه می‌شود |
| `CORS_ORIGINS` | `*` | در تولید به دامنه خود محدود کنید |

## ۴. چک‌لیست تولید (قبل از انتشار عمومی)

1. `SECRET_KEY` قوی و `OTP_DEV_MODE=false`؛ اتصال درگاه پیامک در `backend/app/auth/otp.py`.
2. `ADMIN_PHONE` شماره مدیر سامانه؛ سپس در پنل `/admin` سایر مدیران را اضافه کنید.
3. PostgreSQL به‌جای SQLite (فایل `migrations/001_initial.sql` برای مرجع DBA ضمیمه است؛ ایجاد خودکار جدول‌ها در اولین اجرا انجام می‌شود).
4. HTTPS پشت nginx/Load Balancer و محدودسازی `CORS_ORIGINS`.
5. WebRTC صوت روی اینترنت واقعی به STUN/TURN نیاز دارد؛ لیست ICE در `frontend/src/voice.ts` (در مقیاس بالا، سرویس LiveKit/Janus طبق سند بخش ۸ توصیه می‌شود).
6. مانیتورینگ: `/api/health` برای Health-Check و لاگ uvicorn؛ اتصال Prometheus/Grafana در فاز بعدی سند.
7. پشتیبان‌گیری دوره‌ای از دیتابیس و نگهداری `audit_logs`.

## ۵. عیب‌یابی سریع

| نشانه | علت محتمل | راه‌حل |
| --- | --- | --- |
| خطای سرور (500) هنگام «شروع بازی» روی Docker/PostgreSQL | نسخه‌های قدیمی‌تر: درج `round_id=0` در `game_events` که قید FK را در PostgreSQL نقض می‌کرد (SQLite آن را نادیده می‌گرفت و تست‌ها را گول می‌زد) | با `git pull` و `docker compose up -d --build` نسخه جدید را اجرا کنید؛ داده‌های نیمه‌ساخته قبلی بی‌ضررند و اتاق جدید بسازید |
| کنسول مرورگر: `/api/rooms/undefined` با خطای 422 | نسخه قدیمی فرانت‌اند بعد از «عضویت تکراری» یا اتاق رمزدار به `/room/undefined` می‌رفت | با `git pull` و rebuild فرانت‌اند حل می‌شود؛ ورود با کد حالا رمز هم می‌پرسد و عضویت تکراری به خود اتاق هدایت می‌کند |
| صفحه سفید در فایرفاکس (اما کروم/اج سالم) | کش قدیمی `index.html` به asset با هش قدیمی اشاره می‌کند که بعد از rebuild حذف شده | نسخه جدید `nginx.conf` برای index.html هدر `no-store` دارد؛ یک بار با Ctrl+Shift+R بازخوانی کنید |
| `failed to bind 0.0.0.0:8000` / `winerror 10013` در run.ps1 | کانتینرهای Docker پورت 8000 را نگه داشته‌اند یا پورت در بازه رزرو Hyper-V است | `docker compose down` سپس run.ps1؛ یا `.\deploy\run.ps1 -Port 8001`؛ بازه‌های رزرو: `netsh interface ipv4 show excludedportrange protocol=tcp` |
| بیلد فرانت‌اند: `Invalid PostCSS Plugin found at plugins[0]` | فایل سرگردان `postcss.config.mjs` در پوشه والد (مثلاً `D:\Projects\postcss.config.mjs`) که Vite آن را پیدا می‌کند | از نسخه جدید مخزن استفاده کنید: `vite.config.ts` با `css.postcss={}` کانفیگ پوشه‌های والد را نادیده می‌گیرد؛ یا آن فایل را حذف/تغییرنام دهید |
| `ModuleNotFoundError: No module named 'sqlalchemy'` هنگام run.ps1 | اجرای uvicorn با پایتون سیستم به‌جای venv (معمولاً install و run از دو پوشه متفاوت اجرا شده‌اند) | نسخه جدید run.ps1 خودش venv را می‌سازد و بررسی می‌کند؛ فقط مطمئن شوید install و run از **یک** پوشه مخزن اجرا می‌شوند |
| کلون تو در تو (`Mafiaparsa\mafia-platform\…`) | اجرای install.ps1 از پوشه‌ای که خودش کلون است، با نسخه قدیمی اسکریپت | نسخه جدید در همان مخزن نصب می‌کند؛ کلون‌های اضافه را حذف کنید |
| دکمه «شروع بازی» فعال نمی‌شود | تعداد بازیکن خارج از محدوده سناریو، یا بازیکنانی که آماده اعلام نکرده‌اند | پیام شرط‌ها بالای دکمه نمایش داده می‌شود؛ برای تست کم‌نفره از سناریوی «تست سریع (۴ نفره)» استفاده کنید |
| صفحه سفید روی :8000 | `frontend/dist` ساخته نشده | `cd frontend && npm install && npm run build` سپس ری‌استارت |
| خطای «Missing tools» در install.ps1 | نبود Git/Python/Node | نصب پیش‌نیازها و بازکردن مجدد PowerShell |
| کد ورود نمی‌رسد | `OTP_DEV_MODE=false` بدون درگاه پیامک | مؤقتاً `true` کنید یا درگاه پیامک را وصل کنید |
| صوت کار نمی‌کند بین دو دستگاه | مرورگرها اجازه میکروفون را فقط روی HTTPS می‌دهند (localhost استثناست) + نبود مسیر ICE در NAT سخت | تست چنددستگاهی با HTTPS؛ افزودن TURN server در `voice.ts` |
| ورود مافیای هم‌تیمی به چت مافیا خطا می‌دهد | مرحله شب نیست یا بازیکن حذف شده | طبق قوانین، چت مافیا فقط برای مافیای زنده است |

## ۶. بعد از استقرار با Docker

سناریوی جدید «تست سریع (۴ نفره)» در نخستین اجرای مجدد بک‌اند به‌صورت خودکار به دیتابیس اضافه می‌شود:

```powershell
git pull
docker compose up -d --build        # یا فقط: docker compose restart backend
```
