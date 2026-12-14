// 共享视觉原子：纸底/HUD/字幕/呼吸/卷轴横扫/墨团/印章/全局样式
import React, { useMemo } from "react";
import {
  useCurrentFrame,
  useVideoConfig,
  interpolate,
  Easing,
  staticFile,
  Img,
} from "remotion";
import {
  INK,
  INK2,
  PAPER,
  PAPER2,
  SEAL_RED,
  Theme,
  FONT_BRUSH,
  FONT_BODY,
  FONT_KAI,
  blobPath,
  mulberry32,
} from "./theme";

export const GlobalStyles: React.FC = () => {
  const css = `
@font-face { font-family: 'MaShanZheng'; src: url('${staticFile("culture-fonts/MaShanZheng-Regular.ttf")}') format('truetype'); }
@font-face { font-family: 'NotoSerifSCBlack'; src: url('${staticFile("culture-fonts/NotoSerifSC-Black.otf")}') format('opentype'); font-weight: 900; }
@font-face { font-family: 'NotoSerifSC'; src: url('${staticFile("culture-fonts/NotoSerifSC-Regular.otf")}') format('opentype'); }
@font-face { font-family: 'LXGWWenKai'; src: url('${staticFile("culture-fonts/LXGWWenKai-Regular.ttf")}') format('truetype'); }
`;
  return <style>{css}</style>;
};

/** 宣纸纹理（帘纹 + 颗粒），叠在底色上 */
export const PaperTexture: React.FC<{ opacity?: number; light?: boolean }> = ({
  opacity = 0.5,
  light = false,
}) => {
  const lines = useMemo(() => {
    const arr: number[] = [];
    for (let x = 64; x < 1920; x += 46) arr.push(x);
    return arr;
  }, []);
  return (
    <svg width={1920} height={1080} style={{ position: "absolute", opacity }}>
      <defs>
        <filter id={`grain-${light ? "l" : "d"}`}>
          <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed={7} stitchTiles="stitch" />
          <feColorMatrix type="matrix" values={light ? "0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 0.05 0" : "0 0 0 0 0.12  0 0 0 0 0.1  0 0 0 0 0.08  0 0 0 0.05 0"} />
        </filter>
      </defs>
      <rect width={1920} height={1080} filter={`url(#grain-${light ? "l" : "d"})`} />
      {lines.map((x) => (
        <line key={x} x1={x} y1={0} x2={x} y2={1080} stroke={light ? "rgba(255,255,255,0.05)" : "rgba(30,27,24,0.045)"} strokeWidth={1} />
      ))}
    </svg>
  );
};

/** 回纹角饰 */
const Corner: React.FC<{ x: number; y: number; rot: number; color: string }> = ({ x, y, rot, color }) => (
  <svg width={54} height={54} style={{ position: "absolute", left: x, top: y, transform: `rotate(${rot}deg)` }}>
    <g fill="none" stroke={color} strokeWidth={2.4}>
      <rect x={4} y={4} width={40} height={40} />
      <path d="M 14 34 L 14 14 L 34 14 L 34 30 L 22 30 L 22 22" />
    </g>
  </svg>
);

export const Hud: React.FC<{
  theme: Theme;
  chapter: string;
  progress: number;
  credit: string;
  onColor?: boolean;
}> = ({ theme, chapter, progress, credit, onColor }) => {
  const c = onColor ? "rgba(227,223,210,0.85)" : "rgba(30,27,24,0.65)";
  const accent = onColor ? "rgba(227,223,210,0.95)" : SEAL_RED;
  return (
    <>
      <Corner x={26} y={22} rot={0} color={c} />
      <Corner x={1920 - 80} y={22} rot={90} color={c} />
      <Corner x={26} y={1080 - 76} rot={-90} color={c} />
      <Corner x={1920 - 80} y={1080 - 76} rot={180} color={c} />
      <div
        style={{
          position: "absolute",
          top: 34,
          left: 104,
          fontFamily: FONT_BODY,
          fontSize: 22,
          letterSpacing: 8,
          color: c,
        }}
      >
        中国文化 · 系列
      </div>
      <div
        style={{
          position: "absolute",
          top: 34,
          right: 104,
          fontFamily: FONT_BODY,
          fontSize: 22,
          letterSpacing: 8,
          color: accent,
        }}
      >
        {chapter}
      </div>
      <div
        style={{
          position: "absolute",
          bottom: 30,
          right: 104,
          fontFamily: FONT_KAI,
          fontSize: 16,
          letterSpacing: 2,
          color: c,
          opacity: 0.75,
        }}
      >
        {credit}
      </div>
      <div style={{ position: "absolute", bottom: 0, left: 0, right: 0, height: 3, background: onColor ? "rgba(227,223,210,0.25)" : "rgba(30,27,24,0.15)" }}>
        <div style={{ height: "100%", width: `${Math.min(100, progress * 100)}%`, background: accent, opacity: 0.8 }} />
      </div>
    </>
  );
};

