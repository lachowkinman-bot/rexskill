// 成片封面页：每支片一张 1920×1080 海报（系列名 + 巨字 + 副题 + 印章 + 片名 + 五章 + 册页配图）
import React from "react";
import { Img, staticFile } from "remotion";
import {
  ContentData,
  INK,
  INK2,
  PAPER,
  FONT_BRUSH,
  FONT_TITLE,
  FONT_KAI,
  FONT_BODY,
  hexLerp,
} from "./theme";
import { PaperTexture, Seal } from "./parts";

/** 静态竖排文字（封面用，不需要淡入动画） */
const StaticVertical: React.FC<{ text: string; size?: number; color?: string; gap?: number }> = ({
  text,
  size = 42,
  color = INK2,
  gap = 14,
}) => (
  <div
    style={{
      writingMode: "vertical-rl",
      fontFamily: FONT_KAI,
      fontSize: size,
      letterSpacing: gap,
      color,
      lineHeight: 1.25,
    }}
  >
    {text}
  </div>
);

export const Cover: React.FC<{ data: ContentData }> = ({ data }) => {
  const { theme } = data;
  // 片名与成片文件名一致：data.title 里可能有「/」（如 中国道家/道教），成片名里没有
  const title = (data.title || "").replace(/-水墨粉彩$/, "").replace(/[/\\]/g, "");
  const mins = Math.floor((data.totalSec || 0) / 60);
  const secs = Math.floor((data.totalSec || 0) % 60);

  // 册页配图：取前 3 个古画页的首图
  const strips = data.pages
    .filter((p) => p.type === "PaintingPanel" && p.resolvedImages && p.resolvedImages.length)
    .slice(0, 3)
    .map((p) => ({ src: p.resolvedImages![0], caption: p.caption || "" }));

  // 五章：各章卡的巨字
  const chapters = data.pages.filter((p) => p.type === "ThemeCard" && p.char).map((p) => p.char!);

  const accent = theme.primary;
  const soft = hexLerp(accent, PAPER, 0.22);

  return (
    <div style={{ position: "absolute", inset: 0, background: PAPER, overflow: "hidden" }}>
      <PaperTexture />

      {/* 主墨晕：主题色的大块淡染（宽而淡，避免在巨字后形成"脏污"） */}
      <div
        style={{
          position: "absolute",
          left: -420,
          top: 60,
          width: 1500,
          height: 1120,
          background: `radial-gradient(1150px 880px at 420px 660px, ${hexLerp(accent, PAPER, 0.1)} 0%, ${hexLerp(accent, PAPER, 0.55)} 52%, ${PAPER} 82%)`,
          opacity: 0.72,
        }}
      />
      {/* 右下淡墨 */}
      <div
        style={{
          position: "absolute",
          right: -240,
          bottom: -320,
          width: 1000,
          height: 860,
          background: `radial-gradient(closest-side, ${soft} 0%, ${PAPER} 74%)`,
          opacity: 0.5,
        }}
      />

      {/* 顶部：系列名 + 风格标 */}
      <div
        style={{
          position: "absolute",
          left: 150,
          top: 92,
          fontFamily: FONT_BODY,
          fontSize: 26,
          letterSpacing: 16,
          color: INK2,
        }}
      >
        {theme.series}
      </div>
      <div style={{ position: "absolute", left: 150, top: 140, width: 120, height: 3, background: accent, opacity: 0.75 }} />
      <div
        style={{
          position: "absolute",
          right: 150,
          top: 96,
          fontFamily: FONT_KAI,
          fontSize: 24,
          letterSpacing: 8,
          color: INK2,
          opacity: 0.9,
        }}
      >
        水墨粉彩
      </div>

      {/* 巨字 + 副题 + 印章 */}
      <div style={{ position: "absolute", left: 140, top: 210, display: "flex", alignItems: "flex-start", gap: 46 }}>
        <div
          style={{
            fontFamily: FONT_BRUSH,
            fontSize: 380,
            lineHeight: 1,
            color: accent,
            textShadow: "2px 3px 0 rgba(30,27,24,0.12)",
          }}
        >
          {theme.giant}
        </div>
        <div style={{ paddingTop: 26 }}>
          <StaticVertical text={theme.subtitle} size={44} color={INK2} gap={16} />
        </div>
        {/* 印章：delay 取负值使单帧渲染时已完全显现 */}
        <div style={{ marginTop: 300 }}>
          <Seal text={theme.seal} size={100} delay={-8} />
        </div>
      </div>

      {/* 片名 + 五章 */}
      <div style={{ position: "absolute", left: 150, top: 660 }}>
        <div
          style={{
            fontFamily: FONT_TITLE,
            fontSize: 82,
            color: INK,
            letterSpacing: 4,
            lineHeight: 1.1,
          }}
        >
          {title}
        </div>
        <div style={{ width: 260, height: 3, background: accent, opacity: 0.8, margin: "22px 0 18px" }} />
        <div
          style={{
            fontFamily: FONT_KAI,
            fontSize: 27,
            color: INK2,
            letterSpacing: 3,
          }}
        >
          {chapters.join(" · ")}
        </div>
      </div>

      {/* 底部信息条 */}
      <div
        style={{
          position: "absolute",
          left: 150,
          bottom: 86,
          display: "flex",
          alignItems: "center",
          gap: 22,
          fontFamily: FONT_KAI,
          fontSize: 22,
          color: INK2,
          opacity: 0.85,
        }}
      >
        <span>{mins}:{String(secs).padStart(2, "0")}</span>
        <span style={{ width: 6, height: 6, borderRadius: 3, background: accent, opacity: 0.8 }} />
        <span>{chapters.length} 章</span>
        <span style={{ width: 6, height: 6, borderRadius: 3, background: accent, opacity: 0.8 }} />
        <span>{data.pages.filter((p) => (p.narrDur || 0) > 0).length} 段解说</span>
      </div>

      {/* 右侧册页配图 */}
      <div
        style={{
          position: "absolute",
          right: 150,
          top: 210,
          width: 560,
          display: "flex",
          flexDirection: "column",
          gap: 26,
        }}
      >
        {strips.map((s, i) => (
          <div key={i}>
            <div
              style={{
                width: 560,
                height: 200,
                overflow: "hidden",
                border: `1px solid rgba(30,27,24,0.28)`,
                boxShadow: "0 6px 18px rgba(30,27,24,0.16)",
                background: "#F3F0E6",
              }}
            >
              <Img
                src={staticFile(s.src)}
                style={{ width: "100%", height: "100%", objectFit: "cover", filter: "sepia(0.12) saturate(0.92)" }}
              />
            </div>
            {s.caption ? (
              <div
                style={{
                  marginTop: 8,
                  fontFamily: FONT_KAI,
                  fontSize: 18,
                  color: INK2,
                  letterSpacing: 2,
                  opacity: 0.9,
                }}
              >
                {s.caption}
              </div>
            ) : null}
          </div>
        ))}
      </div>

      {/* 内框 */}
      <div
        style={{
          position: "absolute",
          left: 56,
          top: 56,
          right: 56,
          bottom: 56,
          border: `1px solid rgba(30,27,24,0.16)`,
          pointerEvents: "none",
        }}
      />
    </div>
  );
};
