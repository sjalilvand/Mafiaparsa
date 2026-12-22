# مستندات API — مافیا پارسا

همه مسیرها با پیشوند `/api` هستند؛ مستندات تعاملی (OpenAPI/Swagger) روی `/docs` در دسترس است. احراز هویت با هدر `Authorization: Bearer <token>` انجام می‌شود.

## احراز هویت (USR)

| متد | مسیر | شرح |
| --- | --- | --- |
| POST | `/api/auth/login` | درخواست کد یک‌بارمصرف برای شماره موبایل؛ در حالت توسعه `dev_otp` در پاسخ برمی‌گردد |
| POST | `/api/auth/verify-otp` | تأیید کد و صدور توکن JWT (اگر کاربر جدید باشد `is_new_user=true`) |

## کاربران (USR)

| متد | مسیر | شرح |
| --- | --- | --- |
| GET | `/api/users/me` | پروفایل + آمار (سطح، برد/باخت، امتیاز فصل) |
| PATCH | `/api/users/me` | تغییر نام کاربری، تصویر، بیوگرافی |
| GET | `/api/users/search?q=` | جست‌وجوی کاربر برای دوستی |
| GET | `/api/users/me/friends` | دوستان + درخواست‌های دریافتی |
| POST | `/api/users/{id}/friend-request` | ارسال درخواست دوستی |
| POST | `/api/users/{id}/friend-respond?accept=` | پذیرش/رد درخواست |
| POST | `/api/users/{id}/block` | مسدودسازی کاربر مزاحم |
| GET | `/api/users/me/notifications` | اعلان‌ها |
| POST | `/api/users/me/notifications/read` | علامت‌گذاری همه به‌عنوان خوانده‌شده |
| GET | `/api/users/me/history` | سابقه بازی‌های کاربر |

## لابی و اتاق‌ها (ROOM)

| متد | مسیر | شرح |
| --- | --- | --- |
| GET | `/api/rooms` | فهرست اتاق‌های باز/در حال بازی با ظرفیت زنده |
| POST | `/api/rooms` | ساخت اتاق (عمومی/خصوصی، رمز، سناریو، زمان‌ها، گرداننده، تماشاگر، ورود در حین بازی، حداقل سطح) |
| GET | `/api/rooms/{id}` | جزئیات اتاق + اعضا + آمادگی |
| PUT | `/api/rooms/{id}` | تغییر تنظیمات (فقط میزبان، قبل از شروع) |
| POST | `/api/rooms/{id}/join` | ورود به اتاق (با رمز در صورت خصوصی بودن) |
| POST | `/api/rooms/join-by-code` | ورود با کد دعوت |
| POST | `/api/rooms/{id}/leave` | خروج (انتقال میزبانی در صورت خروج میزبان) |
| POST | `/api/rooms/{id}/ready` | اعلام/لغو آمادگی |
| POST | `/api/rooms/{id}/kick/{user_id}` | حذف بازیکن (میزبان) |
| POST | `/api/rooms/{id}/voice/mute-all` | قطع صدای همه (گرداننده/میزبان) |

## سناریوها و نقش‌ها (SCN / ROLE)

| متد | مسیر | شرح |
| --- | --- | --- |
| GET | `/api/scenarios` | سناریوهای منتشرشده + ترکیب نقش‌ها (عمومی) |
| GET | `/api/scenarios/{id}` | جزئیات یک سناریو |
| GET | `/api/roles` | کاتالوگ نقش‌ها با گروه، قابلیت و اولویت اجرا |

## بازی (GAME)

| متد | مسیر | شرح |
| --- | --- | --- |
| POST | `/api/rooms/{id}/start` | شروع بازی؛ توزیع نقش، شب معارفه و راه‌اندازی گرداننده خودکار (میزبان) |
| GET | `/api/games/{id}/state` | وضعیت مجاز بازی برای کاربر جاری (نقش‌ها فیلترشده، تایمر، رویدادها، وضعیت صوت) |
| POST | `/api/games/{id}/actions` | ثبت اقدام شبانه (`kill`، `heal`، `interrogate`، `silence`) |
| POST | `/api/games/{id}/votes` | ثبت/تغییر رأی؛ `target_gp_id=null` یعنی ممتنع |
| POST | `/api/games/{id}/advance` | رفتن به مرحله بعد (گرداننده/میزبان) |
| POST | `/api/games/{id}/pause` · `/resume` · `/cancel` | کنترل گرداننده |

