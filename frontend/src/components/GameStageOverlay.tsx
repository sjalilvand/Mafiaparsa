import React, { useEffect, useMemo, useRef, useState } from "react";

export interface StagePlayer {
  id: number;
  name: string;
  role?: string;
  team?: "town" | "mafia" | "neutral";
  alive: boolean;
  speaking?: boolean;
  votes?: number;
  hasVoteRight?: boolean;
  muted?: boolean;
  chatBlocked?: boolean;
}

interface GameStageOverlayProps {
  players: StagePlayer[];
  isSpectator: boolean;
  phase: "day" | "night" | "defense_voting" | "defense_speech" | "ended";
  activeSpeakerIndex: number;
  nightFeed?: string[];
  onPauseToggle?: (paused: boolean) => void;
  onPlayerAction?: (playerId: number, action: string) => void;
}

function speakFa(text: string, enabled: boolean) {
  if (!enabled || typeof window === "undefined" || !("speechSynthesis" in window)) return;
  try {
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.lang = "fa-IR";
    u.rate = 0.98;
    window.speechSynthesis.speak(u);
  } catch {
    /* ignore */
  }
}

export const GameStageOverlay: React.FC<GameStageOverlayProps> = ({
  players,
  isSpectator,
  phase,
  activeSpeakerIndex,
  nightFeed = [],
  onPauseToggle,
  onPlayerAction,
}) => {
  const [paused, setPaused] = useState(false);
  const [voiceAnnounce, setVoiceAnnounce] = useState(true);
  const [gearOpen, setGearOpen] = useState(false);
  const [showRoles, setShowRoles] = useState(false);
  const [daySeconds, setDaySeconds] = useState(60);
  const [nightSeconds, setNightSeconds] = useState(35);
  const [remaining, setRemaining] = useState(60);
  const [freeChallenge, setFreeChallenge] = useState(false);
  const [chatOpen, setChatOpen] = useState(true);
  const [stickersOpen, setStickersOpen] = useState(true);

  // هر بازیکن در کل بازی حداکثر ۱ چالش می‌دهد و ۱ چالش می‌گیرد
  const [usedGiveChallenge, setUsedGiveChallenge] = useState(false);
  const [usedTakeChallenge, setUsedTakeChallenge] = useState(false);
  const [selectedPlayerId, setSelectedPlayerId] = useState<number | null>(null);
  const [defenseIds, setDefenseIds] = useState<number[]>([]);
  const [lastWill, setLastWill] = useState<string>("");

  const prevPhaseRef = useRef<string>("");
  const prevSpeakerRef = useRef<number>(-1);

  const aliveCount = players.filter((p) => p.alive).length;
  const mafiaCount = players.filter((p) => p.alive && p.team === "mafia").length;
  const townCount = players.filter((p) => p.alive && p.team !== "mafia").length;
  const halfThreshold = Math.floor(aliveCount / 2) + 1;

  const endReason = useMemo(() => {
    if (mafiaCount === 0) return "پایان بازی: همه اعضای مافیا از بازی خارج شدند (پیروزی شهر).";
    if (aliveCount > 0 && mafiaCount >= townCount) return "پایان بازی: تعداد مافیا با شهروندها برابر شد (پیروزی مافیا).";
    return null;
  }, [aliveCount, mafiaCount, townCount]);

  useEffect(() => {
    if (prevPhaseRef.current !== phase) {
      prevPhaseRef.current = phase;
      if (phase === "night") {
        setRemaining(nightSeconds);
        speakFa("شهر به خواب می‌رود. مافیا بیدار شود. سپس شهروندها بیدار شوند.", voiceAnnounce);
      } else if (phase === "day") {
        setRemaining(daySeconds);
        speakFa("روز می‌شود و شهر بیدار می‌شود.", voiceAnnounce);
      } else if (phase === "defense_voting") {
        speakFa("رأی‌گیری برای دفاعیه آغاز شد.", voiceAnnounce);
      }
    }
  }, [phase, nightSeconds, daySeconds, voiceAnnounce]);

  useEffect(() => {
    if (phase === "day" && prevSpeakerRef.current !== activeSpeakerIndex) {
      prevSpeakerRef.current = activeSpeakerIndex;
      const speaker = players[activeSpeakerIndex];
      if (speaker) {
        speakFa(`نوبت صحبت بازیکن شماره ${activeSpeakerIndex + 1}`, voiceAnnounce);
      }
    }
  }, [phase, activeSpeakerIndex, players, voiceAnnounce]);

  useEffect(() => {
    if (paused || endReason) return;
    const t = window.setInterval(() => {
      setRemaining((s) => (s > 0 ? s - 1 : 0));
    }, 1000);
    return () => window.clearInterval(t);
  }, [paused, endReason]);

  const canTransferVoteInDefense = defenseIds.length >= 3;
  const selectedPlayer = players.find((p) => p.id === selectedPlayerId) || null;

  const togglePause = () => {
    const next = !paused;
    setPaused(next);
    onPauseToggle?.(next);
  };

  const evaluateElimination = () => {
    const eligible = players.filter((p) => p.alive && defenseIds.includes(p.id));
    if (!eligible.length) return;
    const top = [...eligible].sort((a, b) => (b.votes ?? 0) - (a.votes ?? 0))[0];
    if ((top.votes ?? 0) >= halfThreshold) {
      setLastWill(`بازیکن شماره ${top.id} (${top.name}) با رأی اکثریت خارج شد؛ وصیت خود را اعلام کنید.`);
      onPlayerAction?.(top.id, "eliminate_with_will");
    }
  };

  return (
    <div dir="rtl" style={{ marginTop: 18, color: "#f4f4f5" }}>
      {endReason && (
        <div className="alert info" style={{ marginBottom: 14, fontWeight: 800 }}>
          {endReason}
        </div>
      )}

      {/* نوار شماره‌گذاری ۱..N و هاله گوینده */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(125px, 1fr))", gap: 10 }}>
        {players.map((p, idx) => {
          const isSpeaking = p.alive && idx === activeSpeakerIndex && phase === "day";
          return (
            <button
              key={p.id}
              type="button"
              onClick={() => setSelectedPlayerId(p.id)}
              style={{
                position: "relative",
                padding: 12,
                borderRadius: 16,
                textAlign: "center",
                cursor: "pointer",
                color: "#fff",
                opacity: p.alive ? 1 : 0.45,
                border: isSpeaking ? "2px solid #22c55e" : "1px solid rgba(255,255,255,0.14)",
                boxShadow: isSpeaking ? "0 0 0 5px rgba(34,197,94,0.28)" : "none",
                background: "rgba(18,18,24,0.92)",
              }}
            >
              <span
                style={{
                  position: "absolute",
                  top: -9,
                  right: 10,
                  padding: "1px 8px",
                  borderRadius: 999,
                  background: "#f59e0b",
                  color: "#111",
                  fontSize: 11,
                  fontWeight: 900,
                }}
              >
                #{idx + 1}
              </span>
              <div style={{ fontWeight: 800, fontSize: 13, marginTop: 4 }}>{p.name}</div>
              {isSpectator && showRoles && p.role && (
                <div style={{ fontSize: 11, color: "#93c5fd", marginTop: 2 }}>{p.role}</div>
              )}
              <div style={{ fontSize: 11, color: "#a1a1aa", marginTop: 2 }}>
                رأی: {p.votes ?? 0} {p.muted ? "• سایلنت" : ""} {p.chatBlocked ? "• قفل چت" : ""}
              </div>
            </button>
          );
        })}
      </div>

      {/* پنل اقدام ناظر روی بازیکن انتخاب‌شده */}
      {isSpectator && selectedPlayer && (
        <div
          style={{
            marginTop: 14,
            padding: 14,
            borderRadius: 16,
            border: "1px solid rgba(245,158,11,0.45)",
            background: "rgba(24,24,27,0.96)",
            display: "flex",
            flexWrap: "wrap",
            gap: 8,
            alignItems: "center",
          }}
        >
          <strong style={{ color: "#fbbf24" }}>مدیریت {selectedPlayer.name}:</strong>
          {[
            ["revoke_vote", "گرفتن حق رأی"],
            ["restore_vote", "برگرداندن حق رأی"],
            ["toggle_chat", "باز/بستن پیام‌ها"],
            ["kill_now", "کشتن سریع"],
            ["kill_night", "کشتن در شب"],
            ["kick_now", "کیک سریع"],
            ["kick_night", "کیک در شب"],
            ["mute", "دادن سکوت"],
            ["inspect_clan", "دیدن کلن"],
          ].map(([act, label]) => (
            <button
              key={act}
              type="button"
              className="btn small"
              onClick={() => onPlayerAction?.(selectedPlayer.id, act)}
            >
              {label}
            </button>
          ))}
          <button type="button" className="btn small danger" onClick={() => setSelectedPlayerId(null)}>
            بستن
          </button>
        </div>
      )}

      {/* دفاعیه و وصیت */}
      <div
        style={{
          marginTop: 14,
          padding: 14,
          borderRadius: 16,
          background: "rgba(15,23,42,0.75)",
          border: "1px solid rgba(59,130,246,0.3)",
          display: "flex",
          flexWrap: "wrap",
          gap: 10,
          alignItems: "center",
          justifyContent: "space-between",
        }}
      >
        <div style={{ fontSize: 12.5 }}>
          حد نصاب دفاعیه: <b>{halfThreshold}</b> رأی • نفرات دفاع: <b>{defenseIds.length}</b> • انتقال حق رأی در دفاع:{" "}
          <b>{canTransferVoteInDefense ? "مجاز" : "غیرمجاز (نیاز به ۳ نفر یا بیشتر)"}</b>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button
            type="button"
            className="btn small"
            onClick={() => setDefenseIds(players.filter((p) => p.alive).slice(0, 2).map((p) => p.id))}
          >
            ثبت ۲ نفر دفاع
          </button>
          <button
            type="button"
            className="btn small"
            onClick={() => setDefenseIds(players.filter((p) => p.alive).slice(0, 3).map((p) => p.id))}
          >
            ثبت ۳ نفر دفاع
          </button>
          <button type="button" className="btn small primary" onClick={evaluateElimination}>
            اعمال نتیجه رأی‌گیری
          </button>
        </div>
      </div>

      {lastWill && (
        <div className="alert info" style={{ marginTop: 10 }}>
          {lastWill}
        </div>
      )}

      {/* چت شبانه اختصاصی ناظر */}
      {isSpectator && (
        <div
          style={{
            marginTop: 14,
            padding: 14,
            borderRadius: 16,
            border: "1px solid rgba(168,85,247,0.4)",
            background: "rgba(24,16,36,0.85)",
          }}
        >
          <div style={{ fontWeight: 800, color: "#d8b4fe", marginBottom: 6 }}>گزارش چت و اقدامات شب (مخصوص ناظر)</div>
          {nightFeed.length === 0 ? (
            <div className="muted" style={{ fontSize: 12 }}>هنوز اقدامی در شب ثبت نشده است.</div>
          ) : (
            nightFeed.map((line, i) => (
              <div key={i} style={{ fontSize: 12.5, padding: "3px 0" }}>• {line}</div>
            ))
          )}
        </div>
      )}

      {/* نوار پایین: تایمر + دو دست چالش برای بازیکن + چرخ‌دنده کوچک ناظر */}
      <div
        style={{
          position: "sticky",
          bottom: 12,
          marginTop: 18,
          padding: "10px 16px",
          borderRadius: 18,
          background: "rgba(9,9,13,0.94)",
          border: "1px solid rgba(251,191,36,0.4)",
          display: "flex",
          flexWrap: "wrap",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 10,
        }}
      >
        <div style={{ fontWeight: 900, color: "#fde68a", fontSize: 14 }}>
          ⏱️ تایمر {phase === "night" ? "شب" : "روز"}: {remaining}s
        </div>

        {!isSpectator && (
          <div style={{ display: "flex", gap: 8 }}>
            <button
              type="button"
              className="btn small"
              disabled={usedGiveChallenge && !freeChallenge}
              onClick={() => setUsedGiveChallenge(true)}
            >
              🤝 دادن چالش
            </button>
            <button
              type="button"
              className="btn small"
              disabled={usedTakeChallenge && !freeChallenge}
              onClick={() => setUsedTakeChallenge(true)}
            >
              ✋ گرفتن چالش
            </button>
          </div>
        )}

        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <button type="button" className="btn small" onClick={() => setVoiceAnnounce((v) => !v)}>
            {voiceAnnounce ? "🔊 صدای خودکار روشن" : "🔇 صدای خودکار خاموش"}
          </button>
          {isSpectator && (
            <button
              type="button"
              className="btn small primary"
              onClick={() => setGearOpen((g) => !g)}
              title="تنظیمات ناظر"
            >
              ⚙️
            </button>
          )}
        </div>
      </div>

      {isSpectator && gearOpen && (
        <div
          style={{
            marginTop: 10,
            padding: 16,
            borderRadius: 18,
            background: "rgba(18,18,24,0.98)",
            border: "1px solid rgba(251,191,36,0.5)",
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))",
            gap: 10,
            fontSize: 13,
          }}
        >
          <button type="button" className="btn small" onClick={togglePause}>
            {paused ? "▶️ ادامه بازی" : "⏸️ توقف بازی"}
          </button>
          <button type="button" className="btn small" onClick={() => setShowRoles((r) => !r)}>
            {showRoles ? "🙈 مخفی کردن نقش‌ها" : "👁️ دیدن نقش‌ها"}
          </button>
          <button type="button" className="btn small" onClick={() => setFreeChallenge((c) => !c)}>
            چالش: {freeChallenge ? "آزاد" : "بسته"}
          </button>
          <button type="button" className="btn small" onClick={() => setChatOpen((c) => !c)}>
            پیام‌ها: {chatOpen ? "باز" : "بسته"}
          </button>
          <button type="button" className="btn small" onClick={() => setStickersOpen((s) => !s)}>
            استیکرها: {stickersOpen ? "باز" : "بسته"}
          </button>
          <label style={{ display: "flex", gap: 6, alignItems: "center" }}>
            روز (ثانیه):
            <input
              type="number"
              value={daySeconds}
              onChange={(e) => setDaySeconds(Math.max(10, Number(e.target.value) || 60))}
              style={{ width: 64 }}
            />
          </label>
          <label style={{ display: "flex", gap: 6, alignItems: "center" }}>
            شب (ثانیه):
            <input
              type="number"
              value={nightSeconds}
              onChange={(e) => setNightSeconds(Math.max(10, Number(e.target.value) || 35))}
              style={{ width: 64 }}
            />
          </label>
        </div>
      )}
    </div>
  );
};
