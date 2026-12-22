"""Idempotent seed data: the role catalog and the initial scenarios of the
design document (classic, godfather, zodiac, interrogator, negotiation, mafia
night). Safe to run on every startup.

A scenario role with count == 0 means "auto-fill with the remaining citizens".
"""

from app.models import Role, Scenario, ScenarioRole, ScenarioVersion, Season, Tournament, utcnow

ROLES = [
    {
        "code": "citizen",
        "title": "شهروند ساده",
        "group": "citizen",
        "description": "هیچ قابلیت شبانه‌ای ندارد؛ با استدلال، گفت‌وگو و رأی صحیح به شهر کمک می‌کند.",
        "ability": None,
        "priority": 100,
    },
    {
        "code": "doctor",
        "title": "پزشک",
        "group": "citizen",
        "description": "هر شب یک نفر (حتی خودش) را انتخاب می‌کند و از حذف شبانه نجات می‌دهد.",
        "ability": "heal",
        "priority": 20,
        "execution_phase": "night",
    },
    {
        "code": "detective",
        "title": "کارآگاه",
        "group": "citizen",
        "description": "هر شب نقش یک نفر را بررسی می‌کند و مافیا بودن او را می‌فهمد؛ پدرخوانده شهروند دیده می‌شود.",
        "ability": "interrogate",
        "priority": 40,
        "execution_phase": "night",
    },
    {
        "code": "mafia",
        "title": "مافیای ساده",
        "group": "mafia",
        "description": "هر شب با هم‌تیمی‌ها یک نفر را برای حذف انتخاب می‌کند و روز وانمود می‌کند شهروند است.",
        "ability": "kill",
        "priority": 31,
        "execution_phase": "night",
    },
    {
        "code": "godfather",
        "title": "پدرخوانده",
        "group": "mafia",
        "description": "رهبر تیم مافیا؛ در بررسی کارآگاه به‌عنوان شهروند دیده می‌شود.",
        "ability": "kill",
        "priority": 30,
        "execution_phase": "night",
    },
    {
        "code": "natasha",
        "title": "ناتاشا",
        "group": "mafia",
        "description": "هر شب یک نفر (غیر مافیا) را ساکت می‌کند؛ اقدام شبانه آن فرد آن شب باطل می‌شود.",
        "ability": "silence",
        "priority": 10,
        "execution_phase": "night",
    },
    {
        "code": "joker",
        "title": "جوکر",
        "group": "neutral",
        "description": "نقش مستقل؛ اگر در رأی‌گیری روز از بازی حذف شود، برنده است.",
        "ability": None,
        "priority": 100,
        "win_condition": {"voted_out": True},
    },
    # ---- نقش‌های بازی اول پیوست (تفنگدار/نگهبان) و بازی دوم (سندیکا) ----
    {
        "code": "guard",
        "title": "نگهبان",
        "group": "citizen",
        "description": "هر شب یک نفر را از شلیک و حذف شبانه محافظت می‌کند؛ در برابر گروگان‌گیر هم هشدار می‌دهد.",
        "ability": "protect",
        "priority": 15,
        "execution_phase": "night",
    },
    {
        "code": "sniper",
        "title": "تفنگدار",
        "group": "citizen",
        "description": "دو گلوله در کل بازی دارد؛ هر شب می‌تواند با یکی از گلوله‌ها به یک بازیکن شلیک کند. اگر شهروندی را بزند اشتباه گران تمام می‌شود.",
        "ability": "shoot",
        "priority": 32,
        "execution_phase": "night",
    },
    {
        "code": "nakaver",
        "title": "ناکاور",
        "group": "citizen",
        "description": "سپر یک‌باره دارد؛ اولین شلیک/حذف شبانه به او اثر نمی‌کند و پس از آن سپر مصرف می‌شود.",
        "ability": None,
        "priority": 100,
    },
    {
        "code": "hostage_taker",
        "title": "گروگان‌گیر",
        "group": "mafia",
        "description": "هر شب یک بازیکن را گروگان می‌گیرد؛ آن بازیکن فردا نمی‌تواند صحبت کند.",
        "ability": "hostage",
        "priority": 25,
        "execution_phase": "night",
    },
    {
        "code": "nano",
        "title": "ناتو",
        "group": "mafia",
        "description": "تفنگدار تیم مافیا؛ در شلیک شبانه مافیا مشارکت می‌کند.",
        "ability": "kill",
        "priority": 31,
        "execution_phase": "night",
    },
    {
        "code": "shayad",
        "title": "شیاد",
        "group": "mafia",
        "description": "هر شب یک نفر را کلک می‌زند؛ اگر همان نفر هدف کارآگاه باشد، نتیجه استعلام به‌جای مافیا «شهروند» اعلام می‌شود.",
        "ability": "falsify",
        "priority": 26,
        "execution_phase": "night",
    },
    {
        "code": "investigator",
        "title": "محقق",
        "group": "citizen",
        "description": "هر شب یک نفر را نشان می‌گذارد؛ اگر محقق از بازی خارج شود، نفر نشان‌شده نیز همراه او از بازی خارج می‌شود.",
        "ability": "investigate",
        "priority": 30,
        "execution_phase": "night",
    },
    {
        "code": "researcher",
        "title": "بازپرس",
        "group": "citizen",
        "description": "هر شب اطلاعاتی درباره گروه یک بازیکن می‌گیرد؛ این اطلاعات ممکن است راست یا دروغ باشد.",
        "ability": "info",
        "priority": 35,
        "execution_phase": "night",
    },
    {
        "code": "bulletproof",
        "title": "رویین‌تن",
        "group": "citizen",
        "description": "هر شب از یک نفر محافظت می‌کند؛ اگر به آن نفر شلیک شود، به‌جای او خود رویین‌تن از بازی خارج می‌شود.",
        "ability": "protect",
        "priority": 16,
        "execution_phase": "night",
    },
]

