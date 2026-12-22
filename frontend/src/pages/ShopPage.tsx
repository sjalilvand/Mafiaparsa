import React, { useEffect, useState } from "react";
import { getToken } from "../api";

interface CoinPack {
  code: string;
  title: string;
  coins: number;
  price_toman: number;
}

interface AvatarItem {
  id: number;
  slug: string;
  title: string;
  category: string;
  price_coins: number;
  owned?: boolean;
}

function getAuthHeaders(): HeadersInit {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export const ShopPage: React.FC = () => {
  const [packs, setPacks] = useState<CoinPack[]>([]);
  const [avatars, setAvatars] = useState<AvatarItem[]>([]);
  const [coins, setCoins] = useState<number | null>(null);
  const [msg, setMsg] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);

  const loadShop = async () => {
    const [pData, aData, meData] = await Promise.all([
      fetch("/api/shop/coins/packs", { headers: getAuthHeaders() })
        .then((r) => (r.ok ? r.json() : { packs: [] }))
        .catch(() => ({ packs: [] })),
      fetch("/api/shop/avatars", { headers: getAuthHeaders() })
        .then((r) => (r.ok ? r.json() : { items: [] }))
        .catch(() => ({ items: [] })),
      fetch("/api/users/me", { headers: getAuthHeaders() })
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

  const handleBuyCoins = async (code: string) => {
    setMsg("");
    setBusyId(code);
    try {
      const r = await fetch("/api/shop/coins/buy", {
        method: "POST",
        headers: { "Content-Type": "application/json", ...getAuthHeaders() },
        body: JSON.stringify({ pack_code: code }),
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) {
        setMsg(data?.detail || "خطا در ثبت درخواست خرید سکه.");
        return;
      }
      if (typeof data?.coins === "number") setCoins(data.coins);
      setMsg(data?.pack ? `${data.pack.title} با موفقیت به کیف‌پول اضافه شد.` : "خرید سکه انجام شد.");
    } catch {
      setMsg("خطا در ارتباط با سرور.");
    } finally {
      setBusyId(null);
    }
  };

  const handleBuyAvatar = async (item: AvatarItem) => {
    setMsg("");
    setBusyId(`av_${item.id}`);
    try {
      const r = await fetch(`/api/shop/avatars/${item.id}/buy`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...getAuthHeaders() },
      });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) {
        setMsg(data?.detail || "خطا در خرید آواتار.");
        return;
      }
      if (typeof data?.coins === "number") setCoins(data.coins);
      setMsg(data?.status === "already_owned" ? "این آواتار قبلاً خریداری شده است." : `آواتار «${item.title}» خریداری شد.`);
      await loadShop();
    } catch {
      setMsg("خطا در ارتباط با سرور.");
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div dir="rtl" className="mx-auto max-w-5xl space-y-8 p-6 text-white">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-amber-500/30 bg-zinc-950/85 px-5 py-4">
        <h1 className="text-xl font-black text-amber-300">فروشگاه سکه و آواتار</h1>
        {coins !== null && (
          <div className="rounded-xl bg-amber-500/15 px-4 py-2 text-sm font-bold text-amber-200">
            موجودی فعلی: {coins.toLocaleString("fa-IR")} سکه
          </div>
        )}
      </div>

      {msg && (
        <div className="rounded-2xl border border-amber-400/40 bg-amber-950/50 px-4 py-3 text-sm text-amber-200">
          {msg}
        </div>
      )}

      <section className="space-y-4">
        <h2 className="text-lg font-bold text-amber-300">خرید سکه</h2>
        <div className="grid gap-4 sm:grid-cols-3">
          {packs.map((p) => (
            <div key={p.code} className="rounded-2xl border border-amber-500/25 bg-zinc-950/85 p-5">
              <div className="text-base font-bold">{p.title}</div>
              <div className="mt-1 text-xs text-zinc-400">{p.price_toman.toLocaleString("fa-IR")} تومان</div>
              <button
                type="button"
                disabled={busyId === p.code}
                onClick={() => handleBuyCoins(p.code)}
                className="mt-4 w-full rounded-xl bg-amber-500 py-2 text-sm font-bold text-zinc-950 hover:bg-amber-400 disabled:opacity-50"
              >
                {busyId === p.code ? "در حال ثبت..." : "خرید سکه"}
              </button>
            </div>
          ))}
        </div>
      </section>

      <section className="space-y-4">
        <h2 className="text-lg font-bold text-amber-300">خرید آواتار</h2>
        <div className="grid gap-4 sm:grid-cols-3">
          {avatars.map((a) => (
            <div key={a.id} className="rounded-2xl border border-red-500/30 bg-zinc-950/85 p-5">
              <div className="text-base font-bold">{a.title}</div>
              <div className="mt-1 text-xs text-amber-300">{a.price_coins} سکه</div>
              <button
                type="button"
                disabled={a.owned || busyId === `av_${a.id}`}
                onClick={() => handleBuyAvatar(a)}
                className="mt-4 w-full rounded-xl border border-amber-400/50 py-2 text-sm font-bold text-amber-200 hover:bg-amber-500/10 disabled:opacity-60"
              >
                {a.owned ? "خریداری شده" : busyId === `av_${a.id}` ? "در حال خرید..." : "خرید آواتار"}
              </button>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
