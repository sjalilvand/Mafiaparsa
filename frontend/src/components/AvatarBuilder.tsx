import React, { useState } from "react";

export interface AvatarConfig {
  bg: string;
  face: string;
  hat: string;
  glasses: string;
  frame: string;
}

export const AvatarBuilder: React.FC<{
  value: AvatarConfig;
  ownedFrames?: string[];
  onSave: (cfg: AvatarConfig) => Promise<void>;
}> = ({ value, ownedFrames = ["classic"], onSave }) => {
  const [cfg, setCfg] = useState<AvatarConfig>(value);
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState("");

  const handleSave = async () => {
    setSaving(true);
    setSavedMsg("");
    try {
      await onSave(cfg);
      setSavedMsg("آواتار ذخیره شد.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      dir="rtl"
      style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))",
        gap: "24px",
        borderRadius: "24px",
        border: "1px solid rgba(245,158,11,0.3)",
        background: "rgba(15,14,18,0.9)",
        padding: "24px",
        color: "#f4f4f5",
      }}
    >
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: "12px" }}>
        <div
          style={{
            width: "164px",
            height: "164px",
            borderRadius: "50%",
            border: "4px solid rgba(251,191,36,0.8)",
            background: cfg.bg,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            gap: "6px",
            boxShadow: "0 12px 32px rgba(0,0,0,0.6)",
          }}
        >
          <div style={{ fontSize: "12px", color: "#fde68a" }}>{cfg.hat || "بدون کلاه"}</div>
          <div style={{ fontSize: "34px", lineHeight: 1 }}>{cfg.face || "🕶️"}</div>
          <div style={{ fontSize: "12px", color: "#e4e4e7" }}>{cfg.glasses || "عینک ساده"}</div>
        </div>
        <span style={{ fontSize: "12px", color: "#a1a1aa" }}>قاب فعال: {cfg.frame}</span>
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: "16px", fontSize: "14px" }}>
        <div>
          <label style={{ display: "block", marginBottom: "8px", color: "#fcd34d", fontWeight: 700 }}>
            رنگ پس‌زمینه
          </label>
          <div style={{ display: "flex", gap: "10px" }}>
            {["#3b0a11", "#18181b", "#451a03", "#1e1b4b"].map((bg) => (
              <button
                key={bg}
                type="button"
                onClick={() => setCfg({ ...cfg, bg })}
                style={{
                  width: "34px",
                  height: "34px",
                  borderRadius: "50%",
                  background: bg,
                  border: cfg.bg === bg ? "2px solid #fbbf24" : "1px solid rgba(255,255,255,0.3)",
                  cursor: "pointer",
                }}
              />
            ))}
          </div>
        </div>

        <div>
          <label style={{ display: "block", marginBottom: "6px", color: "#fcd34d", fontWeight: 700 }}>
            کلاه / پوشش
          </label>
          <select
            value={cfg.hat}
            onChange={(e) => setCfg({ ...cfg, hat: e.target.value })}
            style={{
              width: "100%",
              borderRadius: "12px",
              border: "1px solid #3f3f46",
              background: "#18181b",
              color: "#fff",
              padding: "10px 12px",
            }}
          >
            <option value="">بدون کلاه</option>
            <option value="کلاه فدورای مافیا">کلاه فدورای مافیا</option>
            <option value="تاج پدرخوانده">تاج پدرخوانده</option>
          </select>
        </div>

        <div>
          <label style={{ display: "block", marginBottom: "6px", color: "#fcd34d", fontWeight: 700 }}>
            قاب خریداری‌شده
          </label>
          <select
            value={cfg.frame}
            onChange={(e) => setCfg({ ...cfg, frame: e.target.value })}
            style={{
              width: "100%",
              borderRadius: "12px",
              border: "1px solid #3f3f46",
              background: "#18181b",
              color: "#fff",
              padding: "10px 12px",
            }}
          >
            {ownedFrames.map((f) => (
              <option key={f} value={f}>{f}</option>
            ))}
          </select>
        </div>

        <button
          type="button"
          disabled={saving}
          onClick={handleSave}
          style={{
            width: "100%",
            borderRadius: "12px",
            border: "none",
            background: "#f59e0b",
            color: "#09090b",
            fontWeight: 800,
            padding: "12px",
            cursor: "pointer",
          }}
        >
          {saving ? "در حال ذخیره..." : "ذخیره آواتار"}
        </button>

        {savedMsg && <div style={{ fontSize: "13px", color: "#86efac" }}>{savedMsg}</div>}
      </div>
    </div>
  );
};
