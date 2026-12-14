// 中国文化系列 · 共享主题与工具
export const INK = "#1E1B18";
export const INK2 = "#3B3234";
export const PAPER = "#E3DFD2";
export const PAPER2 = "#DED4C7";
export const SEAL_RED = "#C82516";

export interface Theme {
  primary: string;
  soft: string;
  accent: string;
  seal: string;
  giant: string;
  series: string;
  subtitle: string;
  chapterLabel: string[];
}

export interface RootItem {
  label: string;
  note: string;
  /** FactBoard 用：大数字与单位（纯数字自动滚动入场） */
  value?: string;
  unit?: string;
}

export interface PageData {
  id: string;
  type:
    | "TitleInk"
    | "ThemeCard"
    | "PaintingPanel"
    | "ScrollPanel"
    | "QuoteScroll"
    | "RootList"
    | "DataGraphic"
    | "BreathGap"
    | "EndCard";
  narration?: string;
  /**
   * 字幕时序 cue（秒，相对本页旁白音频起点）。
   * 由 make_narration 用 edge-tts 的 WordBoundary 词级时间戳算出，
   * build_timeline 带进来；**没有它时 CaptionBar 会退回「整页均匀分配」——
   * 那会让字幕与语音对不上（旧片即如此）**。
   */
  captionCues?: { text: string; start: number; end: number }[];
  chapter?: string;
  char?: string;
  sub?: string;
  title?: string;
  quote?: string;
  source?: string;
  caption?: string;
  /**
   * 片尾图片署名：CC BY 素材必须能查到作者（CC BY 要求署名）。
   * 只在 EndCard 页渲染一行小字，**不进 HUD**（HUD 署名是每页单行满宽，塞不下）。
   */
  image_credit?: string;
  images?: string[];
  resolvedImages?: string[];
  variant?: string;
  items?: RootItem[];
  narrDur?: number;
  t0?: number;
  dur?: number;
  startFrame?: number;
  frames?: number;
  snapExtra?: number;
}

export interface ContentData {
  id: string;
  title: string;
  theme: Theme;
  bgm: string;
  music_credit: string;
  fps: number;
  totalSec: number;
  totalFrames: number;
  pages: PageData[];
}

export const FONT_BRUSH = "'MaShanZheng', 'KaiTi', serif";
export const FONT_TITLE = "'NotoSerifSCBlack', 'Noto Serif SC', serif";
export const FONT_BODY = "'NotoSerifSC', 'Noto Serif SC', serif";
export const FONT_KAI = "'LXGWWenKai', 'KaiTi', serif";

// @font-face 由 parts.tsx 的 GlobalStyles 组件用 staticFile 组装（仅组件内可用）

/** 种子 PRNG（确定性渲染必需） */
export function mulberry32(seed: number) {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** 有机墨团 blob 路径 */
export function blobPath(seed: number, n = 14, rMin = 0.72, rMax = 1.0): string {
  const rnd = mulberry32(seed);
  const pts: [number, number][] = [];
  for (let i = 0; i < n; i++) {
    const ang = (i / n) * Math.PI * 2;
    const r = rMin + rnd() * (rMax - rMin);
    pts.push([Math.cos(ang) * r, Math.sin(ang) * r]);
  }
  // Catmull-Rom → Bezier 平滑闭合
  const p = pts;
  let d = `M ${p[0][0].toFixed(3)} ${p[0][1].toFixed(3)} `;
  for (let i = 0; i < n; i++) {
    const p0 = p[(i - 1 + n) % n];
    const p1 = p[i];
    const p2 = p[(i + 1) % n];
    const p3 = p[(i + 2) % n];
    const c1 = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6];
    const c2 = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6];
    d += `C ${c1[0].toFixed(3)} ${c1[1].toFixed(3)}, ${c2[0].toFixed(3)} ${c2[1].toFixed(3)}, ${p2[0].toFixed(3)} ${p2[1].toFixed(3)} `;
  }
  return d + "Z";
}

/** 主题色 → 纸色插值（粉彩阶） */
export function hexLerp(a: string, b: string, t: number): string {
  const pa = parseInt(a.slice(1), 16);
  const pb = parseInt(b.slice(1), 16);
  const r = Math.round(((pa >> 16) & 255) * (1 - t) + ((pb >> 16) & 255) * t);
  const g = Math.round(((pa >> 8) & 255) * (1 - t) + ((pb >> 8) & 255) * t);
  const bl = Math.round((pa & 255) * (1 - t) + (pb & 255) * t);
  return `#${((r << 16) | (g << 8) | bl).toString(16).padStart(6, "0")}`;
}

/** 叙事文本分块（字幕用） */
export function chunkText(text: string, maxLen = 20): string[] {
  const clean = text.replace(/\s+/g, "");
  const parts: string[] = [];
  let buf = "";
  for (const ch of clean) {
    buf += ch;
    if ("。！？；".includes(ch) && buf.length >= 8) {
      parts.push(buf);
      buf = "";
    } else if ("，、——".includes(ch) && buf.length >= maxLen - 6) {
      parts.push(buf);
      buf = "";
    } else if (buf.length >= maxLen) {
      parts.push(buf);
      buf = "";
    }
  }
  if (buf) parts.push(buf);
  return parts.length ? parts : [clean];
}
