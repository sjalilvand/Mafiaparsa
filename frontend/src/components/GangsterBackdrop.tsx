import React from "react";

const CARDS = [
  { title: "پدرخوانده", tag: "MAFIA", top: "14%", right: "3%", left: "auto", rot: "-10deg" },
  { title: "کارآگاه", tag: "TOWN", top: "64%", right: "4%", left: "auto", rot: "8deg" },
  { title: "دکتر", tag: "TOWN", top: "18%", left: "3%", right: "auto", rot: "11deg" },
  { title: "مافیا", tag: "MAFIA", top: "66%", left: "4%", right: "auto", rot: "-7deg" },
];

export const GangsterBackdrop: React.FC = () => {
  return (
    <div
      aria-hidden="true"
      style={{
        position: "fixed",
        inset: 0,
        zIndex: 0,
        pointerEvents: "none",
        overflow: "hidden",
        background:
          "radial-gradient(circle at 50% 12%, rgba(153,27,27,0.32), transparent 55%), radial-gradient(circle at 82% 82%, rgba(217,119,6,0.16), transparent 50%), #09070a",
      }}
    >
      {CARDS.map((c) => (
        <div
          key={c.title}
          style={{
            position: "fixed",
            top: c.top,
            left: c.left,
            right: c.right,
            width: "124px",
            height: "178px",
            borderRadius: "16px",
            border: "1px solid rgba(245,158,11,0.28)",
            background: "rgba(18,16,20,0.72)",
            backdropFilter: "blur(6px)",
            padding: "12px",
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            transform: `rotate(${c.rot})`,
            boxShadow: "0 18px 40px rgba(0,0,0,0.55)",
          }}
        >
          <span style={{ fontSize: "10px", letterSpacing: "0.14em", color: "rgba(251,191,36,0.75)" }}>
            {c.tag}
          </span>
          <div style={{ textAlign: "center", fontWeight: 800, color: "#fde68a", fontSize: "15px" }}>
            {c.title}
          </div>
          <div
            style={{
              width: "44px",
              height: "4px",
              borderRadius: "999px",
              margin: "0 auto",
              background: "rgba(185,28,28,0.75)",
            }}
          />
        </div>
      ))}
    </div>
  );
};
