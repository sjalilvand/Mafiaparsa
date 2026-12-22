import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";

interface ApiScenario {
  id?: number;
  name: string;
  description?: string;
  min_players?: number;
  max_players?: number;
}

interface RoleCardInfo {
  name: string;
  team: "شهروند" | "مافیا";
  badge: string;
  summary: string;
}

interface ScenarioCatalogItem {
  key: string;
  title: string;
  playerCountLabel: string;
  tag: string;
  accent: string;
  description: string;
  roles: RoleCardInfo[];
}

const FEATURED_SCENARIOS: ScenarioCatalogItem[] = [
  {
    key: "syndicate-9-guard-sniper",
    title: "سناریوی نگهبان و تکاور (جدید)",
    playerCountLabel: "۹ نفره",
    tag: "NEW • TACTICAL",
    accent: "#3b82f6",
    description:
      "سناریویی پرهیجان با تمرکز بر محافظت چندلایه، گروگان‌گیری شبانه، تفنگ‌های روزانه و تقابل مستقیم تکاور با پدرخوانده.",
    roles: [
      { name: "پزشک", team: "شهروند", badge: "🩺", summary: "نجات شبانه؛ در صورت ۸ نفر یا بیشتر تا ۲ نفر و در ۷ نفر یا کمتر ۱ نفر را نجات می‌دهد." },
      { name: "نگه‌بان", team: "شهروند", badge: "🛡️", summary: "از ۱ تا ۲ بازیکن در برابر گروگان‌گیر محافظت می‌کند و در روز زره دارد." },
      { name: "تفنگدار", team: "شهروند", badge: "🔫", summary: "تا ۲ تفنگ (مشقی یا جنگی) می‌دهد؛ تفنگ فقط در روز قابل استفاده است." },
      { name: "کارآگاه", team: "شهروند", badge: "🕵️", summary: "استعلام مافیا/شهروند می‌گیرد؛ استعلام پدرخوانده منفی است." },
      { name: "تکاور", team: "شهروند", badge: "🎯", summary: "در صورت شلیک مافیا شلیک متقابل دارد؛ در برابر پدرخوانده مصون است." },
      { name: "شهروند ساده", team: "شهروند", badge: "🧑", summary: "با تحلیل گفتگوها و رأی‌گیری اعضای مافیا را شناسایی می‌کند." },
      { name: "گروگان‌گیر", team: "مافیا", badge: "🎭", summary: "یک شهروند را انتخاب می‌کند؛ اگر نقش‌دار باشد توان شبانه‌اش مختل می‌شود." },
      { name: "ناتو", team: "مافیا", badge: "💣", summary: "یک بار با اجازه مافیا نقش دقیق شهروند را حدس می‌زند؛ در آن شب شلیک مافیا لغو می‌شود." },
      { name: "پدرخوانده", team: "مافیا", badge: "👑", summary: "رهبر تیم مافیا و تصمیم‌گیرنده نهایی شلیک؛ در استعلام منفی و در برابر تکاور مصون است." },
    ],
  },
  {
    key: "syndicate-10-image",
    title: "سندیکای ۱۰ نفره",
    playerCountLabel: "۱۰ نفره",
    tag: "CLASSIC+",
    accent: "#f59e0b",
    description:
      "ترکیب تحقیقاتی و پرتنش شامل بازپرس، رویین‌تن، محقق، شیاد و نانو همراه با ۲ شهروند ساده.",
    roles: [
      { name: "بازپرس", team: "شهروند", badge: "⚖️", summary: "شب‌ها دو نفر را انتخاب می‌کند تا در روز رأی‌گیری اعدام یا عفو شوند." },
      { name: "رویین‌تن", team: "شهروند", badge: "💪", summary: "در برابر شلیک شب مافیا مقاوم است اما در رأی‌گیری روز خارج می‌شود." },
      { name: "محقق", team: "شهروند", badge: "📖", summary: "در صورت خروج، هدف شبانه خود را (در صورت نقش خاص مافیا) همراه می‌برد." },
      { name: "پزشک", team: "شهروند", badge: "🩺", summary: "نجات شبانه و حداکثر ۲ بار نجات خود در طول بازی." },
      { name: "کارآگاه", team: "شهروند", badge: "🔍", summary: "استعلام شبانه؛ پدرخوانده منفی است و شیاد می‌تواند استعلام را مختل کند." },
      { name: "شهروند ساده (×۲)", team: "شهروند", badge: "👥", summary: "دو بازیکن بدون قدرت شبانه با نقش کلیدی در رأی‌گیری روز." },
      { name: "نانو", team: "مافیا", badge: "🕶️", summary: "یک بار به‌جای شلیک شبانه، نقش دقیق شهروند را حدس می‌زند." },
      { name: "شیاد", team: "مافیا", badge: "🃏", summary: "اگر هدفش کارآگاه باشد، استعلام‌های آن شب را برای شهر آشکار می‌کند." },
      { name: "پدرخوانده", team: "مافیا", badge: "👑", summary: "رهبر مافیا با استعلام منفی و قابلیت مذاکره." },
    ],
  },
];

