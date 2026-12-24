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

## ۷) دامنه عمومی و WebSocket (مهم!)

بازی به‌صورت زنده از طریق **WebSocket** (`/ws/room/{id}`) کار می‌کند. اگر HTTP از دامنه باز می‌شود ولی
بعد از «شروع بازی» صفحه ثابت می‌ماند یا بنر قرمز «اتصال زنده برقرار نشد» می‌بینید، یعنی پروکسیِ دامنه
WebSocket را عبور نمی‌دهد.

**تشخیص در ۳۰ ثانیه:** در مرورگر `F12` → تب `Console` → وارد اتاق شوید.
اگر خطی مثل `WebSocket connection to 'wss://mafia.roseddoctor.ir/ws/room/...' failed` دیدید، همان است.
همچنین در لاگ سرور (`logs\uvicorn.log`) نباید خط `WebSocket /ws/room/...` دیده شود.

**راه‌حل‌ها به ترتیب سادگی:**

۱. **بدون پروکسی (ساده‌ترین و مطمئن‌ترین):** قاعده فایروال بخش ۳ را اعمال کنید و بازیکن‌ها با آدرس مستقیم
`http://<IP-سرور>:8030` وارد شوند — WebSocket هم مستقیم کار می‌کند.

۲. **پروکسی nginx:** در بلوک `server` یا `location` این چهار خط حیاتی است:

```nginx
location / {
    proxy_pass http://127.0.0.1:8030;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_set_header Host $host;
    proxy_read_timeout 3600s;
}
```

۳. **IIS روی ویندوز:** اول قابلیت WebSocket را فعال کنید:
`Server Manager → Add Roles and Features → Web Server (IIS) → Application Development → WebSocket Protocol`
سپس با نصب **URL Rewrite + Application Request Routing (ARR)** قانون Reverse Proxy به `127.0.0.1:8030` بسازید.

۴. **Cloudflare:** WebSocket به‌صورت پیش‌فرض عبور می‌کند؛ در پنل، `Network → WebSockets` باید On باشد
و ابر دامنه نارنجی (Proxied) باشد.

**بعد از اصلاح:** لاگ uvicorn باید موقع ورود به اتاق خط `INFO: ... "WebSocket /ws/room/..."` را نشان دهد —
این یعنی اتصال زنده درست شد و شروع بازی روی دامنه هم کار می‌کند.

## اجرای مقیم ۲۴/۷ (سرویس ویندوز بدون نرم‌افزار اضافه)

سرور بدون باز بودن هیچ پنجره‌ای اجرا می‌شود: با بوت ویندوز خودکار بالا می‌آید و اگر کرش کند تا یک دقیقه
خودش ری‌استارت می‌شود. پایه‌اش **Task Scheduler** است + یک واتچ‌داگ (`deploy\resident.ps1`) که هر ۳۰ ثانیه
سلامت سایت را چک می‌کند. هیچ نرم‌افزار جانبی (NSSM و…) لازم نیست.

```powershell
cd C:\mafiaparsa
.\deploy\mafia-service.ps1 -Install -Port 8030   # یک‌بار: نصب + شروع فوری (خودش Run as Admin می‌خواهد)
.\deploy\mafia-service.ps1 -Status               # وضعیت: تسک + سایت + راهنمای لاگ‌ها
.\deploy\mafia-service.ps1 -Stop                 # توقف موقت (سرور + واتچ‌داگ)
.\deploy\mafia-service.ps1 -Start                # شروع دوباره
.\deploy\mafia-service.ps1 -Restart
.\deploy\mafia-service.ps1 -Uninstall            # حذف از استارت بوت
```

جزئیات فنی:

- تسک `MafiaParsa` با حساب **SYSTEM** اجرا می‌شود (بدون نیاز به لاگین کاربر)، محدودیت ۷۲ ساعته پیش‌فرض
  Task Scheduler هم روی آن برداشته شده است؛ تریگر تکرار هر ۵ دقیقه اگر خودِ واتچ‌داگ مُرد آن را دوباره بالا می‌آورد.
