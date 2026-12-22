import React, { useEffect, useState } from "react";
import { api } from "../api";

export interface AvatarConfig {
  bg: string;
  face: string;
  hat: string;
  glasses: string;
  frame: string;
}

const FACE_OPTIONS = ["🕶️", "🧔", "🕵️", "😈", "🎩", "🧑‍💼"];

const ROLE_AVATARS = [
  { id: "padarkhande", label: "پدرخوانده", src: "/avatars/roles/padarkhande.png", frame: "don_frame" },
  { id: "karagah", label: "کارآگاه", src: "/avatars/roles/karagah.png", frame: "classic" },
  { id: "pezeshk", label: "پزشک", src: "/avatars/roles/pezeshk.png", frame: "classic" },
  { id: "mohaghegh", label: "محقق", src: "/avatars/roles/mohaghegh.png", frame: "classic" },
  { id: "bazpors", label: "بازپرس", src: "/avatars/roles/bazpors.png", frame: "classic" },
  { id: "ruyintan", label: "رویین‌تن", src: "/avatars/roles/ruyintan.png", frame: "crimson_syndicate" },
  { id: "nano", label: "نانو", src: "/avatars/roles/nano.png", frame: "crimson_syndicate" },
  { id: "shayad", label: "شیاد", src: "/avatars/roles/shayad.png", frame: "crimson_syndicate" },
  { id: "shahrvand", label: "شهروند ساده", src: "/avatars/roles/shahrvand.png", frame: "classic" },
];

const BG_OPTIONS = [
  { label: "عنابی سندیکا", value: "radial-gradient(circle at 30% 25%, #991b1b, #2a070b 72%)" },
  { label: "نوآر کلاسیک", value: "radial-gradient(circle at 30% 25%, #3f3f46, #09090b 75%)" },
  { label: "طلای پدرخوانده", value: "radial-gradient(circle at 30% 25%, #b45309, #1c1005 75%)" },
  { label: "شب نیویورک", value: "radial-gradient(circle at 30% 25%, #3730a3, #090d1f 75%)" },
];

const HAT_OPTIONS = [
  { label: "بدون کلاه", value: "" },
  { label: "کلاه فدورای مافیا", value: "کلاه فدورای مافیا" },
  { label: "تاج پدرخوانده", value: "تاج پدرخوانده" },
  { label: "کلاه کارآگاه", value: "کلاه کارآگاه" },
];

const GLASSES_OPTIONS = [
  { label: "عینک ساده", value: "عینک ساده" },
  { label: "عینک دودی سندیکا", value: "عینک دودی سندیکا" },
  { label: "تک‌چشمی اشرافی", value: "تک‌چشمی اشرافی" },
];

const FRAME_STYLES: Record<string, { label: string; border: string; glow: string; tag: string }> = {
  classic: {
    label: "کلاسیک نقره‌ای",
    border: "3px solid rgba(212,212,216,0.7)",
    glow: "0 0 24px rgba(161,161,170,0.28)",
    tag: "CLASSIC",
  },
  don_frame: {
    label: "قاب طلایی پدرخوانده",
    border: "4px solid #f59e0b",
    glow: "0 0 36px rgba(245,158,11,0.55)",
    tag: "DON GOLD",
  },
  crimson_syndicate: {
    label: "قاب سرخ سندیکا",
    border: "4px solid #ef4444",
    glow: "0 0 34px rgba(239,68,68,0.5)",
    tag: "SYNDICATE",
  },
};