export default function ScenariosPage() {
  const navigate = useNavigate();
  const [apiScenarios, setApiScenarios] = useState<ApiScenario[]>([]);
  const [selectedKey, setSelectedKey] = useState<string>(FEATURED_SCENARIOS[0].key);
  // نقشه نام نقش → تصویر آپلودشده در دیتابیس (مقصد: عکس‌های شما به‌جای ایموجی)
  const [roleImageByName, setRoleImageByName] = useState<Record<string, string>>({});

  useEffect(() => {
    api<ApiScenario[]>("/api/scenarios")
      .then((rows) => {
        if (Array.isArray(rows)) setApiScenarios(rows);
      })
      .catch(() => {});
    api<{ role_key: string; role_name_fa: string; avatar_url: string }[]>("/api/role-avatars")
      .then((rows) => {
        const m: Record<string, string> = {};
        for (const r of rows || []) {
          if (r?.role_name_fa && r?.avatar_url) m[r.role_name_fa] = r.avatar_url.split("?")[0];
        }
        setRoleImageByName(m);
      })
      .catch(() => {});
  }, []);

  const current = FEATURED_SCENARIOS.find((s) => s.key === selectedKey) || FEATURED_SCENARIOS[0];

  // تطبیق نام نقش: اول دقیق («کارآگاه (تکاور)»)، بعد بدون داخل پرانتز («کارآگاه»)
  const roleImage = (name: string): string | null => {
    if (roleImageByName[name]) return roleImageByName[name];
    const stripped = name.replace(/\s*[（(].*?[)）]\s*/g, "").trim();
    return roleImageByName[stripped] || null;
  };

  return (
    <div dir="rtl" style={{ maxWidth: 1140, margin: "28px auto", padding: "0 18px 56px", color: "#f4f4f5" }}>
      <div
        style={{
          borderRadius: 24,
          padding: "26px 28px",
          border: "1px solid rgba(245,158,11,0.35)",
          background: "linear-gradient(135deg, rgba(127,29,29,0.42), rgba(15,14,20,0.96))",
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 16,
        }}
      >
        <div>
          <div style={{ fontSize: 12, color: "#fbbf24", fontWeight: 800 }}>MAFIA PARSA • SCENARIO ATLAS</div>
          <h1 style={{ margin: "6px 0 4px", fontSize: 30, fontWeight: 900, color: "#fff" }}>سناریوهای بازی</h1>
          <p style={{ margin: 0, fontSize: 13, color: "#d4d4d8" }}>
            بررسی گرافیکی ترکیب تیم‌ها، نقش‌ها و قوانین هر سناریو پیش از ساخت اتاق.
          </p>
        </div>
        <button
          type="button"
          className="btn primary"
          onClick={() => navigate("/rooms/new")}
          style={{ fontWeight: 800 }}
        >
          + ساخت اتاق با این سناریو
        </button>
      </div>

      {/* انتخابگر سناریوها */}
      <div
        style={{
          marginTop: 20,
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))",
          gap: 14,
        }}
      >
        {FEATURED_SCENARIOS.map((sc) => {
          const active = sc.key === current.key;
          return (
            <button
              key={sc.key}
              type="button"
              onClick={() => setSelectedKey(sc.key)}
              style={{
                textAlign: "right",
                borderRadius: 20,
                padding: "18px 20px",
                cursor: "pointer",
                color: "#fff",
                border: active ? `2px solid ${sc.accent}` : "1px solid rgba(255,255,255,0.12)",
                background: active
                  ? "linear-gradient(150deg, rgba(30,41,59,0.95), rgba(15,14,20,0.98))"
                  : "rgba(18,18,24,0.9)",
              }}
            >
              <div style={{ fontSize: 11, color: sc.accent, fontWeight: 800 }}>
                {sc.tag} • {sc.playerCountLabel}
              </div>
              <div style={{ marginTop: 6, fontSize: 18, fontWeight: 900 }}>{sc.title}</div>
              <div style={{ marginTop: 6, fontSize: 12, color: "#a1a1aa", lineHeight: 1.7 }}>{sc.description}</div>
            </button>
          );
        })}
      </div>

      {/* تشریح گرافیکی نقش‌های سناریوی انتخاب‌شده */}
      <div
        style={{
          marginTop: 24,
          borderRadius: 24,
          padding: 24,
          border: "1px solid rgba(255,255,255,0.12)",
          background: "rgba(13,13,18,0.95)",
        }}
      >
        <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
          <div>
            <h2 style={{ margin: 0, fontSize: 22, color: "#fbbf24" }}>{current.title}</h2>
            <div style={{ fontSize: 13, color: "#d4d4d8", marginTop: 4 }}>{current.description}</div>
          </div>
          <span className="chip primary">{current.playerCountLabel}</span>
        </div>

        <div
          style={{
            marginTop: 20,
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(250px, 1fr))",
            gap: 14,
          }}
        >
          {current.roles.map((r) => {
            const isMafia = r.team === "مافیا";
            return (
              <div
                key={r.name}
                style={{
                  borderRadius: 18,
                  padding: 16,
                  border: isMafia ? "1px solid rgba(239,68,68,0.5)" : "1px solid rgba(59,130,246,0.45)",
                  background: isMafia
                    ? "linear-gradient(160deg, rgba(127,29,29,0.42), rgba(20,12,14,0.95))"
                    : "linear-gradient(160deg, rgba(30,58,138,0.36), rgba(15,23,42,0.95))",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  {(() => {
                    const img = roleImage(r.name);
                    return img ? (
                      <img
                        src={img}
                        alt={r.name}
                        onError={(e) => {
                          (e.currentTarget as HTMLImageElement).style.display = "none";
                        }}
                        style={{ width: 46, height: 46, borderRadius: "50%", objectFit: "cover", border: "2px solid rgba(245,158,11,0.6)", background: "#18181b" }}
                      />
                    ) : (
                      <span style={{ fontSize: 22 }}>{r.badge}</span>
                    );
                  })()}
                  <span className={`chip ${isMafia ? "danger" : "success"}`}>{r.team}</span>
                </div>
                <div style={{ marginTop: 10, fontSize: 17, fontWeight: 900, color: "#fff" }}>{r.name}</div>
                <p style={{ margin: "6px 0 0", fontSize: 12.5, lineHeight: 1.75, color: "#e4e4e7" }}>{r.summary}</p>
              </div>
            );
          })}
        </div>
      </div>

      {/* سناریوهای ثبت‌شده در دیتابیس */}
      {apiScenarios.length > 0 && (
        <div style={{ marginTop: 24 }}>
          <h3 style={{ color: "#fbbf24", marginBottom: 10 }}>سناریوهای فعال در سرور</h3>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
            {apiScenarios.map((s, idx) => (
              <div key={s.id ?? idx} className="chip">
                {s.name} ({s.min_players ?? "?"}-{s.max_players ?? "?"} نفر)
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