## چت (CHAT)

| متد | مسیر | شرح |
| --- | --- | --- |
| GET | `/api/rooms/{id}/messages?channel=` | خواندن پیام‌ها (`public`، `spectator`، `mafia`، `private`) |
| POST | `/api/rooms/{id}/messages` | ارسال پیام؛ مجوزها بر اساس عضویت، نقش و مرحله بازی در سرور کنترل می‌شود |

## رتبه‌بندی و گزارش (RANK / گزارش)

| متد | مسیر | شرح |
| --- | --- | --- |
| GET | `/api/leaderboard` | جدول رتبه‌بندی فصلی (امتیاز، برد، درصد پیروزی) |
| POST | `/api/reports?reported_user_id=&reason=&room_id=` | ثبت گزارش تخلف |
| GET | `/api/reports/mine` | گزارش‌های ثبت‌شده توسط من |

## پنل مدیریت (ADMIN — نیازمند دسترسی مدیر)

| متد | مسیر | شرح |
| --- | --- | --- |
| GET | `/api/admin/dashboard` | آمار: کاربر آنلاین، اتاق فعال، بازی امروز، گزارش باز |
| GET/PUT | `/api/admin/users` · `/api/admin/users/{id}` | فهرست کاربران، مسدودسازی، ارتقا/سلب مدیریت |
| GET | `/api/admin/rooms` · POST `/api/admin/rooms/{id}/close` | مدیریت اتاق‌ها |
| GET | `/api/admin/scenarios` | همه سناریوها با نسخه‌ها |
| POST | `/api/admin/scenarios` | ایجاد سناریوی جدید با ترکیب نقش‌ها و اعتبارسنجی |
| POST | `/api/admin/scenarios/{id}/versions` | انتشار نسخه جدید (نسخه‌های قبلی و بازی‌های جاری دست‌نخورده می‌مانند) |
| POST | `/api/admin/scenarios/{id}/publish` | انتشار سناریو |
| GET/PUT | `/api/admin/reports` · `/api/admin/reports/{id}` | رسیدگی به گزارش‌های تخلف |
| GET | `/api/admin/audit-logs` | سوابق اقدامات مدیران |

## رویدادهای بلادرنگ (WebSocket)

اتصال اتاق: `GET /ws/room/{room_id}?token=<JWT>` — سیگنالینگ صوت: `GET /ws/voice/{room_id}?token=<JWT>`

رویدادهای سمت کلاینت:

| رویداد | شرح |
| --- | --- |
| `room.player_joined` / `room.player_left` | ورود/خروج یا قطع اتصال عضو |
| `game.started` | شروع بازی و شناسه بازی |
| `game.your_role` | کارت نقش خصوصی هر بازیکن |
| `game.mafia_team` | معرفی هم‌تیمی‌های مافیا (فقط به مافیا) |
| `game.phase_changed` | تغییر مرحله + متن گرداننده + زمان پایان |
| `game.timer_updated` | تیک هر ثانیه تایمر |
| `game.vote_started` | آغاز رأی‌گیری |
| `game.vote_result` | نتیجه رأی‌گیری (نفر حذف‌شده/تساوی) |
| `game.action_result` | نتیجه استعلام کارآگاه و ثبت اقدام (خصوصی) |
| `game.finished` | پایان بازی؛ برنده و نقش همه |
| `narrator.say` | متن اعلان گرداننده (برای تبدیل متن به گفتار سمت کلاینت) |
| `chat.message` | پیام چت |
| `voice.joined` / `voice.left` / `voice.mic` / `voice.speaking` / `voice.force_mute` | وضعیت صوت |
| `voice.signal` | عبور SDP/ICE بین همتایان WebRTC |
