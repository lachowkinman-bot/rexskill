// 页型组件：TitleInk / ThemeCard / PaintingPanel / QuoteScroll / RootList / EndCard
import React from "react";
import {
  useCurrentFrame,
  useVideoConfig,
  interpolate,
  Easing,
} from "remotion";
import {
  INK,
  INK2,
  PAPER,
  PAPER2,
  SEAL_RED,
  Theme,
  PageData,
  FONT_BRUSH,
  FONT_TITLE,
  FONT_BODY,
  FONT_KAI,
  chunkText,
  hexLerp,
} from "./theme";
import {
  PaperBase,
  ColorBase,
  Seal,
  InkBlob,
  ScrollWipe,
  CaptionBar,
  PaintingView,
  ScrollView,
  VerticalText,
  PaperTexture,
} from "./parts";

export interface PageCtx {
  theme: Theme;
  credit: string;
  progress: number;
  chapter: string;
}

/* ---------- 片头 ---------- */
export const TitleInk: React.FC<{ page: PageData; ctx: PageCtx }> = ({ page, ctx }) => {
  const frame = useCurrentFrame();
  const { theme } = ctx;
  const narrFrames = Math.round((page.narrDur || 0) * 30);
  const chunks = page.narration ? chunkText(page.narration) : [];
  const blobDelay = 12;
  // 巨字在墨团长成后浮现
  const charOp = interpolate(frame, [blobDelay + 16, blobDelay + 26], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const subOp = interpolate(frame, [blobDelay + 26, blobDelay + 36], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <PaperBase theme={theme} chapter={ctx.chapter} progress={ctx.progress} credit={ctx.credit}>
      {/* 主墨团 + 两块小溅墨 */}
      <InkBlob seed={11} size={330} delay={blobDelay} dur={26} x={880} y={510} />
      <InkBlob seed={23} size={64} delay={blobDelay + 8} dur={18} x={430} y={300} />
      <InkBlob seed={37} size={44} delay={blobDelay + 14} dur={16} x={1430} y={720} />
      {/* 竖排巨字（纸色） */}
      <div style={{ position: "absolute", left: 750, top: 260, display: "flex", flexDirection: "row", alignItems: "flex-start", gap: 40 }}>
        <div
          style={{
            fontFamily: FONT_BRUSH,
            fontSize: 420,
            color: PAPER,
            opacity: charOp,
            lineHeight: 1,
            textShadow: "2px 4px 0 rgba(30,27,24,0.4)",
          }}
        >
          {theme.giant}
        </div>
        <div style={{ opacity: subOp, paddingTop: 30 }}>
          <VerticalText text={theme.subtitle} columns={1} fontSize={44} color={INK2} font={FONT_KAI} delay={blobDelay + 28} />
        </div>
      </div>
      <div style={{ position: "absolute", left: 770, top: 730, opacity: subOp }}>
        <Seal text={theme.seal} size={110} delay={blobDelay + 34} />
      </div>
      {/* 底部标语 */}
      <div
        style={{
          position: "absolute",
          bottom: 150,
          left: 0,
          right: 0,
          textAlign: "center",
          fontFamily: FONT_KAI,
          fontSize: 30,
          letterSpacing: 12,
          color: INK2,
          opacity: subOp * 0.9,
        }}
      >
        {theme.series}
      </div>
      <CaptionBar chunks={chunks} narrStartFrame={blobDelay + 40} narrFrames={Math.max(30, narrFrames - blobDelay - 40)} cues={page.captionCues} />
    </PaperBase>
  );
};

/* ---------- 章节字卡 ---------- */
export const ThemeCard: React.FC<{ page: PageData; ctx: PageCtx }> = ({ page, ctx }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const { theme } = ctx;
  const settle = interpolate(frame, [0, 10], [1.035, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });
  const charOp = interpolate(frame, [4, 14], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const charRise = interpolate(frame, [4, 14], [26, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  const charSize = (page.char || "").length >= 5 ? 260 : (page.char || "").length === 4 ? 330 : 430;
  return (
    <div style={{ position: "absolute", inset: 0, transform: `scale(${settle})`, overflow: "hidden" }}>
      <ColorBase color={theme.primary} chapter={page.chapter || ctx.chapter} progress={ctx.progress} credit={ctx.credit}>
        {/* 巨字（带偏移阴影） */}
        <div style={{ position: "absolute", right: 240, top: 0, bottom: 0, display: "flex", alignItems: "center" }}>
          <div style={{ position: "relative", opacity: charOp, transform: `translateY(${charRise}px)` }}>
            <div
              style={{
                position: "absolute",
                left: 10,
                top: 12,
                fontFamily: FONT_BRUSH,
                fontSize: charSize,
                lineHeight: 1,
                whiteSpace: "nowrap",
                color: "rgba(30,27,24,0.35)",
              }}
            >
              {page.char}
            </div>
            <div
              style={{
                position: "relative",
                fontFamily: FONT_BRUSH,
                fontSize: charSize,
                lineHeight: 1,
                whiteSpace: "nowrap",
                color: PAPER,
              }}
            >
              {page.char}
            </div>
          </div>
        </div>
        {/* 左侧竖排章号 + 副题 */}
        <div style={{ position: "absolute", left: 170, top: 240, display: "flex", gap: 44 }}>
          <div
            style={{
              writingMode: "vertical-rl",
              fontFamily: FONT_TITLE,
              fontSize: 52,
              letterSpacing: 18,
              color: PAPER,
              opacity: charOp,
            }}
          >
            {page.chapter}
          </div>
          <div style={{ paddingTop: 8, opacity: charOp }}>
            <VerticalText text={(page.sub || "").replace(/·/g, " · ")} columns={1} fontSize={34} color={hexLerp(theme.primary, PAPER, 0.75)} font={FONT_KAI} delay={10} />
          </div>
        </div>
        {/* 右下印 */}
        <div style={{ position: "absolute", right: 200, bottom: 190, opacity: charOp }}>
          <Seal text={theme.seal} size={100} delay={14} />
        </div>
      </ColorBase>
      <ScrollWipe startFrame={0} totalFrames={durationInFrames} />
    </div>
  );
};

/* ---------- 古画展示 ---------- */
export const PaintingPanel: React.FC<{ page: PageData; ctx: PageCtx }> = ({ page, ctx }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const { theme } = ctx;
  const narrFrames = Math.round((page.narrDur || 0) * 30);
  const chunks = page.narration ? chunkText(page.narration) : [];
  const imgs = page.resolvedImages || [];
  const per = imgs.length ? durationInFrames / imgs.length : durationInFrames;
  const idx = Math.min(imgs.length - 1, Math.floor(frame / per));
  const localIn = frame - idx * per;
  const kbs: ("in" | "left" | "right")[] = ["in", "left", "right"];
  const caption = imgs.length > 1 && imgs[idx] ? (page.caption || "").split(" · ")[Math.min(1, idx)] || page.caption || "" : page.caption || "";
  return (
    <PaperBase theme={theme} chapter={ctx.chapter} progress={ctx.progress} credit={ctx.credit}>
      {imgs[idx] ? (
        <PaintingView
          key={idx}
          src={imgs[idx]}
          caption={caption}
          entryFrame={idx === 0 ? 0 : idx * per + 0}
          kenburns={kbs[idx % 3]}
        />
      ) : null}
      {/* 页题（左侧巨字竖排） */}
      {idx === 0 ? (
        <div style={{ position: "absolute", left: 60, top: 130, opacity: 0.92 }}>
          <VerticalText text={(page.caption || "").split(" · ")[0]} columns={1} fontSize={56} color={INK} font={FONT_TITLE} delay={4} />
        </div>
      ) : null}
      <CaptionBar chunks={chunks} narrStartFrame={6} narrFrames={Math.max(30, narrFrames - 6)} cues={page.captionCues} />
    </PaperBase>
  );
};

/* ---------- 立轴（书叶）图像页：竖幅素材完整显示，不裁切 ---------- */
export const ScrollPanel: React.FC<{ page: PageData; ctx: PageCtx }> = ({ page, ctx }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const { theme } = ctx;
  const narrFrames = Math.round((page.narrDur || 0) * 30);
  const chunks = page.narration ? chunkText(page.narration) : [];
  const imgs = page.resolvedImages || [];
  const per = imgs.length ? durationInFrames / imgs.length : durationInFrames;
  const idx = imgs.length ? Math.min(imgs.length - 1, Math.floor(frame / per)) : 0;
  const caption =
    imgs.length > 1 && imgs[idx]
      ? (page.caption || "").split(" · ")[Math.min(1, idx)] || page.caption || ""
      : page.caption || "";
  return (
    <PaperBase theme={theme} chapter={ctx.chapter} progress={ctx.progress} credit={ctx.credit}>
      {imgs[idx] ? (
        <ScrollView key={idx} src={imgs[idx]} caption={caption} entryFrame={idx * per} />
      ) : null}
      {/* 页题（左侧巨字竖排） */}
      {idx === 0 ? (
        <div style={{ position: "absolute", left: 60, top: 130, opacity: 0.92 }}>
          <VerticalText text={(page.caption || "").split(" · ")[0]} columns={1} fontSize={56} color={INK} font={FONT_TITLE} delay={4} />
        </div>
      ) : null}
      <CaptionBar chunks={chunks} narrStartFrame={6} narrFrames={Math.max(30, narrFrames - 6)} cues={page.captionCues} />
    </PaperBase>
  );
};

/* ---------- 引文卷轴 ---------- */
export const QuoteScroll: React.FC<{ page: PageData; ctx: PageCtx }> = ({ page, ctx }) => {
  const frame = useCurrentFrame();
  const { theme } = ctx;
  const narrFrames = Math.round((page.narrDur || 0) * 30);
  const chunks = page.narration ? chunkText(page.narration) : [];
  const quote = (page.quote || "").replace(/[，。？！；：]/g, (m) => `${m}`);
  const colLen = 9;
  const columns = Math.max(1, Math.ceil(quote.length / colLen));
  // 墨痕底
  const brushOp = interpolate(frame, [0, 10], [0, 0.1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <PaperBase theme={theme} chapter={ctx.chapter} progress={ctx.progress} credit={ctx.credit}>
      <svg width={1920} height={1080} style={{ position: "absolute", opacity: brushOp }}>
        <defs>
          <filter id="qbrush">
            <feTurbulence type="fractalNoise" baseFrequency="0.03 0.18" numOctaves="2" seed={5} />
            <feDisplacementMap in="SourceGraphic" scale={22} />
          </filter>
        </defs>
        <rect x={330} y={430} width={1260} height={230} rx={110} fill={INK} filter="url(#qbrush)" />
      </svg>
      {/* 引文竖排（右起）—— 多列必须 anchor="center" 显式定位，见 parts.tsx VerticalText 注释 */}
      <div style={{ position: "absolute", left: 0, right: 0, top: 170 }}>
        <VerticalText
          text={quote}
          columns={columns}
          fontSize={58}
          color={INK}
          font={FONT_KAI}
          columnGap={50}
          delay={6}
          stagger={10}
          lsRatio={0.2}
          anchor="center"
          maxWidth={1680}
        />
      </div>
      {/* 出处款 + 小印 */}
      <div style={{ position: "absolute", right: 300, bottom: 200, display: "flex", alignItems: "flex-end", gap: 18, opacity: interpolate(frame, [22, 32], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) }}>
        <div style={{ writingMode: "vertical-rl", fontFamily: FONT_KAI, fontSize: 30, letterSpacing: 8, color: INK2 }}>
          {page.source}
        </div>
        <Seal text="引文" size={64} delay={24} />
      </div>
      <CaptionBar chunks={chunks} narrStartFrame={8} narrFrames={Math.max(30, narrFrames - 8)} cues={page.captionCues} />
    </PaperBase>
  );
};

/* ---------- 概念列表（词根检索式） ---------- */
export const RootList: React.FC<{ page: PageData; ctx: PageCtx }> = ({ page, ctx }) => {
  const frame = useCurrentFrame();
  const { theme } = ctx;
  const narrFrames = Math.round((page.narrDur || 0) * 30);
  const chunks = page.narration ? chunkText(page.narration) : [];
  const items = page.items || [];
  const n = items.length;
  return (
    <PaperBase theme={theme} chapter={ctx.chapter} progress={ctx.progress} credit={ctx.credit}>
      {/* 页题 */}
      <div style={{ position: "absolute", left: 150, top: 140, display: "flex", alignItems: "flex-end", gap: 30 }}>
        <div style={{ fontFamily: FONT_TITLE, fontSize: 68, letterSpacing: 14, color: INK }}>{page.title}</div>
        <div style={{ fontFamily: FONT_KAI, fontSize: 28, letterSpacing: 8, color: INK2, opacity: 0.75, paddingBottom: 10 }}>
          {page.sub}
        </div>
      </div>
      {/* 竖条列表 */}
      <div style={{ position: "absolute", left: 150, right: 150, top: 320, bottom: 210, display: "flex", gap: 26, alignItems: "flex-end" }}>
        {items.map((it, i) => {
          const delay = 10 + i * 7;
          const p = interpolate(frame - delay, [0, 12], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
          if (p <= 0) return <div key={i} style={{ flex: 1 }} />;
          const tint = hexLerp(theme.primary, PAPER, 0.1 + (i % 4) * 0.16);
          const h = 0.55 + ((i * 37) % 45) / 100;
          return (
            <div key={i} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", transform: `translateY(${(1 - p) * 40}px)`, opacity: p, minWidth: 0 }}>
              <div style={{ fontFamily: FONT_KAI, fontSize: 20, color: INK2, letterSpacing: 3, marginBottom: 14, opacity: 0.85, height: 56, overflow: "hidden", lineHeight: 1.35, textAlign: "center" }}>
                {it.note}
              </div>
              <div
                style={{
                  width: "100%",
                  height: 130 + h * 250,
                  maxHeight: 380,
                  background: `linear-gradient(180deg, ${tint}, ${hexLerp(tint, PAPER, 0.35)})`,
                  display: "flex",
                  alignItems: "flex-start",
                  justifyContent: "center",
                  paddingTop: 24,
                  boxShadow: "0 3px 14px rgba(30,27,24,0.15)",
                  overflow: "hidden",
                }}
              >
                <div style={{ writingMode: "vertical-rl", fontFamily: FONT_TITLE, fontSize: 44, letterSpacing: 12, color: i % 4 < 2 ? PAPER : INK, whiteSpace: "nowrap" }}>
                  {it.label}
                </div>
              </div>
            </div>
          );
        })}
      </div>
      <CaptionBar chunks={chunks} narrStartFrame={8} narrFrames={Math.max(30, narrFrames - 8)} cues={page.captionCues} />
    </PaperBase>
  );
};

/* ---------- 片尾 ---------- */
export const EndCard: React.FC<{ page: PageData; ctx: PageCtx }> = ({ page, ctx }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const { theme } = ctx;
  const narrFrames = Math.round((page.narrDur || 0) * 30);
  const chunks = page.narration ? chunkText(page.narration) : [];
  const blades = 9;
  const unfold = (i: number) =>
    interpolate(frame, [8 + i * 2.4, 26 + i * 2.4], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  const attrOp = interpolate(frame, [durationInFrames - 120, durationInFrames - 80], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const tints = Array.from({ length: blades }, (_, i) => hexLerp(theme.primary, PAPER, (i / (blades - 1)) * 0.62));
  return (
    <ColorBase color={theme.primary} chapter="终" progress={1} credit={ctx.credit}>
      {/* 折扇 */}
      <svg width={1100} height={760} style={{ position: "absolute", right: 120, top: 180, overflow: "visible" }}>
        {Array.from({ length: blades }, (_, i) => {
          const a0 = -52 + (i * 104) / (blades - 1);
          const u = unfold(i);
          const chars = (theme.series + theme.seal).split("");
          const label = chars[i] || "";
          return (
            <g key={i} transform={`translate(550 700) rotate(${a0 * u})`} opacity={u}>
              <path
                d={`M 0 0 L -86 -560 A 566 566 0 0 1 86 -560 Z`}
                fill={tints[i]}
                stroke="rgba(30,27,24,0.35)"
                strokeWidth={2}
              />
              <text
                x={0}
                y={-430}
                textAnchor="middle"
                fontFamily={FONT_KAI}
                fontSize={44}
                fill={i < blades / 2 ? "rgba(30,27,24,0.8)" : PAPER}
                writingMode="tb"
                letterSpacing={8}
              >
                {label}
              </text>
            </g>
          );
        })}
        <circle cx={550} cy={700} r={26} fill="#5A3A22" />
      </svg>
      {/* 左侧竖排系列名 */}
      <div style={{ position: "absolute", left: 200, top: 130, display: "flex", gap: 40 }}>
        <div style={{ fontFamily: FONT_BRUSH, fontSize: 165, lineHeight: 1.02, color: PAPER, writingMode: "vertical-rl", height: 720, letterSpacing: 12 }}>
          {theme.series}
        </div>
        <div style={{ paddingTop: 20 }}>
          <VerticalText text={theme.subtitle} columns={1} fontSize={38} color={hexLerp(theme.primary, PAPER, 0.78)} font={FONT_KAI} delay={20} />
        </div>
      </div>
      <div style={{ position: "absolute", left: 230, bottom: 150 }}>
        <Seal text={theme.seal} size={104} delay={30} />
      </div>
      {/* 图片署名（CC BY 素材的署名义务，只在片尾出现）
          ★ 位置 bottom: 62 —— HUD 署名行在 bottom: 30，两行必须错开，否则最后 2.7 秒
            淡入时两行叠在一起（attrOp 只在片尾最后 120 帧才升上来）。
          ★ EndCard 原本还有一条居中的「署名」行，与 HUD 的署名行重复且重叠，已删除；
            署名统一由 HUD 呈现（全片每页都有，口径一致）。 */}
      {page.image_credit ? (
        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            bottom: 62,
            textAlign: "center",
            fontFamily: FONT_KAI,
            fontSize: 16,
            letterSpacing: 1,
            color: "rgba(227,223,210,0.8)",
            opacity: attrOp,
          }}
        >
          {page.image_credit}
        </div>
      ) : null}
      {/* 署名：统一交给 HUD 呈现（全片每页都有，底部右侧）。
          ⚠ 这里曾额外画一条居中署名行，与 HUD 的右对齐署名行在片尾淡入时**重叠成乱码**——
          属既有缺陷（12 支成片最后 2.7 秒都能看到），已删除重复行。 */}
      <CaptionBar chunks={chunks} narrStartFrame={10} narrFrames={Math.max(30, narrFrames)} onColor bottom={116} cues={page.captionCues} />
    </ColorBase>
  );
};