/** 纸底容器 */
export const PaperBase: React.FC<{
  theme: Theme;
  chapter: string;
  progress: number;
  credit: string;
  children?: React.ReactNode;
}> = ({ theme, chapter, progress, credit, children }) => (
  <div style={{ position: "absolute", inset: 0, background: PAPER, overflow: "hidden" }}>
    <PaperTexture />
    {children}
    <Hud theme={theme} chapter={chapter} progress={progress} credit={credit} />
  </div>
);

/** 彩底容器（字卡/片尾） */
export const ColorBase: React.FC<{
  color: string;
  chapter: string;
  progress: number;
  credit: string;
  children?: React.ReactNode;
}> = ({ color, chapter, progress, credit, children }) => (
  <div style={{ position: "absolute", inset: 0, background: color, overflow: "hidden" }}>
    <PaperTexture opacity={0.35} light />
    {children}
    <Hud theme={{ primary: color } as Theme} chapter={chapter} progress={progress} credit={credit} onColor />
  </div>
);

/** 红方印（2×2 字） */
export const Seal: React.FC<{ text: string; size?: number; delay?: number; color?: string }> = ({
  text,
  size = 92,
  delay = 0,
  color = SEAL_RED,
}) => {
  const frame = useCurrentFrame();
  const app = interpolate(frame - delay, [0, 8], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.back(2)),
  });
  if (app <= 0) return null;
  const chars = text.slice(0, 4).split("");
  return (
    <div
      style={{
        width: size,
        height: size,
        background: color,
        borderRadius: 8,
        display: "grid",
        gridTemplateColumns: "1fr 1fr",
        placeItems: "center",
        padding: size * 0.08,
        transform: `scale(${app})`,
        boxShadow: "0 2px 10px rgba(30,27,24,0.25)",
      }}
    >
      {chars.map((ch, i) => (
        <span key={i} style={{ fontFamily: FONT_BRUSH, fontSize: size * 0.36, color: PAPER, lineHeight: 1 }}>
          {ch}
        </span>
      ))}
    </div>
  );
};

/** 墨团（泼墨生长） */
export const InkBlob: React.FC<{
  seed: number;
  size: number;
  delay: number;
  dur?: number;
  color?: string;
  x?: number;
  y?: number;
}> = ({ seed, size, delay, dur = 26, color = INK, x = 960, y = 520 }) => {
  const frame = useCurrentFrame();
  const path = useMemo(() => blobPath(seed, 16, 0.7, 1.06), [seed]);
  const p = interpolate(frame - delay, [0, dur], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });
  if (p <= 0) return null;
  return (
    <svg
      width={size * 2.4}
      height={size * 2.4}
      style={{
        position: "absolute",
        left: x - size * 1.2,
        top: y - size * 1.2,
        transform: `scale(${0.04 + p * 0.96}) rotate(${(seed % 40) - 20}deg)`,
        transformOrigin: "center",
        opacity: Math.min(1, p * 3),
      }}
    >
      <defs>
        <filter id={`blob-${seed}`}>
          <feTurbulence type="fractalNoise" baseFrequency="0.045" numOctaves="3" seed={seed} result="n" />
          <feDisplacementMap in="SourceGraphic" in2="n" scale={size * 0.09} />
        </filter>
      </defs>
      <g filter={`url(#blob-${seed})`}>
        <path d={path} fill={color} transform={`translate(${size * 1.2} ${size * 1.2}) scale(${size})`} />
      </g>
    </svg>
  );
};