- مسیر python موقع نصب در `deploy\service-config.json` ذخیره می‌شود (حساب SYSTEM ممکن است PATH متفاوتی داشته باشد).
- خروجی‌ها: `logs\resident.log` (رویدادها)، `logs\server.log` و `logs\server.err.log` (خروجی uvicorn) — با چرخش خودکار فایل.
- عیب‌یابی: اگر واتچ‌داگ سرور را بالا نبرد، ۱۵ خط آخر لاگ‌های سرور (علت خرابی) داخل `logs\resident.log`
  هم کپی می‌شود؛ `-Status` موقع DOWN همان خطاها را در کنسول هم نشان می‌دهد.
- عیب‌یابی کامل در یک دستور: `.\deploy\mafia-doctor.ps1` — نسخه اسکریپت‌ها، سلامت venv، فایل‌ها، تست
  import uvicorn، وضعیت پورت، خط فرمان تسک، لاگ‌ها و یک اجرای آزمایشی مخفی را چک می‌کند؛ اگر سروور سالم
  شد همان را روشن نگه می‌دارد (واتچ‌داگ آن را می‌پذیرد).
- `OTP_DEV_MODE` مثل `run.ps1` پیش‌فرض true می‌ماند (کد ورود روی صفحه لاگین نمایش داده می‌شود).
- برای آپدیت کد: سرور را `-Stop` کنید، فایل‌های جدید را بریزید، `fix-server.ps1` اجرا کنید و بعد `-Start`؛
  یا ساده‌تر: بعد از آپدیت فقط `mafia-service.ps1 -Restart`.

## دامنه و HTTPS (mafia.rosedoctor.ir)

HTTPS با **Caddy** انجام می‌شود: یک پروکسی کوچک که گواهی Let's Encrypt را خودکار می‌سازد و تمدید می‌کند
و ترافیک (از جمله WebSocket) به `127.0.0.1:8030` می‌رساند. اپ وب سراسر مسیر نسبی دارد، پس روی دامنه
بدون هیچ تغییر کدی کار می‌کند.

**مرحله ۱ — DNS (در پنل مدیریت دامنه):**
یک رکورد A بسازید:

| نوع | نام | مقدار |
|---|---|---|
| A | `mafia` | IP عمومی سرور (مثلاً `130.185.73.157`) |

و در فایروال/پنل ارائه‌دهنده سرور، پورت‌های **80** و **443** را از اینترنت باز کنید.

**مرحله ۲ — نصب پروکسی مقیم (روی سرور):**

```powershell
cd C:\mafiaparsa
.\deploy\mafia-proxy.ps1 -Install -Domain mafia.rosedoctor.ir -TargetPort 8030
.\deploy\mafia-proxy.ps1 -Status     # وضعیت گواهی و پروکسی
.\deploy\mafia-proxy.ps1 -Stop / -Start / -Restart / -Uninstall
```

- `caddy.exe` خودکار دانلود می‌شود؛ اگر دانلود گیر کرد، فایل آماده را در `C:\mafiaparsa\proxy\caddy.exe` بگذارید و دوباره `-Install` بزنید.
- تا وقتی DNS ست نشده، Caddy اجرا می‌شود ولی گواهی نمی‌گیرد و مدام تلاش می‌کند — بعد از ست شدن DNS چند دقیقه صبر کنید؛ لاگ: `logs\caddy.log`.
- تسک `MafiaParsaProxy` مثل تسک اصلی: با بوت بالا می‌آید و هر ۵ دقیقه چک می‌شود.
- بعد از فعال شدن HTTPS می‌توانید APK جدید را با `https://mafia.rosedoctor.ir` از تب Actions گیت‌هاب (ورودی `base_url`) دوباره بسازید.



