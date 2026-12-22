import React, { useState } from "react";

interface Props {
  onEnterLobby: (mode: "friendly") => void;
  onOpenHistory: () => void;
  onSpectate: () => void;
}

export const PreLobbyGate: React.FC<Props> = ({ onEnterLobby, onOpenHistory, onSpectate }) => {
  const [started, setStarted] = useState(false);

  return (
    <div dir="rtl" className="mx-auto flex min-h-[75vh] max-w-3xl flex-col items-center justify-center px-4">
      <div className="w-full rounded-3xl border border-amber-500/30 bg-zinc-950/85 p-8 text-center backdrop-blur-md">
        <p className="text-xs tracking-widest text-amber-400">MAFIA PARSA • SYNDICATE</p>
        <h1 className="mt-2 text-3xl font-black text-white">ورود به میز مافیا</h1>

        {!started ? (
          <button
            type="button"
            onClick={() => setStarted(true)}
            className="mt-8 rounded-2xl bg-gradient-to-l from-red-700 to-amber-500 px-10 py-4 text-lg font-extrabold text-white shadow-lg transition hover:scale-[1.02]"
          >
            شروع بازی
          </button>
        ) : (
          <div className="mt-8 grid gap-4 sm:grid-cols-3">
            <button
              type="button"
              onClick={onOpenHistory}
              className="rounded-2xl border border-amber-500/30 bg-zinc-900/90 p-5 text-right transition hover:border-amber-400"
            >
              <div className="text-base font-bold text-amber-300">۱. سابقه بازی</div>
              <p className="mt-1 text-xs text-zinc-400">نتایج دست‌های قبل و امتیاز شما</p>
            </button>

            <button
              type="button"
              onClick={onSpectate}
              className="rounded-2xl border border-amber-500/30 bg-zinc-900/90 p-5 text-right transition hover:border-amber-400"
            >
              <div className="text-base font-bold text-amber-300">۲. تماشای بازی</div>
              <p className="mt-1 text-xs text-zinc-400">ورود به اتاق‌های فعال به عنوان بیننده</p>
            </button>

            <button
              type="button"
              onClick={() => onEnterLobby("friendly")}
              className="rounded-2xl border border-red-500/40 bg-red-950/50 p-5 text-right transition hover:border-amber-400"
            >
              <div className="text-base font-bold text-white">۳. بازی دوستانه</div>
              <p className="mt-1 text-xs text-amber-200/80">ساخت یا ورود به لابی دوستانه</p>
            </button>
          </div>
        )}
      </div>
    </div>
  );
};