/** 卷轴横扫（字卡退出）：最后 13 帧纸面从右缘扫入 */
export const ScrollWipe: React.FC<{ startFrame: number; totalFrames: number }> = ({ startFrame, totalFrames }) => {
  const frame = useCurrentFrame();
  const local = frame - (startFrame + totalFrames - 13);
  if (local < 0) return null;
  const p = interpolate(local, [0, 13], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.inOut(Easing.cubic),
  });
  const w = 1920 * p;
  return (
    <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
      <div style={{ position: "absolute", top: 0, bottom: 0, right: 0, width: w, background: PAPER }}>
        <PaperTexture />
      </div>
      {/* 卷轴杆 */}
      <div
        style={{
          position: "absolute",
          top: -20,
          bottom: -20,
          right: w - 9,
          width: 18,
          background: "linear-gradient(90deg,#5A3A22,#7A5230,#4A2E1A)",
          borderRadius: 9,
          boxShadow: "0 0 24px rgba(30,27,24,0.5)",
        }}
      />
    </div>
  );
};

/** 旁白字幕条：无底色，浮于正文上层（双层描边保证可读性）
 *
 * ★ 时序（2026-10-26 用户指出「所有成片字幕与语音不同步、字幕跨帧」后重做）：
 *   旧实现把整页旁白按**字符数均分**给各字幕块，字幕切换点与真实语音节奏无关，
 *   于是会出现「画面已显示第 3 句、语音还在念第 1 句」。
 *   现在优先用 `cues`（edge-tts 词级时间戳算出的每块真实起止）：
 *   取**当前时刻已开始的那一条**，一直显示到下一条开始（即标准字幕时序，
 *   句间停顿也不闪断）；没有 cues 的旧片才退回旧的均匀分配（不破片）。
 */