DEFAULT_CONFIG = {
    "tie_rule": "no_execution",
    "reveal_role_on_death": True,
    "reveal_role_on_exec": True,
}

SCENARIOS = [
    {
        "name": "تست سریع (۴ نفره)",
        "code": "quick_test",
        "description": "برای آزمایش سریع کل جریان بازی با ۴ تا ۶ نفر (مثلاً چند تب مرورگر): پدرخوانده، پزشک، کارآگاه و شهروندها.",
        "min_players": 4, "max_players": 6,
        "roles": [("godfather", 1), ("doctor", 1), ("detective", 1), ("citizen", 0)],
        "config": DEFAULT_CONFIG,
    },
    {
        "name": "مافیای کلاسیک",
        "code": "classic",
        "description": "حالت پایه و پرکاربرد: پدرخوانده، مافیا، پزشک، کارآگاه و شهروندها. مناسب شروع و یادگیری بازی.",
        "min_players": 6, "max_players": 12,
        "roles": [("godfather", 1), ("mafia", 1), ("doctor", 1), ("detective", 1), ("citizen", 0)],
        "config": DEFAULT_CONFIG,
    },
    {
        "name": "پدرخوانده",
        "code": "godfather",
        "description": "مافیا با ناتاشا قوی‌تر می‌شود؛ ناتاشا هر شب یک شهروند کلیدی را ساکت می‌کند.",
        "min_players": 8, "max_players": 12,
        "roles": [("godfather", 1), ("natasha", 1), ("mafia", 1), ("doctor", 1), ("detective", 1), ("citizen", 0)],
        "config": DEFAULT_CONFIG,
    },
    {
        "name": "زادیاک",
        "code": "zodiac",
        "description": "با حضور جوکر مستقل؛ اگر جوکر در رأی‌گیری حذف شود کل شهر می‌بازد. بازی پرتنش و پرریسک.",
        "min_players": 9, "max_players": 12,
        "roles": [("godfather", 1), ("mafia", 2), ("natasha", 1), ("joker", 1), ("doctor", 1), ("detective", 1), ("citizen", 0)],
        "config": {**DEFAULT_CONFIG, "tie_rule": "random_exec"},
    },
    {
        "name": "بازپرس",
        "code": "interrogator",
        "description": "دو کارآگاه در شهر؛ اطلاع‌ات بیشتر اما خطر لو رفتن هم بیشتر است.",
        "min_players": 6, "max_players": 10,
        "roles": [("godfather", 1), ("mafia", 1), ("doctor", 1), ("detective", 2), ("citizen", 0)],
        "config": DEFAULT_CONFIG,
    },
    {
        "name": "مذاکره",
        "code": "negotiation",
        "description": "مافیا سه‌نفره با ناتاشا؛ نقش حذف‌شده‌ها در روز پنهان می‌ماند و ابهام بیشتر است.",
        "min_players": 9, "max_players": 12,
        "roles": [("godfather", 1), ("mafia", 2), ("natasha", 1), ("doctor", 1), ("detective", 1), ("citizen", 0)],
        "config": {**DEFAULT_CONFIG, "reveal_role_on_death": False},
    },
    {
        "name": "شب مافیا",
        "code": "mafia_night",
        "description": "بدون کارآگاه؛ سه مافیا در برابر شهر. فقط پزشک تکیه‌گاه شهروندهاست.",
        "min_players": 8, "max_players": 10,
        "roles": [("mafia", 3), ("doctor", 1), ("citizen", 0)],
        "config": DEFAULT_CONFIG,
    },
    # ---- دو بازی رسمی پیوست (کارت‌های sheet9 و sheet10) ----
    {
        "name": "تفنگدار و نگهبان (۹ نفره)",
        "code": "sniper_guard_9p",
        "description": "بازی اول پیوست: کارآگاه، تفنگدار (۲ گلوله)، نگهبان، پزشک، ناکاور و شهروند در برابر پدرخوانده، گروگان‌گیر و ناتو.",
        "min_players": 9, "max_players": 9,
        "roles": [("godfather", 1), ("hostage_taker", 1), ("nano", 1), ("sniper", 1),
                  ("guard", 1), ("doctor", 1), ("detective", 1), ("nakaver", 1), ("citizen", 1)],
        "config": {**DEFAULT_CONFIG, "sniper_bullets": 2},
    },
    {
        "name": "سندیکای ۱۰ نفره",
        "code": "syndicate_10p",
        "description": "بازی دوم پیوست: بازپرس، رویین‌تن، محقق، پزشک، کارآگاه و ۲ شهروند در برابر پدرخوانده، شیاد و ناتو.",
        "min_players": 10, "max_players": 10,
        "roles": [("godfather", 1), ("shayad", 1), ("nano", 1), ("researcher", 1),
                  ("bulletproof", 1), ("investigator", 1), ("doctor", 1), ("detective", 1), ("citizen", 2)],
        "config": {**DEFAULT_CONFIG, "research_false_rate": 0.25},
    },
]


