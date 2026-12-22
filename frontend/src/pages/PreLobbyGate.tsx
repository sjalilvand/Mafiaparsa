import React, { useState } from "react";

interface Props {
  onEnterLobby: (mode: "friendly") => void;
  onOpenHistory: () => void;
  onSpectate: () => void;
}

export const PreLobbyGate: React.FC<Props> = ({ onEnterLobby, onOpenHistory, onSpectate }) => {
  const [started, setStarted] = useState(false);

  return (
    <div dir="rtl" style={{ maxWidth: "980px", margin: "36px auto", padding: "0 18px 48px" }}>
      <div
        style={{
          borderRadius: "28px",
          border: started ? "1px solid rgba(255,255,255,0.16)" : "1px solid rgba(59,130,246,0.55)",
          background: started
            ? "linear-gradient(145deg, rgba(24,14,18,0.94), rgba(11,11,15,0.97))"
            : "linear-gradient(145deg, rgba(15,23,42,0.96), rgba(9,13,26,0.98))",
          padding: "36px 26px",
          textAlign: "center",
          color: "#f4f4f5",
          boxShadow: started
            ? "0 24px 60px rgba(0,0,0,0.65)"
            : "0 24px 60px rgba(37,99,235,0.28)",
        }}
      >
        <div style={{ fontSize: "11px", letterSpacing: "0.22em", color: started ? "#fbbf24" : "#60a5fa", fontWeight: 800 }}>
          MAFIA PARSA • SYNDICATE GATE
        </div>
        <h1 style={{ margin: "8px 0 6px", fontSize: "30px", fontWeight: 900, color: "#fff" }}>
          ورود به میز مافیا
        </h1>
        <p style={{ margin: "0 auto", maxWidth: "560px", fontSize: "13px", color: "#d4d4d8" }}>
          {started
            ? "یکی از سه حالت زیر را انتخاب کنید."
            : "برای باز شدن گزینه‌های ورود، دکمه آبی شروع بازی را بزنید."}
        </p>

        {!started ? (
          <button
            type="button"
            onClick={() => setStarted(true)}
            style={{
              marginTop: "28px",
              padding: "15px 46px",
              borderRadius: "16px",
              border: "1px solid rgba(147,197,253,0.6)",
              background: "linear-gradient(90deg, #1d4ed8, #2563eb, #3b82f6)",
              color: "#fff",
              fontSize: "19px",
              fontWeight: 900,
              cursor: "pointer",
              boxShadow: "0 14px 36px rgba(37,99,235,0.5)",
            }}
          >
            شروع بازی
          </button>
        ) : (
          <div
            style={{
              marginTop: "28px",
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))",
              gap: "16px",
            }}
          >
            <button
              type="button"
              onClick={onOpenHistory}
              style={{
                borderRadius: "20px",
                border: "1px solid rgba(239,68,68,0.75)",
                background: "linear-gradient(160deg, rgba(153,27,27,0.85), rgba(45,10,14,0.96))",
                padding: "22px 18px",
                textAlign: "right",
                color: "#fff",
                cursor: "pointer",
                boxShadow: "0 12px 28px rgba(220,38,38,0.28)",
              }}
            >
              <div style={{ fontSize: "24px", marginBottom: "8px" }}>📜</div>
              <div style={{ fontSize: "17px", fontWeight: 900, color: "#fecaca" }}>۱. سابقه بازی</div>
              <div style={{ marginTop: "6px", fontSize: "12px", color: "#fee2e2" }}>
                نتایج دست‌های قبل و امتیاز شما
              </div>
            </button>

            <button
              type="button"
              onClick={onSpectate}
              style={{
                borderRadius: "20px",
                border: "1px solid rgba(34,197,94,0.75)",
                background: "linear-gradient(160deg, rgba(21,128,61,0.85), rgba(8,38,20,0.96))",
                padding: "22px 18px",
                textAlign: "right",
                color: "#fff",
                cursor: "pointer",
                boxShadow: "0 12px 28px rgba(22,163,74,0.28)",
              }}
            >
              <div style={{ fontSize: "24px", marginBottom: "8px" }}>👁️</div>
              <div style={{ fontSize: "17px", fontWeight: 900, color: "#bbf7d0" }}>۲. تماشای بازی</div>
              <div style={{ marginTop: "6px", fontSize: "12px", color: "#dcfce7" }}>
                ورود به اتاق‌های فعال به عنوان بیننده
              </div>
            </button>

            <button
              type="button"
              onClick={() => onEnterLobby("friendly")}
              style={{
                borderRadius: "20px",
                border: "1px solid rgba(250,204,21,0.85)",
                background: "linear-gradient(160deg, rgba(161,98,7,0.85), rgba(48,29,4,0.96))",
                padding: "22px 18px",
                textAlign: "right",
                color: "#fff",
                cursor: "pointer",
                boxShadow: "0 12px 28px rgba(234,179,8,0.28)",
              }}
            >
              <div style={{ fontSize: "24px", marginBottom: "8px" }}>🎭</div>
              <div style={{ fontSize: "17px", fontWeight: 900, color: "#fef08a" }}>۳. بازی دوستانه</div>
              <div style={{ marginTop: "6px", fontSize: "12px", color: "#fef9c3" }}>
                ساخت اتاق یا ورود به لابی دوستانه
              </div>
            </button>
          </div>
        )}
      </div>
    </div>
  );
};