export const CaptionBar: React.FC<{
  chunks: string[];
  narrStartFrame: number;
  narrFrames: number;
  cues?: { text: string; start: number; end: number }[] | null;
  onColor?: boolean;
  bottom?: number;
}> = ({ chunks, narrStartFrame, narrFrames, cues, onColor, bottom = 78 }) => {
  const frame = useCurrentFrame();
  const rel = frame - narrStartFrame;
  if (rel < 0 || chunks.length === 0) return null;

  let text: string;
  let op: number;
  if (cues && cues.length > 0) {
    // 真实语音时序：音频与页面同在 Sequence 内，frame/30 就是旁白播放时刻
    const t = frame / 30;
    let idx = 0;
    for (let i = 0; i < cues.length; i++) {
      if (cues[i].start <= t + 1e-3) idx = i;
      else break;
    }
    const c = cues[idx];
    text = c.text;
    const startF = c.start * 30;
    const nextF = idx + 1 < cues.length ? cues[idx + 1].start * 30 : null;
    const endF = nextF ?? (narrStartFrame + narrFrames);
    const local = frame - startF;
    op =
      interpolate(local, [0, 6], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) *
      interpolate(endF - frame, [0, 6], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  } else {
    const per = narrFrames / chunks.length;
    const idx = Math.min(chunks.length - 1, Math.floor(rel / per));
    const local = rel - idx * per;
    text = chunks[idx];
    op =
      interpolate(local, [0, 6], [0, 1], { extrapolateRight: "clamp" }) *
      interpolate(rel, [narrFrames - 8, narrFrames], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  }
  return (
    <div
      style={{
        position: "absolute",
        bottom,
        left: 0,
        right: 0,
        display: "flex",
        justifyContent: "center",
        opacity: op,
        pointerEvents: "none",
        zIndex: 40,
      }}
    >
      <div
        style={{
          fontFamily: FONT_KAI,
          fontSize: 40,
          letterSpacing: 3,
          color: onColor ? PAPER : INK,
          maxWidth: 1360,
          textShadow: onColor
            ? "0 2px 10px rgba(30,27,24,0.85), 0 0 2px rgba(30,27,24,0.9)"
            : "0 0 8px rgba(227,223,210,0.95), 0 0 14px rgba(227,223,210,0.9), 0 1px 2px rgba(227,223,210,1)",
        }}
      >
        {text}
      </div>
    </div>
  );
};

/** 呼吸空白 */
export const BreathGap: React.FC = () => {
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <InkBlob seed={991} size={26} delay={2} dur={16} color={INK2} x={960} y={540} />
    </div>
  );
};

/** 图像展示（Ken Burns + 晕染融合） */
export const PaintingView: React.FC<{
  src: string;
  caption: string;
  entryFrame: number;
  kenburns?: "in" | "left" | "right";
}> = ({ src, caption, entryFrame, kenburns = "in" }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const local = frame - entryFrame;
  const op = interpolate(local, [0, 12], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const rise = interpolate(local, [0, 12], [16, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  const t = frame / Math.max(1, durationInFrames);
  const scale = kenburns === "in" ? 1.02 + t * 0.07 : 1.08;
  const panX = kenburns === "left" ? interpolate(t, [0, 1], [26, -26]) : kenburns === "right" ? interpolate(t, [0, 1], [-26, 26]) : 0;
  if (local < 0) return null;
  return (
    <div style={{ position: "absolute", inset: 0, opacity: op, transform: `translateY(${rise}px)` }}>
      <div
        style={{
          position: "absolute",
          left: 150,
          top: 120,
          right: 150,
          bottom: 190,
          overflow: "hidden",
          boxShadow: "0 14px 50px rgba(30,27,24,0.28)",
          border: "1px solid rgba(30,27,24,0.25)",
        }}
      >
        <Img
          src={staticFile(src)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${scale}) translateX(${panX}px)`,
            filter: "sepia(0.12) saturate(0.92) contrast(0.98) brightness(1.02)",
          }}
        />
        {/* 边缘晕染融合 */}
        <div
          style={{
            position: "absolute",
            inset: 0,
            boxShadow: `inset 0 0 130px 60px ${PAPER}`,
            pointerEvents: "none",
          }}
        />
      </div>
      <div
        style={{
          position: "absolute",
          left: 168,
          bottom: 120,
          writingMode: "vertical-rl",
          fontFamily: FONT_KAI,
          fontSize: 30,
          letterSpacing: 10,
          color: INK2,
          background: "rgba(227,223,210,0.75)",
          padding: "18px 8px",
        }}
      >
        {caption}
      </div>
    </div>
  );
};

/**
 * 立轴（书叶）版式图像页：竖幅素材**完整显示**，不裁切、不放大。
 * ★ 为什么需要它：`PaintingView` 用 object-fit: cover —— 竖幅绣像（1663×2727 之类）
 *   进 1620×770 的宽画框会被裁成只剩腰身一条（坑 #56 的根因）。
 *   本组件改用 contain + 居中留白，两侧露纸色，视觉上就是立轴/书叶本身。
 *   旧片 14 支没有这种页型 → 老片渲染行为完全不受影响。
 */
export const ScrollView: React.FC<{
  src: string;
  caption: string;
  entryFrame: number;
}> = ({ src, caption, entryFrame }) => {
  const frame = useCurrentFrame();
  const local = frame - entryFrame;
  const op = interpolate(local, [0, 12], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const rise = interpolate(local, [0, 14], [18, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  if (local < 0) return null;
  return (
    <div style={{ position: "absolute", inset: 0, opacity: op, transform: `translateY(${rise}px)` }}>
      {/* 纸色底：整幅画面就是一张铺开的宣纸，图片立在其中 */}
      <div
        style={{
          position: "absolute",
          left: 150,
          top: 120,
          right: 150,
          bottom: 190,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          background: PAPER2,
          border: "1px solid rgba(30,27,24,0.16)",
          boxShadow: "0 10px 34px rgba(30,27,24,0.18)",
          overflow: "hidden",
        }}
      >
        <Img
          src={staticFile(src)}
          style={{
            maxWidth: "100%",
            maxHeight: "100%",
            objectFit: "contain",
            filter: "sepia(0.10) saturate(0.92) contrast(0.98) brightness(1.02)",
          }}
        />
        {/* 边缘轻晕染（比 PaintingView 淡，保留书叶白边） */}
        <div
          style={{
            position: "absolute",
            inset: 0,
            boxShadow: `inset 0 0 70px 26px ${PAPER}`,
            pointerEvents: "none",
          }}
        />
      </div>
      <div
        style={{
          position: "absolute",
          left: 168,
          bottom: 120,
          writingMode: "vertical-rl",
          fontFamily: FONT_KAI,
          fontSize: 30,
          letterSpacing: 10,
          color: INK2,
          background: "rgba(227,223,210,0.75)",
          padding: "18px 8px",
        }}
      >
        {caption}
      </div>
    </div>
  );
};

/** 竖排断列时视为「不可置于列首」的标点 */
const V_PUNCT = "、，。；：？！·…—,.;:?!\"'）)》」』";

/**
 * 按列数切分竖排文本，断点吸附到标点边界。
 *  - 优先在标点之后断开（标点留在本列末尾），断点取离等分点最近的那处；
 *  - 标点位置偏离等分点过多时退回等分切点，避免列长失衡；
 *  - 任何一列都不以标点开头（把行首标点挪回上一列末尾）。
 * ★ 纯按字数硬切会让「，」跑到下一列列首（山水篇 s-c2-p3 的「，有可居者」即此坑）。
 */
export const splitVertical = (text: string, columns: number): string[] => {
  const n = text.length;
  if (columns <= 1 || n === 0) return [text];
  const per = Math.ceil(n / columns);
  const lo = Math.max(1, Math.floor(per * 0.55));
  const hi = Math.ceil(per * 1.45);
  const out: string[] = [];
  let start = 0;
  for (let i = 0; i < columns - 1; i++) {
    const ideal = Math.min(n, start + per);
    let best = -1;
    let bestDist = Infinity;
    for (let p = start + 1; p <= n - 1; p++) {
      if (V_PUNCT.includes(text[p - 1])) {
        const dist = Math.abs(p - ideal);
        if (dist < bestDist) {
          bestDist = dist;
          best = p;
        }
      }
    }
    let cut = ideal;
    if (best > 0 && best - start >= lo && best - start <= hi) cut = best;
    while (cut > start + 1 && V_PUNCT.includes(text[cut])) cut--;
    out.push(text.slice(start, cut));
    start = cut;
  }
  out.push(text.slice(start));
  return out.filter((c) => c.length > 0);
};

/** 竖排多列文本 */
export const VerticalText: React.FC<{
  text: string;
  columns?: number;
  fontSize?: number;
  color?: string;
  font?: string;
  columnGap?: number;
  delay?: number;
  stagger?: number;
  lsRatio?: number;
  /**
   * "center" = 绝对定位，按画布宽显式计算 left 并夹在安全区内。
   * ★ 多列竖排必须用这个：靠 flex 居中时，竖排写法的内在宽度在「连续帧增量重排」下会失准，
   *   整块文字会左移甚至被画布裁切（敦煌片 86.8s 即中招，见 pitfall #21）。
   */
  anchor?: "center";
  /** 可用宽度上限（超出自动缩字号，防长引文出画布） */
  maxWidth?: number;
}> = ({
  text,
  columns = 2,
  fontSize = 56,
  color = INK,
  font = FONT_KAI,
  columnGap = 34,
  delay = 0,
  stagger = 8,
  lsRatio = 0.28,
  anchor,
  maxWidth,
}) => {
  const frame = useCurrentFrame();
  // ★ 竖排断列必须避开标点：按字数硬切会让「，」跑到下一列列首（山水篇 s-c2-p3 即中招，
  //   出现「，有可居者」这种列首标点）。这里改成「就近吸附到标点边界」：
  //   先找最近的逗读/句读（在标点之后断开），找不到再退回等分切点，
  //   并保证任何一列都不以标点开头。
  const cols = splitVertical(text, columns);
  // 显式列宽：竖排下由容器显式给出，宽度恒定，不随列的出现/消失变化
  let fs = fontSize;
  let colW = fs * 1.12;
  let totalW = columns * colW + (columns - 1) * columnGap;
  const limit = maxWidth ?? 1920 - 2 * 120;
  if (totalW > limit) {
    fs = fontSize * (limit / totalW);
    colW = fs * 1.12;
    totalW = columns * colW + (columns - 1) * columnGap;
  }
  const safeL = 120, safeR = 120;
  const left = Math.max(safeL, Math.min((1920 - totalW) / 2, 1920 - safeR - totalW));
  const box: React.CSSProperties =
    anchor === "center"
      ? { position: "absolute", left, top: 0, display: "flex", flexDirection: "row-reverse", gap: columnGap }
      : { display: "flex", flexDirection: "row-reverse", gap: columnGap };
  return (
    <div style={box}>
      {cols.map((c, i) => {
        const op = interpolate(frame - delay - i * stagger, [0, 7], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
        // ★ 全部列常驻 DOM（未显现的 opacity 0）：容器内在宽度恒定，
        //   逐列淡入时整块不会重新居中 → 不会位移、不会出画布。
        return (
          <div
            key={i}
            style={{
              writingMode: "vertical-rl",
              width: colW,
              flex: "0 0 auto",
              fontFamily: font,
              fontSize: fs,
              letterSpacing: fs * lsRatio,
              color,
              opacity: op,
              lineHeight: 1.5,
            }}
          >
            {c}
          </div>
        );
      })}
    </div>
  );
};

/** 供随机工具引用 */
export { mulberry32 };