export const AvatarBuilder: React.FC<{
  value: AvatarConfig;
  ownedFrames?: string[];
  onSave: (cfg: AvatarConfig) => Promise<void>;
}> = ({ value, ownedFrames = ["classic"], onSave }) => {
  const [cfg, setCfg] = useState<AvatarConfig>(value);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState("");

  // تصویرهای نقش از دیتابیس (آپلود ادمین) اولویت دارند؛ در نبودشان تصویر پیش‌فرض مخزن.
  const [roleSrcMap, setRoleSrcMap] = useState<Record<string, string>>({});
  useEffect(() => {
    api<{ role_key: string; avatar_url: string }[]>("/api/role-avatars")
      .then((rows) => {
        const m: Record<string, string> = {};
        for (const r of rows || []) {
          if (r?.role_key && r.avatar_url) m[r.role_key] = r.avatar_url.split("?")[0];
        }
        setRoleSrcMap(m);
      })
      .catch(() => {});
  }, []);

  const roleSrc = (r: { id: string; src: string }) => roleSrcMap[r.id] || r.src;

  const frameMeta = FRAME_STYLES[cfg.frame] || {
    label: cfg.frame,
    border: "4px solid #fbbf24",
    glow: "0 0 28px rgba(251,191,36,0.4)",
    tag: "VIP",
  };

  const activeRole = ROLE_AVATARS.find((r) => r.label === cfg.face);

  const randomize = () => {
    const bg = BG_OPTIONS[Math.floor(Math.random() * BG_OPTIONS.length)].value;
    const face = FACE_OPTIONS[Math.floor(Math.random() * FACE_OPTIONS.length)];
    const hat = HAT_OPTIONS[Math.floor(Math.random() * HAT_OPTIONS.length)].value;
    const glasses = GLASSES_OPTIONS[Math.floor(Math.random() * GLASSES_OPTIONS.length)].value;
    const frame = ownedFrames[Math.floor(Math.random() * ownedFrames.length)] || "classic";
    setCfg({ bg, face, hat, glasses, frame });
    setSavedMsg("");
  };

  const handleSave = async () => {
    setSaving(true);
    setSavedMsg("");
    try {
      await onSave(cfg);
      setSavedMsg("آواتار اختصاصی شما ذخیره شد.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      dir="rtl"
      style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))",
        gap: "28px",
        borderRadius: "28px",
        border: "1px solid rgba(245,158,11,0.35)",
        background: "linear-gradient(145deg, rgba(24,14,18,0.94), rgba(11,11,15,0.97))",
        padding: "28px",
        color: "#f4f4f5",
        boxShadow: "0 24px 60px rgba(0,0,0,0.65)",
      }}
    >
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "center",
          gap: "16px",
          padding: "24px",
          borderRadius: "22px",
          background: "rgba(9,9,11,0.65)",
          border: "1px solid rgba(255,255,255,0.08)",
        }}
      >
        <div style={{ fontSize: "11px", letterSpacing: "0.2em", color: "#fbbf24", fontWeight: 800 }}>
          {frameMeta.tag} • LIVE PREVIEW
        </div>

        <div
          style={{
            position: "relative",
            width: "196px",
            height: "196px",
            borderRadius: "50%",
            border: frameMeta.border,
            boxShadow: frameMeta.glow,
            background: cfg.bg,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            overflow: "hidden",
            textAlign: "center",
          }}
        >
          {activeRole ? (
            <img
              src={roleSrc(activeRole)}
              alt={activeRole.label}
              onError={(e) => {
                (e.currentTarget as HTMLImageElement).style.display = "none";
              }}
              style={{ width: "100%", height: "100%", objectFit: "cover" }}
            />
          ) : (
            <div style={{ fontSize: "62px", lineHeight: 1.05 }}>{cfg.face || "🕶️"}</div>
          )}
        </div>

        <div style={{ fontSize: "13px", color: "#fcd34d", fontWeight: 700 }}>
          {cfg.hat || "بدون کلاه"} • {cfg.glasses || "عینک ساده"} • قاب: {frameMeta.label}
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", gap: "6px", justifyContent: "center", maxWidth: "280px" }}>
          {ROLE_AVATARS.map((r) => (
            <button
              key={r.id}
              type="button"
              onClick={() => setCfg({ ...cfg, face: r.label, frame: r.frame })}
              style={{
                display: "flex",
                alignItems: "center",
                gap: "6px",
                padding: "4px 8px",
                borderRadius: "10px",
                border: cfg.face === r.label ? "1.5px solid #fbbf24" : "1px solid rgba(255,255,255,0.14)",
                background: "rgba(24,24,27,0.9)",
                color: "#fde68a",
                fontSize: "11px",
                cursor: "pointer",
              }}
            >
              <img
                src={roleSrc(r)}
                alt=""
                onError={(e) => {
                  (e.currentTarget as HTMLImageElement).style.display = "none";
                }}
                style={{ width: 26, height: 26, borderRadius: "50%", objectFit: "cover", background: "#3f3f46" }}
              />
              {r.label}
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={randomize}
          style={{
            padding: "8px 16px",
            borderRadius: "12px",
            border: "1px solid rgba(251,191,36,0.45)",
            background: "rgba(245,158,11,0.14)",
            color: "#fde68a",
            fontWeight: 800,
            fontSize: "12px",
            cursor: "pointer",
          }}
        >
          🎲 ترکیب تصادفی
        </button>
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: "18px", fontSize: "14px" }}>
        <h2 style={{ margin: 0, fontSize: "21px", fontWeight: 900, color: "#fbbf24" }}>
          استودیو ساخت آواتار
        </h2>

        <div>
          <label style={{ display: "block", marginBottom: "8px", color: "#fcd34d", fontWeight: 800 }}>
            چهره شخصیت
          </label>
          <div style={{ display: "flex", flexWrap: "wrap", gap: "8px" }}>
            {FACE_OPTIONS.map((f) => {
              const active = cfg.face === f;
              return (
                <button
                  key={f}
                  type="button"
                  onClick={() => setCfg({ ...cfg, face: f })}
                  style={{
                    width: "46px",
                    height: "46px",
                    borderRadius: "14px",
                    fontSize: "22px",
                    border: active ? "2px solid #fbbf24" : "1px solid rgba(255,255,255,0.14)",
                    background: active ? "rgba(245,158,11,0.22)" : "rgba(24,24,27,0.9)",
                    cursor: "pointer",
                  }}
                >
                  {f}
                </button>
              );
            })}
          </div>
        </div>

        <div>
          <label style={{ display: "block", marginBottom: "8px", color: "#fcd34d", fontWeight: 800 }}>
            نور و پس‌زمینه
          </label>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: "8px" }}>
            {BG_OPTIONS.map((b) => (
              <button
                key={b.label}
                type="button"
                onClick={() => setCfg({ ...cfg, bg: b.value })}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "10px",
                  padding: "8px 12px",
                  borderRadius: "12px",
                  border: cfg.bg === b.value ? "1.5px solid #fbbf24" : "1px solid rgba(255,255,255,0.14)",
                  background: "rgba(24,24,27,0.9)",
                  color: "#fff",
                  fontSize: "12px",
                  fontWeight: 700,
                  cursor: "pointer",
                }}
              >
                <span style={{ width: "20px", height: "20px", borderRadius: "50%", background: b.value }} />
                <span>{b.label}</span>
              </button>
            ))}
          </div>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", gap: "12px" }}>
          <div>
            <label style={{ display: "block", marginBottom: "6px", color: "#fcd34d", fontWeight: 700 }}>
              کلاه / پوشش
            </label>
            <select
              value={cfg.hat}
              onChange={(e) => setCfg({ ...cfg, hat: e.target.value })}
              style={{ width: "100%", borderRadius: "12px", border: "1px solid #3f3f46", background: "#18181b", color: "#fff", padding: "10px 12px" }}
            >
              {HAT_OPTIONS.map((h) => (
                <option key={h.label} value={h.value}>{h.label}</option>
              ))}
            </select>
          </div>

          <div>
            <label style={{ display: "block", marginBottom: "6px", color: "#fcd34d", fontWeight: 700 }}>
              عینک / اکسسوری
            </label>
            <select
              value={cfg.glasses}
              onChange={(e) => setCfg({ ...cfg, glasses: e.target.value })}
              style={{ width: "100%", borderRadius: "12px", border: "1px solid #3f3f46", background: "#18181b", color: "#fff", padding: "10px 12px" }}
            >
              {GLASSES_OPTIONS.map((g) => (
                <option key={g.label} value={g.value}>{g.label}</option>
              ))}
            </select>
          </div>
        </div>

        <div>
          <label style={{ display: "block", marginBottom: "6px", color: "#fcd34d", fontWeight: 700 }}>
            قاب خریداری‌شده
          </label>
          <select
            value={cfg.frame}
            onChange={(e) => setCfg({ ...cfg, frame: e.target.value })}
            style={{ width: "100%", borderRadius: "12px", border: "1px solid #3f3f46", background: "#18181b", color: "#fff", padding: "10px 12px" }}
          >
            {ownedFrames.map((f) => (
              <option key={f} value={f}>{FRAME_STYLES[f]?.label || f}</option>
            ))}
          </select>
        </div>

        <button
          type="button"
          disabled={saving}
          onClick={handleSave}
          style={{
            width: "100%",
            borderRadius: "14px",
            border: "none",
            background: "linear-gradient(90deg, #b91c1c, #f59e0b)",
            color: "#fff",
            fontWeight: 900,
            fontSize: "15px",
            padding: "13px",
            cursor: saving ? "wait" : "pointer",
          }}
        >
          {saving ? "در حال ذخیره..." : "ذخیره و اعمال آواتار"}
        </button>

        {savedMsg && <div style={{ color: "#86efac", fontWeight: 700 }}>{savedMsg}</div>}
      </div>
    </div>
  );
};
