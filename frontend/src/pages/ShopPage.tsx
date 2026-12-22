import React, { useEffect, useState } from "react";
import { getToken } from "../api";

interface CoinPack {
  code: string;
  title: string;
  subtitle?: string;
  badge?: string;
  coins: number;
  price_toman: number;
}

interface AvatarItem {
  id: number;
  slug: string;
  title: string;
  category: string;
  rarity?: string;
  icon?: string;
  accent?: string;
  price_coins: number;
  owned?: boolean;
}

function authHeaders(): HeadersInit {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export const ShopPage: React.FC = () => {
  const [tab, setTab] = useState<"all" | "coins" | "avatars">("all");
  const [packs, setPacks] = useState<CoinPack[]>([]);
  const [avatars, setAvatars] = useState<AvatarItem[]>([]);
  const [coins, setCoins] = useState<number | null>(null);
  const [toast, setToast] = useState<{ type: "ok" | "err"; text: string } | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const loadShop = async () => {
    const [pData, aData, meData] = await Promise.all([
      fetch("/api/shop/coins/packs", { headers: authHeaders() })
        .then((r) => (r.ok ? r.json() : { packs: [] }))
        .catch(() => ({ packs: [] })),
      fetch("/api/shop/avatars", { headers: authHeaders() })
        .then(async (r) => (r.ok ? r.json() : { items: [] }))
        .catch(() => ({ items: [] })),
      fetch("/api/shop/me", { headers: authHeaders() })
        .then((r) => (r.ok ? r.json() : null))
        .catch(() => null),
    ]);
    setPacks(Array.isArray(pData?.packs) ? pData.packs : []);
    setAvatars(Array.isArray(aData?.items) ? aData.items : []);
    if (typeof meData?.coins === "number") setCoins(meData.coins);
  };

  useEffect(() => {
    void loadShop();
  }, []);

  const showToast = (type: "ok" | "err", text: string) => {
    setToast({ type, text });
    window.setTimeout(() => {
      setToast((prev) => (prev?.text === text ? null : prev));
    }, 4500);
  };

  const handleBuyCoins = async (pack: CoinPack) => {
    setBusyId(pack.code);
    try {
      const r = await fetch("/api/shop/coins/buy", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
        body: JSON.stringify({ pack_code: pack.code }),
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) {
        showToast("err", data?.detail || "خطا در ثبت خرید سکه.");
        return;
      }
      if (typeof data?.coins === "number") setCoins(data.coins);
      showToast("ok", `${pack.title} با موفقیت به کیف‌پول اضافه شد.`);
    } catch {
      showToast("err", "ارتباط با سرور برقرار نشد.");
    } finally {
      setBusyId(null);
    }
  };

  const handleBuyAvatar = async (item: AvatarItem) => {
    const key = `av_${item.id}`;
    setBusyId(key);
    try {
      const r = await fetch(`/api/shop/avatars/${item.id}/buy`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...authHeaders() },
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) {
        showToast("err", data?.detail || "خطا در خرید آواتار.");
        return;
      }
      if (typeof data?.coins === "number") setCoins(data.coins);
      showToast(
        "ok",
        data?.status === "already_owned"
          ? `آواتار «${item.title}» قبلاً در مالکیت شماست.`
          : `آواتار «${item.title}» خریداری و به کلکسیون شما اضافه شد.`
      );
      await loadShop();
    } catch {
      showToast("err", "ارتباط با سرور برقرار نشد.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div dir="rtl" style={{ maxWidth: "1060px", margin: "28px auto", padding: "0 18px 48px", color: "#f4f4f5" }}>
      {/* هدر گرافیکی فروشگاه */}
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "16px",
          padding: "22px 24px",
          borderRadius: "24px",
          border: "1px solid rgba(245,158,11,0.35)",
          background:
            "linear-gradient(135deg, rgba(127,29,29,0.35), rgba(18,16,22,0.92) 55%, rgba(120,53,15,0.28))",
          boxShadow: "0 20px 50px rgba(0,0,0,0.55)",
        }}
      >
        <div>
          <div style={{ fontSize: "11px", letterSpacing: "0.18em", color: "#fbbf24", fontWeight: 700 }}>
            SYNDICATE VAULT • SHOP
          </div>
          <h1 style={{ margin: "4px 0 0", fontSize: "26px", fontWeight: 900, color: "#fff" }}>
            فروشگاه سکه و آواتار مافیا
          </h1>
          <p style={{ margin: "4px 0 0", fontSize: "13px", color: "#d4d4d8" }}>
            بسته‌های سکه تهیه کنید و قاب، کلاه و عینک اختصاصی سندیکا را باز کنید.
          </p>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "12px", flexWrap: "wrap" }}>
          <div
            style={{
              padding: "10px 18px",
              borderRadius: "16px",
              border: "1px solid rgba(251,191,36,0.5)",
              background: "rgba(9,9,11,0.75)",
              fontWeight: 800,
              fontSize: "15px",
              color: "#fde68a",
            }}
          >
            🪙 موجودی: {coins !== null ? coins.toLocaleString("fa-IR") : "..."} سکه
          </div>
        </div>
      </div>

      {/* فیلتر تب‌ها */}
      <div style={{ display: "flex", gap: "10px", marginTop: "18px", flexWrap: "wrap" }}>
        {[
          { id: "all", label: "همه آیتم‌ها" },
          { id: "coins", label: "خرید سکه" },
          { id: "avatars", label: "خرید آواتار" },
        ].map((t) => {
          const active = tab === t.id;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id as "all" | "coins" | "avatars")}
              style={{
                padding: "9px 18px",
                borderRadius: "14px",
                border: active ? "1px solid #fbbf24" : "1px solid rgba(255,255,255,0.14)",
                background: active ? "rgba(245,158,11,0.22)" : "rgba(18,16,22,0.8)",
                color: active ? "#fde68a" : "#d4d4d8",
                fontWeight: 800,
                fontSize: "13px",
                cursor: "pointer",
              }}
            >
              {t.label}
            </button>
          );
        })}
      </div>

      {/* پیام وضعیت */}
      {toast && (
        <div
          style={{
            marginTop: "16px",
            padding: "14px 18px",
            borderRadius: "16px",
            border:
              toast.type === "ok"
                ? "1px solid rgba(52,211,153,0.5)"
                : "1px solid rgba(248,113,113,0.6)",
            background:
              toast.type === "ok"
                ? "rgba(6,78,59,0.55)"
                : "rgba(127,29,29,0.65)",
            color: toast.type === "ok" ? "#a7f3d0" : "#fecaca",
            fontWeight: 700,
            fontSize: "14px",
          }}
        >
          {toast.text}
        </div>
      )}

      {/* بخش خرید سکه */}
      {(tab === "all" || tab === "coins") && (
        <section style={{ marginTop: "28px" }}>
          <h2 style={{ margin: "0 0 14px", fontSize: "19px", fontWeight: 900, color: "#fbbf24" }}>
            بسته‌های سکه
          </h2>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: "18px" }}>
            {packs.map((p) => {
              const busy = busyId === p.code;
              return (
                <div
                  key={p.code}
                  style={{
                    position: "relative",
                    borderRadius: "22px",
                    padding: "22px",
                    border: "1px solid rgba(245,158,11,0.32)",
                    background: "linear-gradient(180deg, rgba(24,22,30,0.94), rgba(12,11,15,0.96))",
                    boxShadow: "0 14px 34px rgba(0,0,0,0.45)",
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "space-between",
                    gap: "16px",
                  }}
                >
                  <div>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <span style={{ fontSize: "28px" }}>🪙</span>
                      {p.badge && (
                        <span
                          style={{
                            padding: "4px 10px",
                            borderRadius: "999px",
                            fontSize: "11px",
                            fontWeight: 800,
                            background: "rgba(245,158,11,0.18)",
                            color: "#fcd34d",
                            border: "1px solid rgba(251,191,36,0.35)",
                          }}
                        >
                          {p.badge}
                        </span>
                      )}
                    </div>
                    <div style={{ marginTop: "12px", fontSize: "18px", fontWeight: 900, color: "#fff" }}>
                      {p.title}
                    </div>
                    <div style={{ marginTop: "4px", fontSize: "12px", color: "#a1a1aa" }}>
                      {p.subtitle || "شارژ آنی کیف‌پول"}
                    </div>
                    <div
                      style={{
                        marginTop: "14px",
                        fontSize: "15px",
                        fontWeight: 800,
                        color: "#fbbf24",
                      }}
                    >
                      {p.price_toman.toLocaleString("fa-IR")} تومان
                    </div>
                  </div>

                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleBuyCoins(p)}
                    style={{
                      width: "100%",
                      padding: "12px",
                      borderRadius: "14px",
                      border: "none",
                      background: "linear-gradient(90deg, #d97706, #f59e0b)",
                      color: "#09090b",
                      fontWeight: 900,
                      fontSize: "14px",
                      cursor: busy ? "wait" : "pointer",
                      opacity: busy ? 0.65 : 1,
                    }}
                  >
                    {busy ? "در حال ثبت..." : "خرید سکه"}
                  </button>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {/* بخش خرید آواتار */}
      {(tab === "all" || tab === "avatars") && (
        <section style={{ marginTop: "32px" }}>
          <h2 style={{ margin: "0 0 14px", fontSize: "19px", fontWeight: 900, color: "#f87171" }}>
            آواتارها و آیتم‌های کلکسیونی
          </h2>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: "18px" }}>
            {avatars.map((a) => {
              const key = `av_${a.id}`;
              const busy = busyId === key;
              const accent = a.accent || "#f59e0b";
              return (
                <div
                  key={a.id}
                  style={{
                    borderRadius: "22px",
                    padding: "22px",
                    border: `1px solid ${a.owned ? "rgba(52,211,153,0.45)" : "rgba(239,68,68,0.35)"}`,
                    background: "linear-gradient(180deg, rgba(28,16,20,0.94), rgba(12,11,15,0.96))",
                    boxShadow: "0 14px 34px rgba(0,0,0,0.45)",
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "space-between",
                    gap: "16px",
                  }}
                >
                  <div>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                      <div
                        style={{
                          width: "54px",
                          height: "54px",
                          borderRadius: "50%",
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "center",
                          fontSize: "26px",
                          border: `2px solid ${accent}`,
                          background: "rgba(0,0,0,0.45)",
                        }}
                      >
                        {a.icon || "🎭"}
                      </div>
                      <span
                        style={{
                          padding: "4px 10px",
                          borderRadius: "999px",
                          fontSize: "11px",
                          fontWeight: 800,
                          color: a.owned ? "#6ee7b7" : "#fde68a",
                          background: a.owned ? "rgba(16,185,129,0.16)" : "rgba(245,158,11,0.14)",
                          border: `1px solid ${a.owned ? "rgba(52,211,153,0.35)" : "rgba(251,191,36,0.3)"}`,
                        }}
                      >
                        {a.owned ? "در مالکیت شما" : a.rarity || "ویژه"}
                      </span>
                    </div>

                    <div style={{ marginTop: "14px", fontSize: "18px", fontWeight: 900, color: "#fff" }}>
                      {a.title}
                    </div>
                    <div style={{ marginTop: "6px", fontSize: "14px", fontWeight: 800, color: "#fbbf24" }}>
                      🪙 {a.price_coins.toLocaleString("fa-IR")} سکه
                    </div>
                  </div>

                  <button
                    type="button"
                    disabled={Boolean(a.owned) || busy}
                    onClick={() => handleBuyAvatar(a)}
                    style={{
                      width: "100%",
                      padding: "12px",
                      borderRadius: "14px",
                      border: a.owned ? "1px solid rgba(52,211,153,0.45)" : "1px solid rgba(251,191,36,0.6)",
                      background: a.owned ? "rgba(16,185,129,0.18)" : "rgba(153,27,27,0.55)",
                      color: a.owned ? "#a7f3d0" : "#fef3c7",
                      fontWeight: 900,
                      fontSize: "14px",
                      cursor: a.owned ? "default" : busy ? "wait" : "pointer",
                    }}
                  >
                    {a.owned ? "خریداری شده ✓" : busy ? "در حال خرید..." : "خرید آواتار"}
                  </button>
                </div>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
};