def seed_all(db) -> None:
    # --- roles ---
    for data in ROLES:
        role = db.query(Role).filter(Role.code == data["code"]).first()
        if role is None:
            db.add(Role(**data))
    db.commit()

    role_by_code = {r.code: r for r in db.query(Role).all()}

    # --- scenarios + version 1 ---
    for data in SCENARIOS:
        scenario = db.query(Scenario).filter(Scenario.code == data["code"]).first()
        if scenario is not None:
            continue
        scenario = Scenario(
            name=data["name"],
            code=data["code"],
            description=data["description"],
            min_players=data["min_players"],
            max_players=data["max_players"],
            is_published=True,
        )
        db.add(scenario)
        db.flush()
        version = ScenarioVersion(scenario_id=scenario.id, version=1, config=data["config"], is_active=True)
        db.add(version)
        db.flush()
        for code, count in data["roles"]:
            db.add(ScenarioRole(scenario_version_id=version.id, role_id=role_by_code[code].id, count=count))
        scenario.current_version_id = version.id
    db.commit()

    # --- فصل رتبه‌بندی + جام شروع (مسابقات فصلی، فاز ۳ سند) ---
    from datetime import timedelta

    season = db.query(Season).filter(Season.is_active.is_(True)).first()
    if season is None:
        season = Season(name="فصل ۱ — زمستان", starts_at=utcnow(),
                        ends_at=utcnow() + timedelta(days=90), is_active=True)
        db.add(season)
        db.flush()
    if db.query(Tournament).filter(Tournament.status.in_(("open", "running"))).count() == 0:
        db.add(Tournament(season_id=season.id, name="جام مافیا پارسا",
                          prize_text="نشان قهرمانی فصل + قاب طلایی آواتار",
                          status="open", starts_at=utcnow(), ends_at=utcnow() + timedelta(days=30)))
    db.commit()
