// DataGraphic 变体：bagua / starchart / palaces / sichua / lineage / exam / schools / schoolsmap
//   / caves / beasts / crafts / kilns / glaze
import React from "react";
import { useCurrentFrame, interpolate, Easing } from "remotion";
import { INK, INK2, PAPER, SEAL_RED, Theme, FONT_BODY, FONT_KAI, FONT_TITLE, hexLerp, mulberry32, blobPath, chunkText } from "./theme";
import { PaperBase, CaptionBar, Seal } from "./parts";
import { PageData } from "./theme";

const ease = (f: number, d0: number, d1: number, o = 0, l = 1) =>
  interpolate(f, [d0, d1], [o, l], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });

interface GProps {
  page: PageData;
  ctx: { theme: Theme; credit: string; progress: number; chapter: string };
}

const GraphicShell: React.FC<GProps & { children: React.ReactNode; capDelay?: number }> = ({
  page, ctx, children, capDelay = 8,
}) => {
  const narrFrames = Math.round((page.narrDur || 0) * 30);
  // ★ 分块必须走 theme.chunkText（规范实现），不得在本文件内联第三套规则
  //   —— 内联版阈值（20/24）会让无 cue 的旧片字幕整段偏长；
  //   同时必须透传 cues，否则本页永远退回「整页均分」，字幕与语音对不上。
  const chunks = page.narration ? chunkText(page.narration) : [];
  return (
    <PaperBase theme={ctx.theme} chapter={ctx.chapter} progress={ctx.progress} credit={ctx.credit}>
      <div style={{ position: "absolute", left: 150, top: 130, display: "flex", alignItems: "flex-end", gap: 28 }}>
        <div style={{ fontFamily: FONT_TITLE, fontSize: 64, letterSpacing: 14, color: INK }}>{page.title}</div>
        <div style={{ fontFamily: FONT_KAI, fontSize: 26, letterSpacing: 6, color: INK2, opacity: 0.75, paddingBottom: 8 }}>{page.sub}</div>
      </div>
      {children}
      <CaptionBar chunks={chunks} narrStartFrame={capDelay} narrFrames={Math.max(30, narrFrames - capDelay)} cues={page.captionCues} />
    </PaperBase>
  );
};

/* 数字事实卡：大数字滚动 + 标签 */
const Facts: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const items = (page.items || []).slice(0, 4);
  const n = items.length || 1;
  const gridW = 1420;
  const cellW = (gridW - (n - 1) * 30) / n;
  return (
    <GraphicShell page={page} ctx={ctx}>
      <div style={{ position: "absolute", left: 250, right: 250, top: 300, display: "flex", gap: 30 }}>
        {items.map((it, i) => {
          const d = 12 + i * 8;
          const u = ease(f, d, d + 14);
          const num = parseFloat((it.value || "0").replace(/[^\d.]/g, ""));
          const isNum = /^[\d.]+$/.test((it.value || "").trim());
          // 滚动结束后落到精确值：832.8 不能被四舍五入成 833（与旁白口径会不一致）
          const roll = ease(f, d, d + 40, 0, 1);
          const shown = isNum ? (roll >= 1 ? num : Math.round(num * roll)) : it.value;
          const valSize = (it.value || "").trim().length > 4 ? 70 : 92;
          return (
            <div
              key={i}
              style={{
                width: cellW,
                opacity: u,
                transform: `translateY(${(1 - u) * 30}px)`,
              }}
            >
              <div
                style={{
                  background: `linear-gradient(180deg, ${hexLerp(theme.primary, PAPER, 0.12 + (i % 3) * 0.13)}, ${hexLerp(theme.primary, PAPER, 0.3 + (i % 3) * 0.13)})`,
                  borderRadius: 12,
                  padding: "38px 18px 30px",
                  textAlign: "center",
                  boxShadow: "0 4px 18px rgba(30,27,24,0.16)",
                  height: 300,
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  justifyContent: "center",
                }}
              >
                <div style={{ display: "flex", alignItems: "baseline", justifyContent: "center" }}>
                  <span style={{ fontFamily: FONT_TITLE, fontSize: valSize, lineHeight: 1, color: PAPER }}>{shown}</span>
                  {it.unit ? (
                    <span style={{ fontFamily: FONT_KAI, fontSize: 34, color: PAPER, opacity: 0.9, marginLeft: 8 }}>{it.unit}</span>
                  ) : null}
                </div>
                <div style={{ width: 56, height: 2, background: "rgba(227,223,210,0.6)", margin: "22px 0 16px" }} />
                <div style={{ fontFamily: FONT_KAI, fontSize: 25, letterSpacing: 4, color: PAPER, opacity: 0.95 }}>{it.label}</div>
              </div>
              {it.note ? (
                <div style={{ fontFamily: FONT_KAI, fontSize: 21, color: INK2, letterSpacing: 3, textAlign: "center", marginTop: 16, opacity: 0.85 }}>
                  {it.note}
                </div>
              ) : null}
            </div>
          );
        })}
      </div>
    </GraphicShell>
  );
};

/* 太极八卦逐位生长 */
const Bagua: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const trigrams = ["乾☰", "兑☱", "离☲", "震☳", "巽☴", "坎☵", "艮☶", "坤☷"];
  const cx = 960, cy = 530;
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {/* 太极 */}
        <g transform={`translate(${cx} ${cy}) scale(${ease(f, 4, 22, 0.2, 1)})`}>
          <circle r={190} fill={PAPER} stroke={INK} strokeWidth={3} />
          <path d="M 0 -190 A 190 190 0 0 1 0 190 A 95 95 0 0 1 0 0 A 95 95 0 0 0 0 -190 Z" fill={INK} />
          <circle cx={0} cy={-95} r={30} fill={INK} />
          <circle cx={0} cy={95} r={30} fill={PAPER} />
        </g>
        {/* 八卦 */}
        {trigrams.map((t, i) => {
          const ang = -90 + i * 45;
          const rad = 350;
          const x = cx + Math.cos((ang * Math.PI) / 180) * rad;
          const y = cy + Math.sin((ang * Math.PI) / 180) * rad;
          const u = ease(f, 26 + i * 6, 40 + i * 6);
          return (
            <g key={i} transform={`translate(${x} ${y}) scale(${u})`} opacity={u}>
              <circle r={56} fill={hexLerp(theme.primary, PAPER, 0.15)} stroke={INK} strokeWidth={1.5} />
              <text textAnchor="middle" dy={-8} fontFamily={FONT_KAI} fontSize={30} fill={PAPER}>
                {t.slice(0, 1)}
              </text>
              <text textAnchor="middle" dy={26} fontFamily={FONT_KAI} fontSize={24} fill={PAPER} opacity={0.9}>
                {t.slice(1)}
              </text>
            </g>
          );
        })}
      </svg>
    </GraphicShell>
  );
};

/* 十四主星环列 */
const Starchart: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const zi = ["紫微", "天机", "太阳", "武曲", "天同", "廉贞"];
  const fu = ["天府", "太阴", "贪狼", "巨门", "天相", "天梁", "七杀", "破军"];
  const cx = 960, cy = 545;
  const rings = [
    { stars: zi, r: 215, color: theme.primary },
    { stars: fu, r: 330, color: hexLerp(theme.primary, INK, 0.25) },
  ];
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {[215, 330].map((r, i) => (
          <circle key={r} cx={cx} cy={cy} r={r} fill="none" stroke={INK} strokeWidth={1.2} opacity={ease(f, 4 + i * 4, 14 + i * 4, 0, 0.5)} />
        ))}
        <circle cx={cx} cy={cy} r={110} fill={theme.primary} opacity={ease(f, 2, 12, 0, 0.92)} />
        <text x={cx} y={cy - 6} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={44} fill={PAPER} opacity={ease(f, 10, 18)}>
          命盘
        </text>
        <text x={cx} y={cy + 38} textAnchor="middle" fontFamily={FONT_KAI} fontSize={22} fill={PAPER} opacity={0.8}>
          十四主星
        </text>
        {rings.map((ring, ri) =>
          ring.stars.map((s, i) => {
            const ang = -90 + (i * 360) / ring.stars.length;
            const x = cx + Math.cos((ang * Math.PI) / 180) * ring.r;
            const y = cy + Math.sin((ang * Math.PI) / 180) * ring.r;
            const d = 20 + (ri * 8 + i) * 4;
            const u = ease(f, d, d + 12);
            return (
              <g key={`${ri}-${i}`} transform={`translate(${x} ${y})`} opacity={u}>
                <circle r={40} fill={ring.color} />
                <text textAnchor="middle" dy={8} fontFamily={FONT_KAI} fontSize={24} fill={PAPER}>
                  {s}
                </text>
              </g>
            );
          })
        )}
      </svg>
    </GraphicShell>
  );
};

/* 十二宫环 */
const Palaces: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const pal = ["命宫", "兄弟", "夫妻", "子女", "财帛", "疾厄", "迁移", "交友", "官禄", "田宅", "福德", "父母"];
  const cx = 960, cy = 560, R = 330;
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        <circle cx={cx} cy={cy} r={R} fill="none" stroke={INK} strokeWidth={1.5} opacity={0.55} />
        <circle cx={cx} cy={cy} r={170} fill={theme.primary} opacity={0.92} />
        <text x={cx} y={cy + 6} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={40} fill={PAPER}>十二宫</text>
        {pal.map((p, i) => {
          const a0 = -90 + i * 30 - 15;
          const a1 = a0 + 30;
          const rad = (a: number) => ((a * Math.PI) / 180);
          const x0 = cx + Math.cos(rad(a0)) * R, y0 = cy + Math.sin(rad(a0)) * R;
          const x1 = cx + Math.cos(rad(a1)) * R, y1 = cy + Math.sin(rad(a1)) * R;
          const xm = cx + Math.cos(rad(a0 + 15)) * R, ym = cy + Math.sin(rad(a0 + 15)) * R;
          const u = ease(f, 10 + i * 5, 24 + i * 5);
          return (
            <g key={i} opacity={u} transform={`translate(${(1 - u) * 14 * Math.cos(rad(a0 + 15))} ${(1 - u) * 14 * Math.sin(rad(a0 + 15))})`}>
              <path
                d={`M ${cx} ${cy} L ${x0} ${y0} A ${R} ${R} 0 0 1 ${x1} ${y1} Z`}
                fill={hexLerp(theme.primary, PAPER, 0.12 + (i % 3) * 0.14)}
                stroke={PAPER}
                strokeWidth={2}
              />
              <text x={xm} y={ym} textAnchor="middle" dy={8} fontFamily={FONT_KAI} fontSize={28} fill={i % 3 === 0 ? PAPER : INK}>
                {p}
              </text>
            </g>
          );
        })}
      </svg>
    </GraphicShell>
  );
};

/* 四化飞星 */
const Sichua: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const items = [
    { k: "化禄", note: "缘起 · 财禄", color: "#2E7D5B" },
    { k: "化权", note: "执掌 · 权柄", color: "#B33A2B" },
    { k: "化科", note: "名望 · 文书", color: "#2F5E8C" },
    { k: "化忌", note: "执碍 · 折耗", color: "#3B3234" },
  ];
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {/* 中心命盘简形 */}
        <g transform="translate(960 560)">
          <circle r={170} fill={theme.primary} opacity={0.9} />
          <text y={-6} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={40} fill={PAPER}>本命盘</text>
          <text y={40} textAnchor="middle" fontFamily={FONT_KAI} fontSize={22} fill={PAPER} opacity={0.8}>生年四化</text>
        </g>
        {items.map((it, i) => {
          const ang = -90 + i * 90;
          const x = 960 + Math.cos((ang * Math.PI) / 180) * 300;
          const y = 560 + Math.sin((ang * Math.PI) / 180) * 265;
          const d = 16 + i * 10;
          const u = ease(f, d, d + 14);
          const lineU = ease(f, d, d + 10);
          return (
            <g key={i} opacity={u}>
              <line
                x1={960 + Math.cos((ang * Math.PI) / 180) * 180}
                y1={560 + Math.sin((ang * Math.PI) / 180) * 180}
                x2={960 + Math.cos((ang * Math.PI) / 180) * (180 + 115 * lineU)}
                y2={560 + Math.sin((ang * Math.PI) / 180) * (180 + 95 * lineU)}
                stroke={it.color}
                strokeWidth={3}
                strokeDasharray="10 6"
              />
              <circle cx={x} cy={y} r={72} fill={it.color} />
              <text x={x} y={y - 6} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={30} fill={PAPER}>{it.k}</text>
              <text x={x} y={y + 28} textAnchor="middle" fontFamily={FONT_KAI} fontSize={19} fill={PAPER} opacity={0.85}>{it.note}</text>
            </g>
          );
        })}
      </svg>
    </GraphicShell>
  );
};

/* 四书五经谱系树 */
const Lineage: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const si = ["大学", "中庸", "论语", "孟子"];
  const wu = ["诗", "书", "礼", "易", "春秋"];
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {/* 主干 */}
        <line x1={960} y1={300} x2={960} y2={470} stroke={INK} strokeWidth={5} opacity={ease(f, 4, 12, 0, 0.85)} />
        <circle cx={960} cy={280} r={78} fill={theme.primary} opacity={ease(f, 2, 12, 0, 0.95)} />
        <text x={960} y={292} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={36} fill={PAPER}>经学</text>
        {/* 左枝 四书 */}
        <path d={`M 960 470 C 800 540 700 560 560 600`} stroke={INK} strokeWidth={3.5} fill="none" opacity={ease(f, 14, 24, 0, 0.85)} />
        <text x={620} y={560} fontFamily={FONT_KAI} fontSize={30} fill={INK} opacity={ease(f, 18, 26)}>四书</text>
        {si.map((s, i) => {
          const x = 300 + i * 175, y = 700;
          const u = ease(f, 26 + i * 6, 40 + i * 6);
          return (
            <g key={s} transform={`translate(${x} ${y}) scale(${0.7 + u * 0.3})`} opacity={u}>
              <rect x={-62} y={-44} width={124} height={88} rx={10} fill={hexLerp(theme.primary, PAPER, 0.18)} stroke={INK} strokeWidth={1.5} />
              <text textAnchor="middle" dy={12} fontFamily={FONT_TITLE} fontSize={34} fill={PAPER}>{s}</text>
            </g>
          );
        })}
        {/* 右枝 五经 */}
        <path d={`M 960 470 C 1120 540 1220 560 1360 600`} stroke={INK} strokeWidth={3.5} fill="none" opacity={ease(f, 20, 30, 0, 0.85)} />
        <text x={1230} y={560} fontFamily={FONT_KAI} fontSize={30} fill={INK} opacity={ease(f, 24, 32)}>五经</text>
        {wu.map((s, i) => {
          const x = 1080 + i * 175, y = 700;
          const u = ease(f, 34 + i * 6, 48 + i * 6);
          return (
            <g key={s} transform={`translate(${x} ${y}) scale(${0.7 + u * 0.3})`} opacity={u}>
              <rect x={-62} y={-44} width={124} height={88} rx={10} fill={hexLerp(theme.primary, PAPER, 0.05)} stroke={INK} strokeWidth={1.5} />
              <text textAnchor="middle" dy={12} fontFamily={FONT_TITLE} fontSize={34} fill={PAPER}>{s}</text>
            </g>
          );
        })}
      </svg>
    </GraphicShell>
  );
};

/* 科举阶梯 */
const Exam: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const steps = ["童生", "秀才", "举人", "贡士", "进士", "状元"];
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {steps.map((s, i) => {
          const w = 240;
          const x = 220 + i * 250;
          const y = 820 - i * 105;
          const u = ease(f, 10 + i * 8, 26 + i * 8);
          const last = i === steps.length - 1;
          return (
            <g key={s} transform={`translate(${x} ${y}) scale(${0.75 + u * 0.25})`} opacity={u}>
              <rect x={0} y={0} width={w} height={88} rx={8} fill={last ? SEAL_RED : hexLerp(theme.primary, PAPER, 0.1 + i * 0.13)} stroke={INK} strokeWidth={1.5} />
              <text x={w / 2} y={54} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={38} fill={PAPER}>{s}</text>
              {i > 0 ? <text x={w / 2} y={-14} textAnchor="middle" fontFamily={FONT_KAI} fontSize={22} fill={INK} opacity={0.7}>↑</text> : null}
            </g>
          );
        })}
      </svg>
    </GraphicShell>
  );
};

/* 汉传八宗 */
const Schools: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const sects = [
    { k: "禅宗", n: "直指人心" },
    { k: "净土", n: "称名念佛" },
    { k: "天台", n: "一心三观" },
    { k: "华严", n: "四法界" },
    { k: "法相", n: "唯识无境" },
    { k: "三论", n: "中道实相" },
    { k: "律宗", n: "持戒精进" },
    { k: "密宗", n: "三密相应" },
  ];
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        <g transform="translate(960 570)">
          <circle r={125} fill={theme.primary} opacity={ease(f, 2, 12, 0, 0.94)} />
          <text y={-4} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={42} fill={PAPER}>八宗</text>
          <text y={44} textAnchor="middle" fontFamily={FONT_KAI} fontSize={22} fill={PAPER} opacity={0.85}>隋唐并弘</text>
          {sects.map((s, i) => {
            const ang = -112.5 + i * 45;
            const rad = (ang * Math.PI) / 180;
            const x = Math.cos(rad) * 320, y = Math.sin(rad) * 265;
            const d = 14 + i * 6;
            const u = ease(f, d, d + 12);
            return (
              <g key={s.k} transform={`translate(${x} ${y}) scale(${0.7 + u * 0.3})`} opacity={u}>
                <circle r={64} fill={hexLerp(theme.primary, PAPER, 0.12 + (i % 3) * 0.13)} stroke={INK} strokeWidth={1.2} />
                <text y={-6} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={28} fill={PAPER}>{s.k}</text>
                <text y={26} textAnchor="middle" fontFamily={FONT_KAI} fontSize={17} fill={PAPER} opacity={0.9}>{s.n}</text>
              </g>
            );
          })}
        </g>
      </svg>
    </GraphicShell>
  );
};

/* 百家图谱 */
const SchoolsMap: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const schools = [
    { k: "儒", c: "#B33A2B" },
    { k: "墨", c: "#3B3234" },
    { k: "道", c: "#2F4B55" },
    { k: "法", c: "#8C6A2F" },
    { k: "名", c: "#2F5E8C" },
    { k: "阴阳", c: "#5B3A6E" },
    { k: "纵横", c: "#2E7D5B" },
    { k: "兵", c: "#7A2E2E" },
    { k: "农", c: "#4A6B2F" },
    { k: "杂", c: "#6B5A4A" },
  ];
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        <g transform="translate(960 570)">
          <circle r={115} fill={INK} opacity={ease(f, 2, 12, 0, 0.95)} />
          <text y={16} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={60} fill={PAPER}>道</text>
          <circle r={115} fill="none" stroke={INK} strokeWidth={1.2} opacity={0.4} />
          {schools.map((s, i) => {
            const ang = -90 + (i * 360) / schools.length;
            const rad = (ang * Math.PI) / 180;
            const x = Math.cos(rad) * 330, y = Math.sin(rad) * 285;
            const d = 12 + i * 5;
            const u = ease(f, d, d + 11);
            const lineU = ease(f, d, d + 9, 0, 1);
            return (
              <g key={s.k} opacity={u}>
                <line x1={Math.cos(rad) * 121} y1={Math.sin(rad) * 121} x2={Math.cos(rad) * (121 + 195 * lineU)} y2={Math.sin(rad) * (121 + 160 * lineU)} stroke={s.c} strokeWidth={2.5} opacity={0.7} />
                <g transform={`translate(${x} ${y}) scale(${0.7 + u * 0.3})`}>
                  <circle r={56} fill={s.c} />
                  <text y={16} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={40} fill={PAPER}>{s.k}</text>
                </g>
              </g>
            );
          })}
        </g>
      </svg>
    </GraphicShell>
  );
};

/* 莫高窟千年营建时间轴（敦煌） */
const Caves: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const eras = [
    { k: "十六国", y: "366年", n: "乐僔开凿第一窟" },
    { k: "北魏", y: "439年", n: "九色鹿本生" },
    { k: "西魏", y: "535年", n: "285窟有纪年题记" },
    { k: "隋", y: "581年", n: "窟数骤增近百" },
    { k: "盛唐", y: "705年", n: "营建顶峰 · 千窟之国" },
    { k: "归义军", y: "848年", n: "张曹两家接力营造" },
    { k: "西夏", y: "1036年", n: "回鹘风融入壁画" },
    { k: "元", y: "1227年", n: "密教题材收尾" },
  ];
  const axisY = 560;
  const x0 = 260, x1 = 1680;
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        <line x1={x0 - 40} y1={axisY} x2={x1 + 40} y2={axisY} stroke={INK} strokeWidth={2.5} opacity={ease(f, 2, 12, 0, 0.75)} />
        {eras.map((e, i) => {
          const x = x0 + ((x1 - x0) * i) / (eras.length - 1);
          const up = i % 2 === 0;
          const d = 8 + i * 6;
          const u = ease(f, d, d + 12);
          const nodeY = axisY + (up ? -70 : 70);
          return (
            <g key={e.k} opacity={u} transform={`translate(${x} ${nodeY}) scale(${0.75 + u * 0.25})`}>
              <circle cx={0} cy={up ? 70 : -70} r={10} fill={theme.primary} />
              <rect x={-105} y={up ? -150 : 0} width={210} height={150} rx={12} fill={hexLerp(theme.primary, PAPER, 0.12 + (i % 2) * 0.16)} stroke={INK} strokeWidth={1.2} opacity={0.96} />
              <text y={up ? -108 : 46} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={34} fill={PAPER}>{e.k}</text>
              <text y={up ? -66 : 88} textAnchor="middle" fontFamily={FONT_KAI} fontSize={24} fill={PAPER} opacity={0.9}>{e.y}</text>
              <text y={up ? -32 : 122} textAnchor="middle" fontFamily={FONT_KAI} fontSize={17} fill={PAPER} opacity={0.75}>{e.n}</text>
            </g>
          );
        })}
      </svg>
    </GraphicShell>
  );
};

/* 异兽环列（山海经） */
const Beasts: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const beasts = [
    { k: "九尾狐", n: "青丘 · 其音如婴儿" },
    { k: "饕餮", n: "羊身人面 · 目在腋下" },
    { k: "烛龙", n: "视为昼 · 瞑为夜" },
    { k: "应龙", n: "杀蚩尤 · 助禹治水" },
    { k: "刑天", n: "断首 · 操干戚以舞" },
    { k: "精卫", n: "衔西山木石填东海" },
    { k: "帝江", n: "如黄囊 · 浑敦无面目" },
    { k: "毕方", n: "独脚青鸟 · 见则讹火" },
  ];
  const cx = 960, cy = 545;
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        <circle cx={cx} cy={cy} r={330} fill="none" stroke={INK} strokeWidth={1.2} opacity={ease(f, 2, 12, 0, 0.4)} />
        <circle cx={cx} cy={cy} r={130} fill={theme.primary} opacity={ease(f, 2, 12, 0, 0.94)} />
        <text x={cx} y={cy - 4} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={46} fill={PAPER}>山海</text>
        <text x={cx} y={cy + 42} textAnchor="middle" fontFamily={FONT_KAI} fontSize={21} fill={PAPER} opacity={0.85}>异兽环列</text>
        {beasts.map((b, i) => {
          const ang = -90 + (i * 360) / beasts.length;
          const rad = (ang * Math.PI) / 180;
          const x = cx + Math.cos(rad) * 330, y = cy + Math.sin(rad) * 280;
          const d = 12 + i * 6;
          const u = ease(f, d, d + 11);
          const lineU = ease(f, d, d + 9, 0, 1);
          return (
            <g key={b.k} opacity={u}>
              <line x1={cx + Math.cos(rad) * 136} y1={cy + Math.sin(rad) * 136} x2={cx + Math.cos(rad) * (136 + 175 * lineU)} y2={cy + Math.sin(rad) * (136 + 130 * lineU)} stroke={INK} strokeWidth={2} opacity={0.55} />
              <g transform={`translate(${x} ${y}) scale(${0.72 + u * 0.28})`}>
                <circle r={62} fill={hexLerp(theme.primary, PAPER, 0.1 + (i % 3) * 0.14)} stroke={INK} strokeWidth={1.2} />
                <text y={9} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={27} fill={PAPER}>{b.k}</text>
              </g>
              <text x={x} y={y + (Math.sin(rad) >= 0 ? 92 : -74)} textAnchor="middle" fontFamily={FONT_KAI} fontSize={17} fill={INK2} opacity={u * 0.85}>{b.n}</text>
            </g>
          );
        })}
      </svg>
    </GraphicShell>
  );
};

/* 十八卷卷目环列（天工开物） */
const Crafts: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const rolls = [
    { k: "乃粒", n: "五谷种植" },
    { k: "乃服·彰施", n: "蚕桑织染" },
    { k: "粹精·作咸", n: "粮加工与盐" },
    { k: "甘嗜·膏液", n: "糖与油" },
    { k: "曲蘖", n: "酒曲" },
    { k: "陶埏", n: "砖瓦陶瓷" },
    { k: "冶铸·锤锻·五金", n: "金属冶锻" },
    { k: "舟车·佳兵", n: "舟楫与兵器" },
    { k: "杀青·丹青·珠玉", n: "纸墨与宝玉" },
  ];
  const cx = 960, cy = 560;
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        <g transform={`translate(${cx} ${cy})`}>
          <circle r={118} fill={theme.primary} opacity={ease(f, 2, 12, 0, 0.94)} />
          <text y={-4} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={38} fill={PAPER}>天工</text>
          <text y={40} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={38} fill={PAPER}>开物</text>
          {rolls.map((r, i) => {
            const ang = -90 + (i * 360) / rolls.length;
            const rad = (ang * Math.PI) / 180;
            const x = Math.cos(rad) * 340, y = Math.sin(rad) * 275;
            const d = 10 + i * 6;
            const u = ease(f, d, d + 11);
            const lineU = ease(f, d, d + 9, 0, 1);
            return (
              <g key={r.k} opacity={u}>
                <line x1={Math.cos(rad) * 124} y1={Math.sin(rad) * 124} x2={Math.cos(rad) * (124 + 195 * lineU)} y2={Math.sin(rad) * (124 + 130 * lineU)} stroke={INK} strokeWidth={2} opacity={0.5} />
                <g transform={`translate(${x} ${y}) scale(${0.72 + u * 0.28})`}>
                  <rect x={-100} y={-34} width={200} height={68} rx={34} fill={hexLerp(theme.primary, PAPER, 0.1 + (i % 3) * 0.14)} stroke={INK} strokeWidth={1.2} />
                  <text y={-2} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={r.k.length > 5 ? 21 : 25} fill={PAPER}>{r.k}</text>
                  <text y={24} textAnchor="middle" fontFamily={FONT_KAI} fontSize={15} fill={PAPER} opacity={0.85}>{r.n}</text>
                </g>
              </g>
            );
          })}
        </g>
      </svg>
    </GraphicShell>
  );
};

/* ===== 瓷器专属变体（程序化生成，不依赖素材图） ===== */

/** 裂纹网络：随机点 + 近邻连线（确定性 PRNG，渲染可复现） */
const crackEdges = (seed: number, w: number, h: number, n: number, k = 3): string[] => {
  const rnd = mulberry32(seed);
  const pts: [number, number][] = [];
  for (let i = 0; i < n; i++) pts.push([rnd() * w, rnd() * h]);
  const out: string[] = [];
  for (let i = 0; i < n; i++) {
    const cand = pts
      .map((p, j) => ({ j, d: (p[0] - pts[i][0]) ** 2 + (p[1] - pts[i][1]) ** 2 }))
      .filter((o) => o.j !== i)
      .sort((a, b) => a.d - b.d);
    for (const o of cand.slice(0, k)) {
      out.push(`M ${pts[i][0].toFixed(1)} ${pts[i][1].toFixed(1)} L ${pts[o.j][0].toFixed(1)} ${pts[o.j][1].toFixed(1)}`);
    }
  }
  return out;
};

/** 兔毫：自下而上的竖向毫纹 */
const hareStrokes = (seed: number, w: number, h: number, n: number): string[] => {
  const rnd = mulberry32(seed);
  const out: string[] = [];
  for (let i = 0; i < n; i++) {
    const x = rnd() * w;
    const len = h * (0.3 + rnd() * 0.6);
    const y0 = h - len;
    const bend = rnd() * 10 - 5;
    out.push(`M ${x.toFixed(1)} ${h.toFixed(1)} Q ${(x + bend).toFixed(1)} ${(y0 + len / 2).toFixed(1)} ${(x + bend * 0.4).toFixed(1)} ${y0.toFixed(1)}`);
  }
  return out;
};

/** 油滴：随机结晶斑点 */
const spotDots = (seed: number, w: number, h: number, n: number) => {
  const rnd = mulberry32(seed);
  const out: { x: number; y: number; r: number }[] = [];
  for (let i = 0; i < n; i++) out.push({ x: rnd() * w, y: rnd() * h, r: 1.6 + rnd() * 4.4 });
  return out;
};

/** 缠枝：藤蔓曲线 */
const vinePaths = (w: number, h: number): string[] => {
  const out: string[] = [];
  for (let i = 0; i < 3; i++) {
    const y = h * (0.22 + i * 0.28);
    out.push(
      `M 0 ${y.toFixed(1)} C ${(w * 0.22).toFixed(1)} ${(y - 46).toFixed(1)}, ${(w * 0.48).toFixed(1)} ${(y + 52).toFixed(1)}, ${(w * 0.74).toFixed(1)} ${(y - 18).toFixed(1)} S ${(w * 0.94).toFixed(1)} ${(y + 34).toFixed(1)} ${w.toFixed(1)} ${(y + 8).toFixed(1)}`
    );
  }
  return out;
};

const VINE_LEAVES: [number, number, number][] = [
  [0.12, 0.26, 25], [0.26, 0.44, -20], [0.38, 0.62, 30], [0.52, 0.34, -28],
  [0.64, 0.52, 22], [0.76, 0.26, -24], [0.86, 0.58, 18], [0.93, 0.32, -16],
];

/* 釉面样本墙：六种釉面全部由代码参数化生成（开片/兔毫/油滴/乳浊斑/缠枝） */
const Glaze: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  // 釉色本身即内容，故底色用具名釉色（略向纸色靠拢以融入全片）；结构元素仍随主题色
  const samples = [
    { k: "天青", n: "汝窑 · 蟹爪开片", kind: "crack", base: "#AFC5C8", accent: "#2F4B55" },
    { k: "粉青", n: "哥窑 · 金丝铁线", kind: "crack2", base: "#C2D1C6", accent: "#9A7A3C" },
    { k: "黑釉", n: "建盏 · 兔毫", kind: "hare", base: "#4E4C47", accent: "#A58A5C" },
    { k: "天目", n: "油滴 · 结晶斑", kind: "spot", base: "#56534B", accent: "#D2CCBB" },
    { k: "玫瑰紫", n: "钧窑 · 乳浊斑", kind: "blob", base: "#A78E99", accent: "#7E4E63" },
    { k: "青花", n: "缠枝 · 笔意", kind: "vine", base: "#EFEBE0", accent: "#2E5C96" },
  ];
  const colW = 453;
  const gw = colW - 24, gh = 176;
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {samples.map((s, i) => {
          const col = i % 3, row = Math.floor(i / 3);
          const x = 250 + col * (colW + 30);
          const y = row === 0 ? 272 : 566;
          const d = 10 + i * 7;
          const u = ease(f, d, d + 14);
          const tex = (() => {
            switch (s.kind) {
              case "crack":
                return crackEdges(101 + i * 37, gw, gh, 120, 3).map((d, k) => (
                  <path key={k} d={d} stroke={INK} strokeWidth={0.9} fill="none" opacity={0.3} />
                ));
              case "crack2":
                return (
                  <g>
                    {crackEdges(211 + i * 37, gw, gh, 60, 3).map((d, k) => (
                      <path key={`a${k}`} d={d} stroke={INK} strokeWidth={1.5} fill="none" opacity={0.42} />
                    ))}
                    {crackEdges(307 + i * 37, gw, gh, 140, 3).map((d, k) => (
                      <path key={`b${k}`} d={d} stroke={s.accent} strokeWidth={0.7} fill="none" opacity={0.6} />
                    ))}
                  </g>
                );
              case "hare":
                return hareStrokes(401 + i * 37, gw, gh, 130).map((d, k) => (
                  <path key={k} d={d} stroke={s.accent} strokeWidth={1.1} fill="none" opacity={0.5} strokeLinecap="round" />
                ));
              case "spot":
                return spotDots(503 + i * 37, gw, gh, 72).map((p, k) => (
                  <ellipse key={k} cx={p.x} cy={p.y} rx={p.r} ry={p.r * 0.72} fill={s.accent} opacity={0.7} />
                ));
              case "blob":
                return [0, 1, 2, 3, 4, 5, 6, 7].map((k) => (
                  <path
                    key={k}
                    d={blobPath(607 + k * 29 + i * 37, 12, 0.45, 1)}
                    transform={`translate(${(gw * (0.14 + (k % 4) * 0.24)).toFixed(0)} ${(gh * (0.26 + (k % 3) * 0.27)).toFixed(0)}) scale(${(22 + (k % 3) * 12).toFixed(0)})`}
                    fill={s.accent}
                    opacity={0.3}
                  />
                ));
              case "vine":
                return (
                  <g>
                    {vinePaths(gw, gh).map((d, k) => (
                      <path key={`v${k}`} d={d} stroke={s.accent} strokeWidth={2.8} fill="none" opacity={0.8} />
                    ))}
                    {VINE_LEAVES.map(([lx, ly, rot], k) => (
                      <ellipse
                        key={`l${k}`}
                        cx={(gw * lx).toFixed(0)}
                        cy={(gh * ly).toFixed(0)}
                        rx={14}
                        ry={6.4}
                        transform={`rotate(${rot} ${(gw * lx).toFixed(0)} ${(gh * ly).toFixed(0)})`}
                        fill={s.accent}
                        opacity={0.78}
                      />
                    ))}
                    {[[0.3, 0.34], [0.62, 0.58]].map(([fx, fy], k) => (
                      <g key={`f${k}`} opacity={0.85}>
                        {[0, 1, 2, 3, 4].map((a) => {
                          const ang = (a * 72 * Math.PI) / 180;
                          const px = gw * fx + Math.cos(ang) * 9;
                          const py = gh * fy + Math.sin(ang) * 9;
                          return (
                            <ellipse
                              key={a}
                              cx={px.toFixed(1)}
                              cy={py.toFixed(1)}
                              rx={7.5}
                              ry={4}
                              transform={`rotate(${(a * 72).toFixed(0)} ${px.toFixed(1)} ${py.toFixed(1)})`}
                              fill={s.accent}
                            />
                          );
                        })}
                        <circle cx={(gw * fx).toFixed(0)} cy={(gh * fy).toFixed(0)} r={3.6} fill={s.accent} />
                      </g>
                    ))}
                  </g>
                );
              default:
                return null;
            }
          })();
          return (
            <g key={s.k} opacity={u} transform={`translate(${x} ${y}) scale(${0.94 + u * 0.06})`}>
              <defs>
                <clipPath id={`gzclip${i}`}>
                  <rect x={0} y={0} width={gw} height={gh} rx={10} />
                </clipPath>
              </defs>
              <rect x={0} y={0} width={gw} height={gh} rx={10} fill={s.base} stroke={INK} strokeWidth={1.2} />
              <g clipPath={`url(#gzclip${i})`}>{tex}</g>
              <text x={0} y={gh + 44} fontFamily={FONT_TITLE} fontSize={27} fill={INK}>{s.k}</text>
              <text x={0} y={gh + 74} fontFamily={FONT_KAI} fontSize={17} fill={INK2} opacity={0.8}>{s.n}</text>
            </g>
          );
        })}
      </svg>
    </GraphicShell>
  );
};

/* 窑口朝代轴 + 釉色谱：轴上是时代与名窑，下带是釉色标本 */
const Kilns: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const eras = [
    { k: "唐", y: "618", kou: "越窑 · 邢窑", n: "白瓷初成" },
    { k: "宋", y: "960", kou: "汝官哥钧定", n: "名窑迭出" },
    { k: "元", y: "1271", kou: "磁州 · 景德镇", n: "青花东来" },
    { k: "明", y: "1368", kou: "景德镇御窑", n: "官样规制" },
    { k: "清", y: "1644", kou: "康雍乾御窑", n: "粉彩繁盛" },
  ];
  // 釉色谱：具名釉色（属内容）+ 归属时代 + 一句特征
  const glazes = [
    { n: "白瓷", c: "#EDE7DA", era: "唐 · 邢窑", note: "胎薄釉白，素以为绚" },
    { n: "天青", c: "#A2BEC4", era: "宋 · 汝窑", note: "雨过天青，蟹爪开片" },
    { n: "粉青", c: "#B7CCC0", era: "南宋 · 官窑", note: "粉厚如玉，金丝铁线" },
    { n: "月白", c: "#D9DCD3", era: "宋 · 影青", note: "胎薄如纸，釉青而白" },
    { n: "玫瑰紫", c: "#9C6E7E", era: "宋 · 钧窑", note: "乳浊紫斑，蚯蚓走纹" },
    { n: "霁蓝", c: "#3F628F", era: "清 · 景德镇", note: "釉色深沉，祭器肃穆" },
    { n: "郎红", c: "#A33A2B", era: "清 · 康熙郎窑", note: "红如宝石，垂而不流" },
  ];
  const axisY = 452;
  const x0 = 300, x1 = 1620;
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {eras.map((e, i) => {
          const x = x0 + ((x1 - x0) * i) / (eras.length - 1);
          const d = 8 + i * 7;
          const u = ease(f, d, d + 13);
          return (
            <g key={e.k} opacity={u} transform={`translate(${x} 0) scale(${0.9 + u * 0.1})`}>
              <rect x={-122} y={246} width={244} height={152} rx={12} fill={hexLerp(theme.primary, PAPER, 0.12 + (i % 3) * 0.13)} stroke={INK} strokeWidth={1.2} opacity={0.97} />
              <text x={0} y={298} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={44} fill={PAPER}>{e.k}</text>
              <text x={0} y={326} textAnchor="middle" fontFamily={FONT_KAI} fontSize={19} fill={PAPER} opacity={0.85}>{e.y}</text>
              <text x={0} y={360} textAnchor="middle" fontFamily={FONT_KAI} fontSize={22} fill={PAPER} opacity={0.95}>{e.kou}</text>
              <text x={0} y={386} textAnchor="middle" fontFamily={FONT_KAI} fontSize={16} fill={PAPER} opacity={0.75}>{e.n}</text>
            </g>
          );
        })}
        <line x1={x0 - 70} y1={axisY} x2={x1 + 70} y2={axisY} stroke={INK} strokeWidth={2.5} opacity={ease(f, 2, 12, 0, 0.75)} />
        {eras.map((e, i) => {
          const x = x0 + ((x1 - x0) * i) / (eras.length - 1);
          const u = ease(f, 16 + i * 5, 26 + i * 5);
          return <circle key={`n${e.k}`} cx={x} cy={axisY} r={11} fill={theme.primary} opacity={u} />;
        })}
        <text x={230} y={528} fontFamily={FONT_TITLE} fontSize={30} letterSpacing={10} fill={INK} opacity={0.9}>釉色谱</text>
        {glazes.map((g, i) => {
          const ry = 584 + i * 42;
          const d = 20 + i * 5;
          const u = ease(f, d, d + 12);
          return (
            <g key={g.n} opacity={u}>
              <line x1={230} y1={ry + 16} x2={1690} y2={ry + 16} stroke={INK} strokeWidth={0.8} opacity={0.12} />
              <circle cx={256} cy={ry - 9} r={15} fill={g.c} stroke={INK} strokeWidth={1.1} />
              <text x={292} y={ry} fontFamily={FONT_TITLE} fontSize={26} fill={INK}>{g.n}</text>
              <text x={500} y={ry} fontFamily={FONT_KAI} fontSize={20} fill={INK2} opacity={0.9}>{g.era}</text>
              <text x={760} y={ry} fontFamily={FONT_KAI} fontSize={20} fill={INK2} opacity={0.75}>{g.note}</text>
            </g>
          );
        })}
      </svg>
    </GraphicShell>
  );
};

/* ===== 青铜器专属变体（程序化生成，不依赖素材图） ===== */

/** 方螺旋（雷纹/回纹）路径：青铜地纹的基本单元 */
const spiralPath = (cx: number, cy: number, s: number, step: number, segs = 9): string => {
  const dirs = [[1, 0], [0, 1], [-1, 0], [0, -1]];
  let d = `M ${cx} ${cy}`;
  let x = cx, y = cy, len = s;
  for (let i = 0; i < segs; i++) {
    const [dx, dy] = dirs[i % 4];
    x += dx * len;
    y += dy * len;
    d += ` L ${x.toFixed(1)} ${y.toFixed(1)}`;
    len += step;
  }
  return d;
};

/** 饕餮纹（兽面纹）：左右对称 + 云雷地纹，全 SVG 参数化 */
const Taotie: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const u = ease(f, 6, 20);
  const cx = 960, cy = 470;
  // 雷纹地纹
  const lei: string[] = [];
  for (let gx = 240; gx <= 1700; gx += 72) {
    for (let gy = 250; gy <= 640; gy += 72) lei.push(spiralPath(gx, gy, 12, 7, 8));
  }
  // 单侧兽面（以中轴 cx 为基准，右侧由镜像生成）
  const half = (
    <g>
      {/* 卷云角 */}
      <path
        d={`M ${cx - 96} ${cy - 118} C ${cx - 210} ${cy - 190}, ${cx - 330} ${cy - 150}, ${cx - 330} ${cy - 60} C ${cx - 330} ${cy - 6}, ${cx - 282} ${cy - 16}, ${cx - 272} ${cy - 52} C ${cx - 264} ${cy - 84}, ${cx - 300} ${cy - 92}, ${cx - 302} ${cy - 62}`}
        fill="none" stroke={INK} strokeWidth={16} strokeLinecap="round" opacity={0.88}
      />
      {/* 眉 */}
      <path d={`M ${cx - 330} ${cy - 66} C ${cx - 300} ${cy - 104}, ${cx - 160} ${cy - 96}, ${cx - 118} ${cy - 52}`} fill="none" stroke={INK} strokeWidth={14} opacity={0.85} />
      {/* 巨目 */}
      <rect x={cx - 296} y={cy - 52} width={168} height={104} rx={26} fill={INK} opacity={0.9} />
      <rect x={cx - 268} y={cy - 30} width={112} height={60} rx={16} fill={hexLerp(theme.primary, PAPER, 0.55)} opacity={0.95} />
      {/* 鼻梁半侧 */}
      <path d={`M ${cx - 26} ${cy - 70} L ${cx - 26} ${cy + 96}`} stroke={INK} strokeWidth={22} opacity={0.9} />
      {/* 獠牙 */}
      <path d={`M ${cx - 150} ${cy + 84} C ${cx - 168} ${cy + 150}, ${cx - 214} ${cy + 168}, ${cx - 236} ${cy + 128} C ${cx - 246} ${cy + 106}, ${cx - 226} ${cy + 96}, ${cx - 214} ${cy + 112}`} fill="none" stroke={INK} strokeWidth={13} opacity={0.85} />
      {/* 身纹（条带雷纹） */}
      <g opacity={0.55}>
        {[0, 1, 2, 3, 4].map((i) => (
          <path key={i} d={spiralPath(cx - 300 + i * 58, cy + 190, 11, 6, 7)} fill="none" stroke={INK} strokeWidth={7} />
        ))}
      </g>
    </g>
  );
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        <g opacity={u}>
          <g opacity={0.22}>
            {lei.map((d, i) => (
              <path key={i} d={d} fill="none" stroke={INK} strokeWidth={5} />
            ))}
          </g>
          {half}
          <g transform={`translate(${cx * 2} 0) scale(-1 1)`}>{half}</g>
        </g>
        {/* 底部四种地纹小样 */}
        {[
          { n: "雷纹", k: "lei" },
          { n: "涡纹", k: "whorl" },
          { n: "弦纹", k: "line" },
          { n: "乳钉纹", k: "dot" },
        ].map((p, i) => {
          const x = 155 + i * 410;
          const d = 26 + i * 6;
          const u = ease(f, d, d + 12);
          return (
            <g key={p.k} opacity={u}>
              <rect x={x} y={700} width={380} height={132} rx={10} fill="none" stroke={INK} strokeWidth={1.1} opacity={0.6} />
              {p.k === "lei" &&
                [0, 1, 2].map((a) =>
                  [0, 1].map((b) => (
                    <path
                      key={`${a}${b}`}
                      d={spiralPath(x + 76 + a * 114, 736 + b * 62, 9, 5, 6)}
                      fill="none"
                      stroke={INK}
                      strokeWidth={4}
                      opacity={0.85}
                    />
                  ))
                )}
              {p.k === "whorl" &&
                [0, 1].map((a) => (
                  <g key={a} transform={`translate(${x + 120 + a * 140} 766)`}>
                    <circle r={38} fill="none" stroke={INK} strokeWidth={4} opacity={0.85} />
                    <circle r={24} fill="none" stroke={INK} strokeWidth={4} opacity={0.85} />
                    <circle r={11} fill={INK} opacity={0.85} />
                    <path d="M 38 0 A 38 38 0 0 1 0 38" fill="none" stroke={INK} strokeWidth={4} opacity={0.85} />
                  </g>
                ))}
              {p.k === "line" &&
                [0, 1, 2, 3].map((a) => (
                  <line key={a} x1={x + 26} y1={726 + a * 26} x2={x + 354} y2={726 + a * 26} stroke={INK} strokeWidth={5} opacity={0.8} />
                ))}
              {p.k === "dot" &&
                [0, 1, 2, 3].map((a) =>
                  [0, 1, 2].map((b) => (
                    <circle key={`${a}${b}`} cx={x + 60 + a * 86} cy={736 + b * 32} r={9} fill={INK} opacity={0.8} />
                  ))
                )}
              <text x={x + 190} y={866} textAnchor="middle" fontFamily={FONT_KAI} fontSize={20} fill={INK2} opacity={0.85}>
                {p.n}
              </text>
            </g>
          );
        })}
      </svg>
    </GraphicShell>
  );
};

/** 青铜器型谱：六类用途 × 器型 */
const Bronzeware: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const groups = [
    { k: "食器", list: ["鼎", "簋", "鬲"], note: "烹煮与盛黍稷" },
    { k: "酒器", list: ["爵", "觚", "尊"], note: "祭祀与宴飨" },
    { k: "水器", list: ["盘", "匜", "鉴"], note: "盥洗与盛水" },
    { k: "乐器", list: ["铙", "钟", "镈"], note: "钟鼓悬于庭" },
    { k: "兵器", list: ["戈", "矛", "剑"], note: "车战与守土" },
    { k: "杂器", list: ["镜", "带钩", "符"], note: "日用与符信" },
  ];
  const cw = 400, ch = 268, gap = 40;
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {groups.map((g, i) => {
          const col = i % 3, row = Math.floor(i / 3);
          const x = 110 + col * (cw + gap);
          const y = 262 + row * (ch + gap);
          const d = 8 + i * 7;
          const u = ease(f, d, d + 14);
          return (
            <g key={g.k} opacity={u} transform={`translate(${x} ${y}) scale(${0.96 + u * 0.04})`}>
              <rect x={0} y={0} width={cw} height={ch} rx={14} fill={hexLerp(theme.primary, PAPER, 0.1 + (i % 3) * 0.12)} stroke={INK} strokeWidth={1.3} />
              <text x={28} y={62} fontFamily={FONT_TITLE} fontSize={40} fill={PAPER}>{g.k}</text>
              <line x1={28} y1={86} x2={cw - 28} y2={86} stroke={PAPER} strokeWidth={1.4} opacity={0.45} />
              {g.list.map((n, k) => (
                <g key={n}>
                  <circle cx={62 + k * 108} cy={142} r={32} fill={hexLerp(theme.primary, PAPER, 0.3 + (k % 2) * 0.14)} stroke={INK} strokeWidth={1.1} />
                  <text x={62 + k * 108} y={153} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={32} fill={PAPER}>{n}</text>
                </g>
              ))}
              <text x={28} y={228} fontFamily={FONT_KAI} fontSize={21} fill={PAPER} opacity={0.85}>{g.note}</text>
            </g>
          );
        })}
      </svg>
    </GraphicShell>
  );
};

/* ===== 玉器专属变体（程序化生成，不依赖素材图） ===== */

/** 玉质样本墙：六种玉料，底色 + 棉絮/沁斑/冰裂等程序化纹理 */
const Jade: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const samples = [
    { k: "白玉", n: "和田 · 脂润无瑕", kind: "cotton", base: "#E9E6DC", accent: "#C9C4B4" },
    { k: "青玉", n: "岫岩 · 沉稳如苔", kind: "cotton", base: "#A9BCAE", accent: "#8AA192" },
    { k: "糖玉", n: "糖皮 · 秋色", kind: "cotton", base: "#CBA472", accent: "#B08B58" },
    { k: "墨玉", n: "漆黑 · 聚光", kind: "cotton", base: "#4C4B47", accent: "#6B6A63" },
    { k: "受沁", n: "土沁 · 斑色入骨", kind: "qin", base: "#B9C0A8", accent: "#8A6B45" },
    { k: "冰裂", n: "裂片 · 灯下见纹", kind: "crack", base: "#DCD8CA", accent: "#9C9484" },
  ];
  const colW = 453;
  const gw = colW - 24, gh = 176;
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {samples.map((s, i) => {
          const col = i % 3, row = Math.floor(i / 3);
          const x = 250 + col * (colW + 30);
          const y = row === 0 ? 272 : 566;
          const d = 10 + i * 7;
          const u = ease(f, d, d + 14);
          const tex = (() => {
            if (s.kind === "crack") {
              return crackEdges(811 + i * 37, gw, gh, 90, 3).map((d, k) => (
                <path key={k} d={d} stroke={s.accent} strokeWidth={1} fill="none" opacity={0.5} />
              ));
            }
            if (s.kind === "qin") {
              return [0, 1, 2, 3, 4, 5].map((k) => (
                <path
                  key={k}
                  d={blobPath(911 + k * 31 + i * 37, 12, 0.45, 1)}
                  transform={`translate(${(gw * (0.16 + (k % 3) * 0.32)).toFixed(0)} ${(gh * (0.26 + (k % 2) * 0.42)).toFixed(0)}) scale(${(20 + (k % 3) * 13).toFixed(0)})`}
                  fill={s.accent}
                  opacity={0.32}
                />
              ));
            }
            return [0, 1, 2, 3, 4, 5, 6, 7].map((k) => (
              <path
                key={k}
                d={blobPath(1011 + k * 23 + i * 37, 10, 0.4, 1)}
                transform={`translate(${(gw * (0.14 + (k % 4) * 0.24)).toFixed(0)} ${(gh * (0.24 + (k % 3) * 0.28)).toFixed(0)}) scale(${(14 + (k % 3) * 9).toFixed(0)})`}
                fill={s.accent}
                opacity={0.28}
              />
            ));
          })();
          return (
            <g key={s.k} opacity={u} transform={`translate(${x} ${y}) scale(${0.94 + u * 0.06})`}>
              <defs>
                <clipPath id={`jclip${i}`}>
                  <rect x={0} y={0} width={gw} height={gh} rx={10} />
                </clipPath>
              </defs>
              <rect x={0} y={0} width={gw} height={gh} rx={10} fill={s.base} stroke={INK} strokeWidth={1.2} />
              <g clipPath={`url(#jclip${i})`}>{tex}</g>
              <text x={0} y={gh + 44} fontFamily={FONT_TITLE} fontSize={27} fill={INK}>{s.k}</text>
              <text x={0} y={gh + 74} fontFamily={FONT_KAI} fontSize={17} fill={INK2} opacity={0.8}>{s.n}</text>
            </g>
          );
        })}
      </svg>
    </GraphicShell>
  );
};

/** 玉器形制谱：五组用途横带 */
const Jadeware: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const groups = [
    { k: "礼制", list: ["璧", "琮", "圭", "璜", "琥"], note: "六瑞礼天地宗庙" },
    { k: "佩饰", list: ["玦", "环", "珮", "觿", "勒"], note: "随身可佩可摘" },
    { k: "陈设", list: ["山子", "插屏", "花插", "香熏"], note: "文人案头清供" },
    { k: "把玩", list: ["把件", "扳指", "印章", "花牌"], note: "掌中把玩摩挲" },
    { k: "日用", list: ["杯", "碗", "盖碗", "壶"], note: "茗碗酒器皆用玉" },
  ];
  const bandH = 108, gap = 18, x0 = 366, x1 = 1700;
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {groups.map((g, i) => {
          const y = 252 + i * (bandH + gap);
          const d = 8 + i * 8;
          const u = ease(f, d, d + 13);
          return (
            <g key={g.k} opacity={u}>
              <rect x={150} y={y} width={1720} height={bandH} rx={12} fill={hexLerp(theme.primary, PAPER, 0.1 + (i % 3) * 0.1)} stroke={INK} strokeWidth={1.2} />
              <text x={196} y={y + 72} fontFamily={FONT_TITLE} fontSize={40} fill={PAPER}>{g.k}</text>
              {g.list.map((n, k) => (
                <g key={n}>
                  <circle cx={x0 + k * 262} cy={y + 40} r={30} fill={hexLerp(theme.primary, PAPER, 0.3 + (k % 2) * 0.12)} stroke={INK} strokeWidth={1.1} />
                  <text x={x0 + k * 262} y={y + 51} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={30} fill={PAPER}>{n}</text>
                </g>
              ))}
              <text x={x1 - 12} y={y + 70} textAnchor="end" fontFamily={FONT_KAI} fontSize={20} fill={PAPER} opacity={0.85}>{g.note}</text>
            </g>
          );
        })}
      </svg>
    </GraphicShell>
  );
};

/* ===== 山水画专属变体（程序化生成，不依赖素材图） ===== */

/** 山脊采样点：圆缓峰形 + 复合波调制，峰谷自然不重复 */
const ridgePoints = (seed: number, x0: number, x1: number, baseY: number, peak: number, n: number): [number, number][] => {
  const rnd = mulberry32(seed);
  const ph = [rnd() * 6.28, rnd() * 6.28, rnd() * 6.28];
  const pts: [number, number][] = [];
  for (let i = 0; i <= n; i++) {
    const t = i / n;
    const x = x0 + (x1 - x0) * t;
    const wave =
      Math.sin(t * 7.3 + ph[0]) * 0.55 + Math.sin(t * 17.1 + ph[1]) * 0.28 + Math.sin(t * 31.7 + ph[2]) * 0.17;
    const h = peak * (0.34 + 0.66 * Math.abs(wave));
    pts.push([x, baseY - h]);
  }
  return pts;
};

/** 山脊线：谷线下垂的闭合路径；远山淡、近山浓 */
const ridgePath = (seed: number, x0: number, x1: number, baseY: number, peak: number, n: number): string => {
  const pts = ridgePoints(seed, x0, x1, baseY, peak, n);
  let d = `M ${pts[0][0].toFixed(1)} ${pts[0][1].toFixed(1)}`;
  for (let i = 1; i < pts.length; i++) {
    const p0 = pts[i - 1];
    const p1 = pts[i];
    const cx = (p0[0] + p1[0]) / 2;
    const cy = (p0[1] + p1[1]) / 2 - peak * 0.04; // 控制点略上提：脊线圆中有势
    d += ` Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${p1[0].toFixed(1)} ${p1[1].toFixed(1)}`;
  }
  return `${d} L ${x1.toFixed(1)} 960 L ${x0.toFixed(1)} 960 Z`;
};

/** 千山万壑：五重水墨山峦 + 层间云气 + 近景苔点，全部参数化生成 */
const Inkmountains: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  // 远山多而缓、近山少而高：峰数递增、峰高递增
  const LAYERS = [
    { baseY: 420, peak: 130, n: 6 },
    { baseY: 530, peak: 170, n: 8 },
    { baseY: 645, peak: 210, n: 10 },
    { baseY: 765, peak: 250, n: 12 },
    { baseY: 885, peak: 290, n: 14 },
  ];
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        <defs>
          {/* 云气：上下透明的软带，避免出现硬边白块 */}
          <linearGradient id="mistg" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={PAPER} stopOpacity={0} />
            <stop offset="46%" stopColor={PAPER} stopOpacity={0.92} />
            <stop offset="100%" stopColor={PAPER} stopOpacity={0} />
          </linearGradient>
          {/* 底部渐隐：山体溶进纸面，避免出现生硬的矩形下沿，也保证不压字幕区 y≥926 */}
          <linearGradient id="fadeb" gradientUnits="userSpaceOnUse" x1="0" y1="820" x2="0" y2="948">
            <stop offset="0%" stopColor="#ffffff" stopOpacity={1} />
            <stop offset="100%" stopColor="#ffffff" stopOpacity={0} />
          </linearGradient>
          <mask id="fadeMask" maskUnits="userSpaceOnUse" x="0" y="0" width="1920" height="1080">
            <rect x="0" y="0" width="1920" height="1080" fill="url(#fadeb)" />
          </mask>
        </defs>
        <g mask="url(#fadeMask)">
        {LAYERS.map((L, i) => {
          const seed = 3300 + i * 71;
          const ink = hexLerp(INK, theme.primary, 0.04 + i * 0.14);
          const u = ease(f, 4 + i * 5, 16 + i * 5);
          return (
            <g key={i} opacity={u}>
              {/* 山体：半透明墨色层层叠压，远淡近浓 */}
              <path d={ridgePath(seed, 30, 1890, L.baseY, L.peak, L.n)} fill={ink} fillOpacity={0.12 + i * 0.05} />
              {/* 脊线：主脊 + 两道平行副脊（积墨的层峦感） */}
              {[0, 0.22, 0.44].map((k, j) => (
                <path
                  key={j}
                  d={ridgePath(seed + j * 17, 30, 1890, L.baseY + L.peak * k, L.peak * (1 - k * 0.5), L.n)}
                  fill="none"
                  stroke={ink}
                  strokeWidth={(2.6 - j * 0.6) + i * 0.3}
                  strokeLinejoin="round"
                  strokeOpacity={(0.62 - j * 0.18) * (0.55 + i * 0.1)}
                />
              ))}
              {/* 层间云气：压在本层脊线之下，把远近拉开 */}
              {i < LAYERS.length - 1 ? (
                <rect
                  x={0}
                  y={L.baseY - L.peak * 0.62}
                  width={1920}
                  height={Math.round(L.peak * 0.8)}
                  fill="url(#mistg)"
                  opacity={ease(f, 10 + i * 4, 26 + i * 4, 0, 1)}
                />
              ) : null}
            </g>
          );
        })}
        {/* 近景苔点 */}
        <g opacity={ease(f, 30, 44, 0, 0.9)} fill={INK}>
          {Array.from({ length: 42 }).map((_, k) => {
            const rnd = mulberry32(9900 + k);
            const x = 140 + rnd() * 1640;
            const y = 858 + rnd() * 40;
            const r = 2.4 + rnd() * 4.2;
            return <circle key={k} cx={x.toFixed(0)} cy={y.toFixed(0)} r={r.toFixed(1)} opacity={0.5 + rnd() * 0.4} />;
          })}
        </g>
        {/* 沿最前一重山脊点苔 */}
        <g opacity={ease(f, 26, 40, 0, 0.85)} fill={INK}>
          {ridgePoints(3300 + 4 * 71, 30, 1890, LAYERS[4].baseY, LAYERS[4].peak, LAYERS[4].n).map((p, k) => {
            const rnd = mulberry32(7700 + k * 17);
            return (
              <circle
                key={k}
                cx={(p[0] + (rnd() - 0.5) * 26).toFixed(0)}
                cy={(p[1] + 6 + rnd() * 12).toFixed(0)}
                r={(1.8 + rnd() * 2.6).toFixed(1)}
                opacity={(0.45 + rnd() * 0.4).toFixed(2)}
              />
            );
          })}
        </g>
        </g>
      </svg>
    </GraphicShell>
  );
};

/** 皴法谱：六种皴法的笔触样本，全部程序化生成 */
const Cunfa: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const kinds = [
    { n: "披麻皴", who: "董源 · 江南平远", k: "pima" },
    { n: "斧劈皴", who: "李唐 · 雨後山明", k: "fupi" },
    { n: "雨点皴", who: "米芾 · 米氏雲山", k: "yudian" },
    { n: "折带皴", who: "李成 · 寒林平野", k: "zhedai" },
    { n: "卷云皴", who: "赵孟頫 · 圆润松秀", k: "juanyun" },
    { n: "解索皴", who: "李成 · 苍劲老硬", k: "jiesuo" },
  ];
  const colW = 453, gw = colW - 24, gh = 150;
  const strokes = (kind: string, seed: number) => {
    const rnd = mulberry32(seed);
    const out: { d: string; w: number }[] = [];
    if (kind === "pima") {
      for (let i = 0; i < 26; i++) {
        const x = 10 + rnd() * (gw - 20);
        const y = 8 + rnd() * (gh - 30);
        const len = 34 + rnd() * 60;
        out.push({ d: `M ${x.toFixed(1)} ${y.toFixed(1)} q ${(len / 2).toFixed(1)} ${(rnd() * 10 - 5).toFixed(1)} ${len.toFixed(1)} ${(rnd() * 12 - 6).toFixed(1)}`, w: 1.4 });
      }
    } else if (kind === "fupi") {
      for (let i = 0; i < 30; i++) {
        const x = 10 + rnd() * (gw - 20);
        const y = 8 + rnd() * (gh - 20);
        const len = 14 + rnd() * 22;
        out.push({ d: `M ${x.toFixed(1)} ${y.toFixed(1)} l ${(len * 0.7).toFixed(1)} ${len.toFixed(1)}`, w: 2.6 });
      }
    } else if (kind === "yudian") {
      for (let i = 0; i < 90; i++) {
        const x = 8 + rnd() * (gw - 16);
        const y = 8 + rnd() * (gh - 16);
        out.push({ d: `M ${x.toFixed(1)} ${y.toFixed(1)} l ${(3 + rnd() * 5).toFixed(1)} 0`, w: 2.2 });
      }
    } else if (kind === "zhedai") {
      for (let i = 0; i < 16; i++) {
        const x = 8 + rnd() * (gw - 40);
        const y = 8 + rnd() * (gh - 40);
        const w = 26 + rnd() * 46;
        out.push({ d: `M ${x.toFixed(1)} ${y.toFixed(1)} l ${w.toFixed(1)} 0 l 0 ${(18 + rnd() * 26).toFixed(1)}`, w: 2.4 });
      }
    } else if (kind === "juanyun") {
      for (let i = 0; i < 14; i++) {
        const x = 16 + rnd() * (gw - 40);
        const y = 16 + rnd() * (gh - 40);
        const r = 10 + rnd() * 16;
        out.push({
          d: `M ${x.toFixed(1)} ${y.toFixed(1)} c ${r.toFixed(1)} ${(-r).toFixed(1)}, ${(r * 1.6).toFixed(1)} ${(r * 0.6).toFixed(1)}, 0 ${r.toFixed(1)}`,
          w: 2.2,
        });
      }
    } else {
      for (let i = 0; i < 20; i++) {
        const x = 10 + rnd() * (gw - 24);
        const y = 10 + rnd() * (gh - 24);
        const l1 = 20 + rnd() * 34;
        const l2 = 20 + rnd() * 40;
        out.push({
          d: `M ${x.toFixed(1)} ${y.toFixed(1)} q ${l1.toFixed(1)} ${(rnd() * 26 - 13).toFixed(1)} ${l1.toFixed(1)} ${(rnd() * 30 - 10).toFixed(1)} q ${l2.toFixed(1)} ${(rnd() * 30 - 12).toFixed(1)} ${(-l1).toFixed(1)} ${(rnd() * 26 - 8).toFixed(1)}`,
          w: 1.5,
        });
      }
    }
    return out;
  };
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {kinds.map((s, i) => {
          const col = i % 3, row = Math.floor(i / 3);
          const x = 250 + col * (colW + 30);
          const y = row === 0 ? 262 : 546;
          const d = 10 + i * 7;
          const u = ease(f, d, d + 14);
          return (
            <g key={s.k} opacity={u} transform={`translate(${x} ${y})`}>
              <rect x={0} y={0} width={gw} height={gh} rx={10} fill={hexLerp(PAPER, theme.primary, 0.1)} stroke={INK} strokeWidth={1.1} />
              <g transform="translate(12 10)">
                {strokes(s.k, 4200 + i * 131).map((st, k) => (
                  <path key={k} d={st.d} fill="none" stroke={INK} strokeWidth={st.w} strokeLinecap="round" opacity={0.55 + (k % 3) * 0.15} />
                ))}
              </g>
              <text x={0} y={gh + 42} fontFamily={FONT_TITLE} fontSize={26} fill={INK}>{s.n}</text>
              <text x={0} y={gh + 70} fontFamily={FONT_KAI} fontSize={17} fill={INK2} opacity={0.8}>{s.who}</text>
            </g>
          );
        })}
      </svg>
    </GraphicShell>
  );
};

/* ===== 二十四节气专属变体（程序化生成，不依赖素材图） ===== */

/** 节气数据：名称 + 太阳黄经（度）+ 季（0春 1夏 2秋 3冬）
 *  黄经口径：以春分为 0°（黄道坐标系标准），每 15° 一个节气。
 *  立春 315° / 春分 0° / 立夏 45° / 夏至 90° / 立秋 135° / 秋分 180° / 立冬 225° / 冬至 270° */
const JIEQI_24: { n: string; deg: number; season: 0 | 1 | 2 | 3; major?: boolean }[] = [
  { n: "立春", deg: 315, season: 0, major: true },
  { n: "雨水", deg: 330, season: 0 },
  { n: "惊蛰", deg: 345, season: 0 },
  { n: "春分", deg: 0, season: 0, major: true },
  { n: "清明", deg: 15, season: 0 },
  { n: "谷雨", deg: 30, season: 0 },
  { n: "立夏", deg: 45, season: 1, major: true },
  { n: "小满", deg: 60, season: 1 },
  { n: "芒种", deg: 75, season: 1 },
  { n: "夏至", deg: 90, season: 1, major: true },
  { n: "小暑", deg: 105, season: 1 },
  { n: "大暑", deg: 120, season: 1 },
  { n: "立秋", deg: 135, season: 2, major: true },
  { n: "处暑", deg: 150, season: 2 },
  { n: "白露", deg: 165, season: 2 },
  { n: "秋分", deg: 180, season: 2, major: true },
  { n: "寒露", deg: 195, season: 2 },
  { n: "霜降", deg: 210, season: 2 },
  { n: "立冬", deg: 225, season: 3, major: true },
  { n: "小雪", deg: 240, season: 3 },
  { n: "大雪", deg: 255, season: 3 },
  { n: "冬至", deg: 270, season: 3, major: true },
  { n: "小寒", deg: 285, season: 3 },
  { n: "大寒", deg: 300, season: 3 },
];

/** 按黄经排序（0° 起顺时针）——用于黄经盘 */
const JIEQI_SORTED = [...JIEQI_24].sort((a, b) => a.deg - b.deg);

/** 按「立春开头」排序——用于七十二候网格。
 *  ★ 必须以立春（315°）为起点：按黄经从 0°（春分）起排会让「春」这个季节
 *    横跨数组首尾（立春在尾部、春分在头部），四季分组括号就退化成「整行一条」，
 *    其余三季的括号也全部错位。 */
const JIEQI_ORDERED = [...JIEQI_24].sort(
  (a, b) => ((a.deg - 315 + 360) % 360) - ((b.deg - 315 + 360) % 360)
);

/** 四季配色：只用主题色↔纸色的粉彩阶，保持单一色相（style-spec §4） */
const seasonTint = (primary: string, season: number) =>
  hexLerp(primary, PAPER, [0.55, 0.3, 0.4, 0.7][season] ?? 0.5);

/** 二十四节气黄经盘：外圈 24 格黄经刻度 + 季节分区 + 八个主气标记 */
const Jieqi: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const cx = 960, cy = 548;
  const R_OUT = 282, R_IN = 202, R_LABEL = 308;
  const SEASON_NAME = ["春", "夏", "秋", "冬"];
  /** 角度 → 屏幕点（θ 自正上方起顺时针） */
  const pt = (r: number, th: number): [number, number] => {
    const rad = (th * Math.PI) / 180;
    return [cx + r * Math.sin(rad), cy - r * Math.cos(rad)];
  };
  /** 环扇形路径 */
  const sector = (r0: number, r1: number, a0: number, a1: number) => {
    const [x0, y0] = pt(r0, a0);
    const [x1, y1] = pt(r1, a0);
    const [x2, y2] = pt(r1, a1);
    const [x3, y3] = pt(r0, a1);
    const big = a1 - a0 > 180 ? 1 : 0;
    return `M ${x0.toFixed(1)} ${y0.toFixed(1)} L ${x1.toFixed(1)} ${y1.toFixed(1)} A ${r1} ${r1} 0 ${big} 1 ${x2.toFixed(1)} ${y2.toFixed(1)} L ${x3.toFixed(1)} ${y3.toFixed(1)} A ${r0} ${r0} 0 ${big} 0 ${x0.toFixed(1)} ${y0.toFixed(1)} Z`;
  };
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {/* 24 格黄经扇区：每格 15°，季内交替深浅 */}
        {JIEQI_SORTED.map((j, i) => {
          const a0 = j.deg - 7.5, a1 = j.deg + 7.5;
          const d = 6 + i * 2.2;
          const u = ease(f, d, d + 12);
          const base = seasonTint(theme.primary, j.season);
          const fill = j.major ? base : hexLerp(base, PAPER, i % 2 ? 0.22 : 0);
          return (
            <path
              key={`s${j.n}${j.deg}`}
              d={sector(R_IN, R_OUT, a0, a1)}
              fill={fill}
              stroke={INK}
              strokeWidth={0.9}
              opacity={0.35 + u * 0.65}
            />
          );
        })}
        {/* 四季分界弧 */}
        {[315, 45, 135, 225].map((d, i) => {
          const u = ease(f, 60 + i * 6, 76 + i * 6);
          const [x, y] = pt((R_IN + R_OUT) / 2, d);
          return <circle key={d} cx={x} cy={y} r={7} fill={PAPER} stroke={INK} strokeWidth={1.4} opacity={u} />;
        })}
        {/* 八个主气：黄经度数 + 实心标记（标记放在环内，避免与外圈节气名相撞） */}
        {JIEQI_SORTED.filter((j) => j.major).map((j, i) => {
          const d = 24 + i * 5;
          const u = ease(f, d, d + 14);
          const [mx, my] = pt(R_IN + 16, j.deg);
          const [dx, dy] = pt(R_IN - 22, j.deg);
          // 与外圈节气名同一个翻转规则：左下半圈的度数不能是倒着的（180° 会渲染成「。081」）
          const drot = j.deg > 90 && j.deg < 270 ? j.deg - 180 : j.deg;
          return (
            <g key={`m${j.n}`} opacity={u}>
              <circle cx={mx} cy={my} r={8} fill={theme.primary} stroke={INK} strokeWidth={1.2} />
              <text
                x={dx}
                y={dy}
                textAnchor="middle"
                dominantBaseline="middle"
                fontFamily={FONT_KAI}
                fontSize={17}
                fill={INK2}
                opacity={0.9}
                transform={`rotate(${drot} ${dx} ${dy})`}
              >
                {j.deg}°
              </text>
            </g>
          );
        })}
        {/* 24 节气名（径向排布，最外半径 ≤330）
         *  ★ 左下半圈要把旋转角翻 180°，否则那几个名字是**倒着的**（秋分/寒露/霜降…）。
         *    判据：角度落在 (90°,270°) 就用 deg-180，保证所有字都正着读。 */}
        {JIEQI_SORTED.map((j, i) => {
          const d = 16 + i * 3;
          const u = ease(f, d, d + 12);
          const [lx, ly] = pt(R_LABEL, j.deg);
          const rot = j.deg > 90 && j.deg < 270 ? j.deg - 180 : j.deg;
          return (
            <text
              key={`l${j.n}${j.deg}`}
              x={lx}
              y={ly}
              textAnchor="middle"
              dominantBaseline="middle"
              fontFamily={j.major ? FONT_TITLE : FONT_KAI}
              fontSize={j.major ? 23 : 20}
              fill={j.major ? INK : INK2}
              opacity={j.major ? 0.95 : 0.75}
              transform={`translate(${lx.toFixed(1)} ${ly.toFixed(1)}) rotate(${rot}) translate(${-lx.toFixed(1)} ${-ly.toFixed(1)})`}
              style={{ opacity: u }}
            >
              {j.n}
            </text>
          );
        })}
        {/* 中心：太阳与黄经
         *  ★ 内圈白纸盘半径要**小于**度数标注的半径（R_IN-22），
         *    否则白盘会把内圈的数字（0°/90°/…）整块盖住——先画也救不了，
         *    因为白盘本身就在数字的位置上。 */}
        {(() => {
          const u = ease(f, 2, 18);
          return (
            <g opacity={u}>
              <circle cx={cx} cy={cy} r={R_IN - 44} fill={PAPER} stroke={INK} strokeWidth={1.6} />
              <circle cx={cx} cy={cy} r={58} fill={hexLerp(theme.primary, PAPER, 0.2)} stroke={INK} strokeWidth={1.2} />
              <circle cx={cx} cy={cy} r={44} fill={hexLerp(theme.primary, PAPER, 0.55)} />
              <text x={cx} y={cy + 11} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={32} fill={PAPER}>黄经</text>
              <text x={cx} y={cy + 92} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={26} fill={INK}>二十四节气</text>
              <text x={cx} y={cy + 122} textAnchor="middle" fontFamily={FONT_KAI} fontSize={16} fill={INK2} opacity={0.85}>太阳周年行三百六十度</text>
            </g>
          );
        })()}
        {/* 四季标注（四角） */}
        {([
          { s: 0, th: 45, x: 300, y: 300 },
          { s: 1, th: 135, x: 1620, y: 300 },
          { s: 2, th: 225, x: 300, y: 830 },
          { s: 3, th: 315, x: 1620, y: 830 },
        ]).map((q, i) => {
          const u = ease(f, 70 + i * 5, 86 + i * 5);
          return (
            <g key={q.s} opacity={u}>
              <rect x={q.x - 54} y={q.y - 40} width={108} height={78} rx={10}
                fill={seasonTint(theme.primary, q.s)} stroke={INK} strokeWidth={1.1} />
              <text x={q.x} y={q.y - 2} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={40} fill={INK}>{SEASON_NAME[q.s]}</text>
              <text x={q.x} y={q.y + 26} textAnchor="middle" fontFamily={FONT_KAI} fontSize={16} fill={INK2} opacity={0.85}>六个节气</text>
            </g>
          );
        })}
      </svg>
    </GraphicShell>
  );
};

/** 七十二候：24 气 × 三候 = 72 候网格 */
const Qihou: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const cols = JIEQI_ORDERED;            // 24 列（立春开头，四季各自连续）
  const x0 = 268, x1 = 1652;
  const colW = (x1 - x0) / cols.length;  // ≈57.7
  const nameY = 286;
  const rowY = [310, 362, 414];
  const cellH = 44;
  const SEASON_NAME = ["春", "夏", "秋", "冬"];
  // 立春三候（《逸周书·时训解》）：东风解冻 / 蛰虫始振 / 鱼陟负冰
  const lichun = [
    { n: "东风解冻", d: "东风来，土脉始通" },
    { n: "蛰虫始振", d: "蛰虫苏动，振于土中" },
    { n: "鱼陟负冰", d: "鱼上近冰，陟负于冰" },
  ];
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {/* 列头：24 节气名 */}
        {cols.map((j, i) => {
          const u = ease(f, 4 + i * 1.6, 18 + i * 1.6);
          const cx2 = x0 + colW * (i + 0.5);
          return (
            <text key={`h${j.n}${j.deg}`} x={cx2} y={nameY} textAnchor="middle"
              fontFamily={j.major ? FONT_TITLE : FONT_KAI} fontSize={j.major ? 19 : 16}
              fill={j.major ? INK : INK2} opacity={u}>
              {j.n}
            </text>
          );
        })}
        {/* 72 候格子：每列三格 */}
        {cols.map((j, i) => {
          const cx2 = x0 + colW * (i + 0.5);
          return [0, 1, 2].map((r) => {
            const u = ease(f, 10 + i * 1.6 + r * 2, 24 + i * 1.6 + r * 2);
            const fill = j.major ? seasonTint(theme.primary, j.season) : hexLerp(seasonTint(theme.primary, j.season), PAPER, 0.3);
            return (
              <rect key={`c${i}-${r}`} x={cx2 - colW / 2 + 3} y={rowY[r]} width={colW - 6} height={cellH - 6}
                rx={5} fill={fill} stroke={INK} strokeWidth={0.7} opacity={0.3 + u * 0.7} />
            );
          });
        })}
        {/* 四季分组括号与标签 */}
        {[0, 1, 2, 3].map((s) => {
          const inS = cols.filter((j) => j.season === s);
          const first = cols.indexOf(inS[0]), last = cols.indexOf(inS[inS.length - 1]);
          const xa = x0 + colW * first, xb = x0 + colW * (last + 1);
          const u = ease(f, 70 + s * 5, 86 + s * 5);
          return (
            <g key={s} opacity={u}>
              <line x1={xa} y1={474} x2={xb} y2={474} stroke={INK} strokeWidth={1.6} />
              <rect x={(xa + xb) / 2 - 34} y={480} width={68} height={30} rx={6}
                fill={seasonTint(theme.primary, s)} stroke={INK} strokeWidth={1} />
              <text x={(xa + xb) / 2} y={502} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={22} fill={INK}>{SEASON_NAME[s]}</text>
            </g>
          );
        })}
        {/* 立春三候详解
         *  ★ 底色用**淡**粉彩阶（0.30），不是 0.10 —— 0.10 太深，深底 + 深字（INK）
         *    几乎看不清；引文/说明文字一律用 INK/INK2 配淡底。 */}
        {(() => {
          const u = ease(f, 84, 104);
          const bx = 480, bw = 960;
          return (
            <g opacity={u}>
              <rect x={bx} y={556} width={bw} height={272} rx={14}
                fill={hexLerp(theme.primary, PAPER, 0.3)} stroke={INK} strokeWidth={1.3} />
              <text x={bx + 36} y={602} fontFamily={FONT_TITLE} fontSize={32} fill={INK}>立春 · 三候</text>
              <text x={bx + 36} y={634} fontFamily={FONT_KAI} fontSize={18} fill={INK2} opacity={0.85}>一候五日 · 三候合成一个节气</text>
              {lichun.map((h, i) => {
                const hy = 682 + i * 42;
                return (
                  <g key={h.n}>
                    <circle cx={bx + 48} cy={hy - 8} r={7} fill={theme.primary} />
                    <text x={bx + 72} y={hy} fontFamily={FONT_TITLE} fontSize={24} fill={INK}>{h.n}</text>
                    <text x={bx + 250} y={hy} fontFamily={FONT_KAI} fontSize={18} fill={INK2} opacity={0.8}>{h.d}</text>
                  </g>
                );
              })}
              <text x={bx + 36} y={810} fontFamily={FONT_KAI} fontSize={17} fill={INK2} opacity={0.75}>《逸周书·时训解》</text>
            </g>
          );
        })()}
        <text x={960} y={878} textAnchor="middle" fontFamily={FONT_KAI} fontSize={22} fill={INK} opacity={0.9}>
          一年七十二候 · 节气管天，候管物
        </text>
      </svg>
    </GraphicShell>
  );
};

/** 圭表日影年变：正午影长随太阳黄经的曲线（影长 ∝ tan(φ−δ)） */
const Solar: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const LAT = 35 * Math.PI / 180;          // 取北纬三十五度（中原一带）
  const DECL = 23.44 * Math.PI / 180;      // 黄赤交角
  const X0 = 330, X1 = 1630, Y_BASE = 700, Y_TOP = 336;
  const dayToDeg = (day: number) => (day - 80) * (360 / 365);   // 春分≈第 80 天，黄经 0°
  /** 第 n 天的正午影长（相对值） */
  const shadowAt = (day: number) => {
    const decl = DECL * Math.sin((dayToDeg(day) * Math.PI) / 180);
    const t = Math.tan(LAT - decl);
    return Math.max(0.12, t);
  };
  const smax = shadowAt(353.75);   // 冬至：影最长
  const smin = shadowAt(171.25);   // 夏至：影最短
  const norm = (v: number) => (v - smin) / (smax - smin);
  const px = (day: number) => X0 + ((X1 - X0) * (day - 1)) / 364;
  const py = (v: number) => Y_BASE - norm(v) * (Y_BASE - Y_TOP);
  const curve: string[] = [];
  for (let d = 1; d <= 365; d++) {
    const x = px(d), y = py(shadowAt(d));
    curve.push(`${d === 1 ? "M" : "L"} ${x.toFixed(1)} ${y.toFixed(1)}`);
  }
  // 八个主气及其约略日序（黄经→日序：春分≈第 80 天；超过一年要回绕）
  const MAJORS = [
    { n: "立春", deg: 315 }, { n: "春分", deg: 0 }, { n: "立夏", deg: 45 }, { n: "夏至", deg: 90 },
    { n: "立秋", deg: 135 }, { n: "秋分", deg: 180 }, { n: "立冬", deg: 225 }, { n: "冬至", deg: 270 },
  ].map((m) => {
    // ★ 不能对 deg>180 直接减 360：那样算出来的冬至日序是**负数**，
    //   点会跑到坐标轴外面（实测「冬至」被画到了左边界之外，还顶掉了「立春」）。
    let day = 80 + m.deg * (365 / 360);
    if (day > 365) day -= 365;
    return { ...m, day };
  });
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {/* 坐标轴 */}
        <line x1={X0} y1={Y_BASE} x2={X1} y2={Y_BASE} stroke={INK} strokeWidth={2} opacity={0.75} />
        <line x1={X0} y1={Y_TOP - 20} x2={X0} y2={Y_BASE} stroke={INK} strokeWidth={2} opacity={0.75} />
        <text x={X0 - 18} y={Y_TOP - 24} textAnchor="end" fontFamily={FONT_KAI} fontSize={18} fill={INK2} opacity={0.8}>长</text>
        <text x={X0 - 18} y={Y_BASE + 6} textAnchor="end" fontFamily={FONT_KAI} fontSize={18} fill={INK2} opacity={0.8}>短</text>
        {/* 月份刻度 */}
        {["一月", "三月", "五月", "七月", "九月", "十一月"].map((m, i) => {
          const day = [1, 61, 121, 182, 244, 305][i];
          const u = ease(f, 8 + i * 3, 20 + i * 3);
          return (
            <g key={m} opacity={u}>
              <line x1={px(day)} y1={Y_BASE} x2={px(day)} y2={Y_BASE + 9} stroke={INK} strokeWidth={1.4} />
              <text x={px(day)} y={Y_BASE + 34} textAnchor="middle" fontFamily={FONT_KAI} fontSize={17} fill={INK2} opacity={0.85}>{m}</text>
            </g>
          );
        })}
        {/* 八个主气参考线 */}
        {MAJORS.map((m, i) => {
          const u = ease(f, 16 + i * 5, 32 + i * 5);
          const x = px(m.day), y = py(shadowAt(m.day));
          return (
            <g key={m.n} opacity={u}>
              <line x1={x} y1={Y_TOP - 26} x2={x} y2={Y_BASE} stroke={INK} strokeWidth={1} strokeDasharray="5 6" opacity={0.45} />
              <circle cx={x} cy={y} r={9} fill={theme.primary} stroke={INK} strokeWidth={1.3} />
              <text x={x} y={Y_TOP - 34} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={21} fill={INK}>{m.n}</text>
            </g>
          );
        })}
        {/* 影长曲线 */}
        <path d={curve.join(" ")} fill="none" stroke={theme.primary} strokeWidth={4}
          strokeLinecap="round" opacity={ease(f, 6, 40)} />
        {/* 曲线下淡墨填充 */}
        <path d={`${curve.join(" ")} L ${X1} ${Y_BASE} L ${X0} ${Y_BASE} Z`}
          fill={hexLerp(theme.primary, PAPER, 0.82)} opacity={ease(f, 18, 46)} />
        {/* 圭表演示：杆与影 */}
        {(() => {
          const u = ease(f, 46, 62);
          const gx = 420, gy = 868, h = 58, sl = 108;
          return (
            <g opacity={u}>
              <rect x={280} y={760} width={340} height={140} rx={12}
                fill={hexLerp(theme.primary, PAPER, 0.3)} stroke={INK} strokeWidth={1.2} />
              <text x={300} y={794} fontFamily={FONT_TITLE} fontSize={23} fill={INK}>圭表测影</text>
              <line x1={gx} y1={gy} x2={gx} y2={gy - h} stroke={INK} strokeWidth={4} strokeLinecap="round" />
              <path d={`M ${gx} ${gy} L ${gx + sl} ${gy}`} stroke={INK} strokeWidth={3} opacity={0.75} />
              <line x1={gx - 34} y1={gy} x2={gx + sl + 18} y2={gy} stroke={INK} strokeWidth={1.4} opacity={0.45} />
              <text x={gx + 54} y={gy + 26} textAnchor="middle" fontFamily={FONT_KAI} fontSize={15} fill={INK2} opacity={0.85}>正午影长</text>
              <text x={gx + 16} y={gy - h - 8} fontFamily={FONT_KAI} fontSize={16} fill={INK2} opacity={0.85}>表</text>
            </g>
          );
        })()}
        {/* 结论标注 */}
        {(() => {
          const u = ease(f, 58, 76);
          return (
            <g opacity={u}>
              <rect x={650} y={760} width={980} height={140} rx={12}
                fill={hexLerp(theme.primary, PAPER, 0.3)} stroke={INK} strokeWidth={1.2} />
              <text x={676} y={802} fontFamily={FONT_TITLE} fontSize={24} fill={INK}>冬至影最长 · 夏至影最短</text>
              <text x={676} y={840} fontFamily={FONT_KAI} fontSize={18} fill={INK2} opacity={0.85}>影长 ∝ tan（纬度 − 太阳赤纬）；影长一年一长一短，八个节气就在转折处</text>
              <text x={676} y={872} fontFamily={FONT_KAI} fontSize={18} fill={INK2} opacity={0.85}>古人正是用这条曲线，把太阳的脚步换算成农人的日子</text>
            </g>
          );
        })()}
      </svg>
    </GraphicShell>
  );
};

/* ===== 丝绣缂丝专属变体（程序化生成，不依赖素材图） ===== */

/** 团花母题：四瓣 + 芯，归一化到 [-1,1]，用于「纬线分色」示意 */
const kesiMotif = (u: number, v: number): boolean => {
  const r = Math.hypot(u, v);
  if (r >= 1.9 && r <= 3.1) return true;              // 外圈
  for (const [px, py] of [[1.5, 1.5], [-1.5, 1.5], [1.5, -1.5], [-1.5, -1.5]]) {
    if (Math.hypot(u - px, v - py) <= 1.45) return true;  // 四瓣
  }
  return Math.hypot(u, v) <= 0.72;                        // 花芯
};

/** 通经断纬图解：经线竖贯不断，纬线挖梭换色成花 */
const Kesi: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const X = 250, Y = 286, W = 880, H = 396;
  const COLS = 22, ROWS = 12;
  const cw = W / COLS, ch = H / ROWS;
  const warpC = hexLerp(theme.primary, PAPER, 0.42);   // 经线（主色）
  const weftC = hexLerp(theme.primary, PAPER, 0.78);   // 纬线底（近纸色）
  const motifC = hexLerp("#8E3A52", PAPER, 0.18);       // 挖梭换色段（绛紫系）
  // 四道工序小图
  const steps = [
    { t: "立经", d: "竖线先立，定经密" },
    { t: "穿纬", d: "横线逐行来回" },
    { t: "挖梭", d: "换色线段断纬接" },
    { t: "成花", d: "经通纬断，花自成" },
  ];
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {/* 织物底 */}
        <rect x={X} y={Y} width={W} height={H} rx={6}
          fill={hexLerp(theme.primary, PAPER, 0.9)} stroke={INK} strokeWidth={1.2} opacity={0.5} />
        {/* 经线：竖贯到底，从不断 */}
        {Array.from({ length: COLS + 1 }).map((_, c) => {
          const u = ease(f, 4 + c * 0.4, 16 + c * 0.4);
          return (
            <line key={`w${c}`} x1={X + c * cw} y1={Y} x2={X + c * cw} y2={Y + H}
              stroke={warpC} strokeWidth={2.4} opacity={0.35 + u * 0.6} />
          );
        })}
        {/* 纬线：逐行穿，过母题处换色 */}
        {Array.from({ length: ROWS + 1 }).map((_, r) => {
          const u = ease(f, 20 + r * 1.2, 34 + r * 1.2);
          const segs: { from: number; to: number; on: boolean }[] = [];
          let cur = false;
          let segStart = 0;
          for (let c = 0; c <= COLS; c++) {
            const uu = (c / COLS) * 2 - 1;
            const vv = (r / ROWS) * 2 - 1;
            const on = kesiMotif(uu, vv);
            if (c === 0) {
              cur = on;
              segStart = 0;
              continue;
            }
            if (on !== cur) {
              segs.push({ from: segStart, to: c, on: cur });
              segStart = c;
              cur = on;
            }
          }
          segs.push({ from: segStart, to: COLS, on: cur });
          return (
            <g key={`f${r}`} opacity={0.4 + u * 0.6}>
              {segs.map((s, i) => (
                <line key={i} x1={X + s.from * cw} y1={Y + r * ch}
                  x2={X + s.to * cw} y2={Y + r * ch}
                  stroke={s.on ? motifC : weftC} strokeWidth={s.on ? 6 : 4.4}
                  strokeLinecap="butt" />
              ))}
            </g>
          );
        })}
        {/* 母题轮廓提示 */}
        <ellipse cx={X + W / 2} cy={Y + H / 2} rx={W * 0.42} ry={H * 0.4}
          fill="none" stroke={INK} strokeWidth={1.1} strokeDasharray="7 7" opacity={ease(f, 46, 62) * 0.45} />
        {/* 标注：经线不断 / 纬线挖梭 */}
        {(() => {
          const u = ease(f, 56, 74);
          return (
            <g opacity={u}>
              <line x1={X + 78} y1={Y - 12} x2={X + 78} y2={Y + H * 0.42} stroke={INK} strokeWidth={1.2} opacity={0.6} />
              <text x={X + 78} y={Y - 22} textAnchor="middle" fontFamily={FONT_KAI} fontSize={19} fill={INK}>
                经线竖贯，不断
              </text>
              <line x1={X + W - 92} y1={Y + H * 0.52} x2={X + W - 92} y2={Y + H + 14} stroke={INK} strokeWidth={1.2} opacity={0.6} />
              <text x={X + W - 92} y={Y + H + 40} textAnchor="middle" fontFamily={FONT_KAI} fontSize={19} fill={INK}>
                纬线挖梭换色
              </text>
            </g>
          );
        })()}
        {/* 四道工序 */}
        <g>
          <rect x={1190} y={286} width={500} height={396} rx={12}
            fill={hexLerp(theme.primary, PAPER, 0.12)} stroke={INK} strokeWidth={1.3} />
          <text x={1216} y={332} fontFamily={FONT_TITLE} fontSize={28} fill={INK}>四道工序</text>
          {steps.map((s, i) => {
            const u = ease(f, 62 + i * 6, 78 + i * 6);
            const sy = 372 + i * 78;
            return (
              <g key={s.t} opacity={u}>
                <circle cx={1236} cy={sy + 4} r={17} fill={PAPER} stroke={INK} strokeWidth={1.2} />
                <text x={1236} y={sy + 11} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={19} fill={INK}>
                  {s.t[0]}
                </text>
                <text x={1272} y={sy + 12} fontFamily={FONT_TITLE} fontSize={24} fill={INK}>{s.t}</text>
                <text x={1272} y={sy + 40} fontFamily={FONT_KAI} fontSize={18} fill={INK2} opacity={0.85}>{s.d}</text>
              </g>
            );
          })}
        </g>
        {/* 底部结论 */}
        {(() => {
          const u = ease(f, 86, 104);
          return (
            <g opacity={u}>
              <rect x={250} y={742} width={1440} height={116} rx={12}
                fill={hexLerp(theme.primary, PAPER, 0.1)} stroke={INK} strokeWidth={1.3} />
              <text x={276} y={790} fontFamily={FONT_TITLE} fontSize={27} fill={INK}>
                纬线分色而经线不断——缂丝与普通织锦的分界就在这一根线上
              </text>
              <text x={276} y={830} fontFamily={FONT_KAI} fontSize={19} fill={INK2} opacity={0.85}>
                挖梭：织造时把梭子从织口退出另换色线，只断纬、不断经，故称「通经断纬」
              </text>
            </g>
          );
        })()}
      </svg>
    </GraphicShell>
  );
};

/** 九品补子纹样谱：品秩 + 团窠兽面（示意笔触）+ 海水江崖/日云版式 */
/** 九品补子纹样谱：品秩 + 团窠兽面（示意笔触）+ 海水江崖/日云版式 */
const Buzi: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const ranks = [
    { r: "一品", b: "仙鹤" }, { r: "二品", b: "狮" }, { r: "三品", b: "豹" },
    { r: "四品", b: "虎" }, { r: "五品", b: "熊" }, { r: "六品", b: "彪" },
    { r: "七品", b: "犀" }, { r: "八品", b: "羊" }, { r: "九品", b: "猿" },
  ];
  const CW = 460, CH = 184, GX = 28, GY = 18;
  const X0 = 258, Y0 = 256;
  const P = theme.primary;
  /** 兽面纹笔触（抽象纹样，非写实描绘）
   *  ★ 旧版用「圆脸 + 两点眼 + 弧形嘴」，成片里九个补子全是笑脸 emoji；且仙鹤分支
   *    先叠通用脸再画鹤，鹤也变成笑脸。现改为眉/眼/鼻/须的兽面骨架，鹤单独画。 */
  const beast = (kind: string) => {
    const s: JSX.Element[] = [];
    if (kind === "鹤") {
      /* 仙鹤：侧身剪影（颈—头—喙—身—翅—尾—足），不叠通用兽面骨架 */
      s.push(<path key="n" d="M 8 20 C 16 8, 13 -6, 2 -12" fill="none" stroke={P} strokeWidth={3.4} strokeLinecap="round" />);
      s.push(<ellipse key="hd" cx={0} cy={-13} rx={7} ry={5} fill="none" stroke={P} strokeWidth={2.8} />);
      s.push(<path key="bk" d="M 6 -13 L 20 -17" stroke={P} strokeWidth={2.8} strokeLinecap="round" />);
      s.push(<path key="cr" d="M -2 -18 L -4 -25" stroke={P} strokeWidth={2.2} strokeLinecap="round" />);
      s.push(<ellipse key="bdy" cx={-8} cy={26} rx={21} ry={12} fill="none" stroke={P} strokeWidth={3.2} />);
      s.push(<path key="wg" d="M -20 22 C -10 16, 2 18, 8 25" fill="none" stroke={P} strokeWidth={2.2} strokeLinecap="round" />);
      s.push(<path key="tl" d="M -27 22 L -36 16" stroke={P} strokeWidth={2.4} strokeLinecap="round" />);
      s.push(<path key="l1" d="M -12 37 L -14 54 M 0 37 L 2 54" stroke={P} strokeWidth={2.6} strokeLinecap="round" />);
      return s;
    }
    /* 兽面：外廓 + 眉 + 眼 + 鼻 + 须 */
    s.push(<circle key="h" cx={0} cy={0} r={25} fill="none" stroke={P} strokeWidth={3.2} />);
    s.push(<path key="br1" d="M -18 -6 C -13 -12, -5 -11, -3 -6" fill="none" stroke={P} strokeWidth={2.6} strokeLinecap="round" />);
    s.push(<path key="br2" d="M 18 -6 C 13 -12, 5 -11, 3 -6" fill="none" stroke={P} strokeWidth={2.6} strokeLinecap="round" />);
    s.push(<path key="e1" d="M -15 1 C -11 -4, -4 -4, -1 1 C -4 6, -11 6, -15 1 Z" fill="none" stroke={P} strokeWidth={2.4} />);
    s.push(<path key="e2" d="M 15 1 C 11 -4, 4 -4, 1 1 C 4 6, 11 6, 15 1 Z" fill="none" stroke={P} strokeWidth={2.4} />);
    s.push(<path key="n" d="M 0 7 L 0 16 Q 4 20 8 16" fill="none" stroke={P} strokeWidth={2.6} strokeLinecap="round" />);
    s.push(<path key="w1" d="M -17 10 C -25 14, -25 22, -18 24" fill="none" stroke={P} strokeWidth={2.4} strokeLinecap="round" />);
    s.push(<path key="w2" d="M 17 10 C 25 14, 25 22, 18 24" fill="none" stroke={P} strokeWidth={2.4} strokeLinecap="round" />);
    /* 各兽特征 */
    if (kind === "狮") {
      for (let i = 0; i < 14; i++) {
        const a = (i / 14) * Math.PI * 2;
        s.push(<line key={"m" + i} x1={Math.cos(a) * 27} y1={Math.sin(a) * 27}
          x2={Math.cos(a) * 37} y2={Math.sin(a) * 37} stroke={P} strokeWidth={2.4} strokeLinecap="round" />);
      }
    } else if (kind === "豹") {
      [[-20, -4], [20, -4], [-13, 14], [13, 14], [0, 23]].forEach(([x, y], i) =>
        s.push(<circle key={"s" + i} cx={x} cy={y} r={3.2} fill={P} />));
    } else if (kind === "虎" || kind === "彪") {
      /* 额上「王」纹 */
      s.push(<path key="w" d="M -10 -24 L 10 -24 M 0 -28 L 0 -15 M -8 -15 L 8 -15" stroke={P} strokeWidth={2.6} strokeLinecap="round" />);
      if (kind === "彪") {
        [[27, -10], [31, 2], [27, 14]].forEach(([x, y], i) =>
          s.push(<path key={"b" + i} d={`M ${x - 4} ${y + 6} L ${x + 5} ${y - 6}`} stroke={P} strokeWidth={2.6} strokeLinecap="round" />));
      }
    } else if (kind === "熊") {
      s.push(<circle key="a1" cx={-20} cy={-19} r={9} fill="none" stroke={P} strokeWidth={3} />);
      s.push(<circle key="a2" cx={20} cy={-19} r={9} fill="none" stroke={P} strokeWidth={3} />);
    } else if (kind === "犀") {
      s.push(<path key="hn" d="M 0 6 L 0 -26 L 9 -14 Z" fill={P} />);
    } else if (kind === "羊") {
      s.push(<path key="h1" d="M -16 -12 C -28 -24, -14 -36, -5 -28" fill="none" stroke={P} strokeWidth={3} strokeLinecap="round" />);
      s.push(<path key="h2" d="M 16 -12 C 28 -24, 14 -36, 5 -28" fill="none" stroke={P} strokeWidth={3} strokeLinecap="round" />);
    } else if (kind === "猿") {
      s.push(<circle key="a1" cx={-24} cy={-8} r={10} fill="none" stroke={P} strokeWidth={3} />);
      s.push(<circle key="a2" cx={24} cy={-8} r={10} fill="none" stroke={P} strokeWidth={3} />);
      s.push(<ellipse key="mz" cx={0} cy={14} rx={12} ry={8} fill="none" stroke={P} strokeWidth={2.6} />);
    }
    return s;
  };
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {ranks.map((k, i) => {
          const col = i % 3, row = Math.floor(i / 3);
          const x = X0 + col * (CW + GX);
          const y = Y0 + row * (CH + GY);
          const u = ease(f, 6 + i * 5, 22 + i * 5);
          return (
            <g key={k.r} opacity={u}>
              <rect x={x} y={y} width={CW} height={CH} rx={10}
                fill={hexLerp(theme.primary, PAPER, 0.12 + (i % 2) * 0.06)} stroke={INK} strokeWidth={1.2} />
              {/* 日（右上）+ 祥云（左上，避开兽名） */}
              <circle cx={x + CW - 40} cy={y + 34} r={13} fill={hexLerp("#8E3A52", PAPER, 0.55)} stroke={INK} strokeWidth={1} />
              <path d={`M ${x + 108} ${y + 30} q 14 -12 28 0 q 14 -12 28 0`} fill="none" stroke={INK} strokeWidth={1.8} opacity={0.7} />
              {/* 团窠 + 兽面 */}
              <circle cx={x + CW / 2 - 56} cy={y + CH / 2 - 6} r={50}
                fill={hexLerp(theme.primary, PAPER, 0.34)} stroke={INK} strokeWidth={1.6} />
              <g transform={`translate(${x + CW / 2 - 56} ${y + CH / 2 - 6}) scale(0.86)`}>{beast(k.b)}</g>
              {/* 海水江崖（底） */}
              <path d={`M ${x + 16} ${y + CH - 22} q 26 -16 52 0 q 26 16 52 0 q 26 -16 52 0 q 26 16 52 0 q 26 -16 52 0`}
                fill="none" stroke={INK} strokeWidth={2} opacity={0.55} />
              <path d={`M ${x + 16} ${y + CH - 10} q 26 -12 52 0 q 26 12 52 0 q 26 -12 52 0 q 26 12 52 0 q 26 -12 52 0`}
                fill="none" stroke={INK} strokeWidth={1.6} opacity={0.4} />
              {/* 品秩 + 兽名 */}
              <text x={x + 22} y={y + CH - 44} fontFamily={FONT_TITLE} fontSize={34} fill={INK}>{k.r}</text>
              <text x={x + 22} y={y + 38} fontFamily={FONT_KAI} fontSize={26} fill={INK}>{k.b}</text>
              <text x={x + 22} y={y + 68} fontFamily={FONT_KAI} fontSize={16} fill={INK2} opacity={0.8}>武官补子</text>
            </g>
          );
        })}
        {(() => {
          const u = ease(f, 60, 78);
          return (
            <g opacity={u}>
              <text x={960} y={878} textAnchor="middle" fontFamily={FONT_KAI} fontSize={21} fill={INK} opacity={0.92}>
                明制九品武官补子 · 团窠之内，兽各不同（纹样为示意，非写实描绘）
              </text>
            </g>
          );
        })()}
      </svg>
    </GraphicShell>
  );
};

/* ===== 第 15 支《中国四大名著》新增变体 ===== */

/** 回目结构：四书回数刻度对照（每格 10 回，十二格封顶） */
const Huigui: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const books = [
    { t: "西游记", n: 100, note: "善本多作一百回" },
    { t: "水浒传", n: 100, note: "百回本通行" },
    { t: "三国演义", n: 120, note: "明刊通行本" },
    { t: "红楼梦", n: 120, note: "程乙本一百二十回" },
  ];
  const CELL = 68, GRID = 12, X0 = 420, Y0 = 268, ROW = 104;
  const P = theme.primary;
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {books.map((b, i) => {
          const u = ease(f, 12 + i * 8, 26 + i * 8);
          return (
            <g key={b.t} opacity={u}>
              <text x={250} y={Y0 + i * ROW + 40} fontFamily={FONT_TITLE} fontSize={34} fill={INK}>{b.t}</text>
              <line x1={250} y1={Y0 + i * ROW + 52} x2={1236} y2={Y0 + i * ROW + 52} stroke={INK} strokeWidth={1} opacity={0.25} />
              {Array.from({ length: GRID }).map((_, k) => {
                const ku = ease(f, 20 + i * 8 + k * 2, 32 + i * 8 + k * 2);
                const on = k < Math.ceil(b.n / 10);
                return (
                  <g key={k} opacity={on ? ku : 0.14}>
                    <rect x={X0 + k * CELL} y={Y0 + i * ROW} width={CELL - 10} height={44} rx={4}
                      fill={on ? hexLerp(P, PAPER, 0.14) : PAPER} stroke={INK} strokeWidth={1.1} />
                    {on ? (
                      <text x={X0 + k * CELL + (CELL - 10) / 2} y={Y0 + i * ROW + 29} textAnchor="middle"
                        fontFamily={FONT_KAI} fontSize={19} fill={INK}>{(k + 1) * 10}</text>
                    ) : null}
                  </g>
                );
              })}
              <text x={1336} y={Y0 + i * ROW + 46} textAnchor="end" fontFamily={FONT_TITLE} fontSize={54} fill={P}>{b.n}</text>
              <text x={1350} y={Y0 + i * ROW + 46} fontFamily={FONT_KAI} fontSize={22} fill={INK2}>回</text>
              <text x={1392} y={Y0 + i * ROW + 42} fontFamily={FONT_KAI} fontSize={21} fill={INK2} opacity={0.85}>{b.note}</text>
            </g>
          );
        })}
        {/* 底部结论 */}
        {(() => {
          const u = ease(f, 74, 92);
          return (
            <g opacity={u}>
              <rect x={250} y={742} width={1440} height={116} rx={12}
                fill={hexLerp(P, PAPER, 0.1)} stroke={INK} strokeWidth={1.3} />
              <text x={276} y={790} fontFamily={FONT_TITLE} fontSize={27} fill={INK}>
                回目就是台阶——起事、聚义、列座、征讨、收兵，一级一级把人推到结局
              </text>
              <text x={276} y={830} fontFamily={FONT_KAI} fontSize={19} fill={INK2} opacity={0.85}>
                一回一个故事，一事一段评；说书人靠回目留人，读书人靠回目找路
              </text>
            </g>
          );
        })()}
      </svg>
    </GraphicShell>
  );
};

/** 刻书四道：写样 → 刻版 → 刷印 → 装帧（全部程序化示意图） */
const Shuke: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const P = theme.primary;
  const steps = [
    { t: "写样", d: "字反着写在薄纸上" },
    { t: "刻版", d: "照反字刻成木版" },
    { t: "刷印", d: "纸一覆 墨一刷" },
    { t: "装帧", d: "四眼订成册" },
  ];
  const CW = 340, GX = 30, Y0 = 262, CH = 400;
  const X0 = 250;
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {steps.map((s, i) => {
          const u = ease(f, 14 + i * 9, 30 + i * 9);
          const x = X0 + i * (CW + GX);
          return (
            <g key={s.t} opacity={u}>
              <rect x={x} y={Y0} width={CW} height={CH} rx={12}
                fill={hexLerp(P, PAPER, 0.08 + i * 0.05)} stroke={INK} strokeWidth={1.3} />
              <text x={x + 24} y={Y0 + 44} fontFamily={FONT_TITLE} fontSize={30} fill={INK}>{s.t}</text>
              <text x={x + 24} y={Y0 + 76} fontFamily={FONT_KAI} fontSize={19} fill={INK2} opacity={0.85}>{s.d}</text>
              {/* 示意图 */}
              <g transform={`translate(${x + 40}, ${Y0 + 108})`}>
                {i === 0 ? (
                  /* 写样：薄纸 + 反写的字 */
                  <>
                    <rect x={0} y={0} width={250} height={210} rx={4} fill={PAPER} stroke={INK} strokeWidth={1.2} />
                    <g transform="translate(125,105) scale(-1,1)">
                      <text textAnchor="middle" fontFamily={FONT_TITLE} fontSize={96} fill={INK}>戏</text>
                    </g>
                    <text x={250} y={228} textAnchor="end" fontFamily={FONT_KAI} fontSize={17} fill={INK2} opacity={0.8}>字为反写</text>
                  </>
                ) : i === 1 ? (
                  /* 刻版：木版 + 反字 + 刀痕 */
                  <>
                    <rect x={0} y={0} width={250} height={210} rx={4} fill={hexLerp(P, PAPER, 0.42)} stroke={INK} strokeWidth={1.2} />
                    <g transform="translate(125,105) scale(-1,1)">
                      <text textAnchor="middle" fontFamily={FONT_TITLE} fontSize={96} fill={PAPER}>戏</text>
                    </g>
                    {[-1, 1].map((sgn) => (
                      <line key={sgn} x1={125 + sgn * 70} y1={30} x2={125 + sgn * 78} y2={180}
                        stroke={INK} strokeWidth={2} opacity={0.5} strokeLinecap="round" />
                    ))}
                    <text x={250} y={228} textAnchor="end" fontFamily={FONT_KAI} fontSize={17} fill={INK2} opacity={0.8}>字凹于版</text>
                  </>
                ) : i === 2 ? (
                  /* 刷印：纸覆版 + 正字印出 */
                  <>
                    <rect x={0} y={10} width={250} height={200} rx={4} fill={hexLerp(P, PAPER, 0.5)} stroke={INK} strokeWidth={1.2} />
                    <rect x={22} y={-16} width={206} height={150} rx={3} fill={PAPER} stroke={INK} strokeWidth={1.1} opacity={0.95} />
                    <text x={125} y={78} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={92} fill={INK}>戏</text>
                    <rect x={196} y={118} width={34} height={62} rx={14} fill={hexLerp(P, PAPER, 0.3)} stroke={INK} strokeWidth={1.4} />
                    <text x={250} y={228} textAnchor="end" fontFamily={FONT_KAI} fontSize={17} fill={INK2} opacity={0.8}>纸覆于版</text>
                  </>
                ) : (
                  /* 装帧：四眼线 + 封面 */
                  <>
                    <rect x={0} y={0} width={250} height={210} rx={4} fill={PAPER} stroke={INK} strokeWidth={1.2} />
                    <rect x={26} y={26} width={198} height={158} rx={3} fill="none" stroke={INK} strokeWidth={1.1} />
                    {[-54, 54].map((dx) => (
                      <g key={dx}>
                        <circle cx={125 + dx} cy={16} r={7} fill={PAPER} stroke={INK} strokeWidth={1.3} />
                        <circle cx={125 + dx} cy={194} r={7} fill={PAPER} stroke={INK} strokeWidth={1.3} />
                      </g>
                    ))}
                    <text x={125} y={112} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={44} fill={INK}>戲文</text>
                    <text x={250} y={228} textAnchor="end" fontFamily={FONT_KAI} fontSize={17} fill={INK2} opacity={0.8}>四眼订线</text>
                  </>
                )}
              </g>
              {i < steps.length - 1 ? (
                <text x={x + CW + GX / 2} y={Y0 + 220} textAnchor="middle" fontFamily={FONT_TITLE} fontSize={34} fill={P} opacity={0.8}>→</text>
              ) : null}
            </g>
          );
        })}
        {/* 底部结论 */}
        {(() => {
          const u = ease(f, 62, 80);
          return (
            <g opacity={u}>
              <rect x={250} y={742} width={1440} height={116} rx={12}
                fill={hexLerp(P, PAPER, 0.1)} stroke={INK} strokeWidth={1.3} />
              <text x={276} y={790} fontFamily={FONT_TITLE} fontSize={27} fill={INK}>
                写样反字、刻版阳文、刷印正字——书是把「说」变成「看」的那道工序
              </text>
              <text x={276} y={830} fontFamily={FONT_KAI} fontSize={19} fill={INK2} opacity={0.85}>
                明代书坊把这道工序做成了：半页是画，半页是字，绣像与正文同页并行
              </text>
            </g>
          );
        })()}
      </svg>
    </GraphicShell>
  );
};

/** 绣像谱：书叶上的线描人物 + 竖题签（人物为轮廓笔触，不画五官细节） */
const Xiangzi: React.FC<GProps> = ({ page, ctx }) => {
  const f = useCurrentFrame();
  const { theme } = ctx;
  const P = theme.primary;
  const figs = [
    { k: "武", label: "武将", prop: "刀" },
    { k: "文", label: "文士", prop: "书" },
    { k: "女", label: "仕女", prop: "笏" },
    { k: "猴", label: "神魔", prop: "棍" },
    { k: "僧", label: "行者", prop: "杖" },
    { k: "王", label: "帝王", prop: "冕" },
  ];
  const CW = 236, GX = 26, CH = 380, X0 = 250, Y0 = 258;
  /** 站立人物轮廓（头/肩/衣摆/袖/道具），刻意不画五官——避免「emoji 笑脸」坑 */
  const figure = (kind: string, prop: string) => {
    const s: JSX.Element[] = [];
    s.push(<ellipse key="h" cx={0} cy={-84} rx={19} ry={22} fill="none" stroke={P} strokeWidth={2.8} />);
    s.push(<path key="n" d="M -19 -76 L 19 -76" stroke={P} strokeWidth={2.2} opacity={0.7} />);
    s.push(<path key="b" d="M -30 -56 C -34 -20, -40 30, -44 84 L 44 84 C 40 30, 34 -20, 30 -56 C 12 -66, -12 -66, -30 -56 Z"
      fill="none" stroke={P} strokeWidth={2.8} strokeLinejoin="round" />);
    s.push(<path key="c" d="M -30 -44 C -52 -26, -58 4, -54 34" fill="none" stroke={P} strokeWidth={2.4} strokeLinecap="round" />);
    s.push(<path key="d" d="M 30 -44 C 52 -26, 58 4, 54 34" fill="none" stroke={P} strokeWidth={2.4} strokeLinecap="round" />);
    if (prop === "刀") {
      s.push(<path key="p" d="M 54 34 L 74 -86" stroke={P} strokeWidth={3} strokeLinecap="round" />);
      s.push(<path key="p2" d="M 46 40 L 66 44" stroke={P} strokeWidth={2.4} strokeLinecap="round" />);
    } else if (prop === "书") {
      s.push(<rect key="p" x={-30} y={-6} width={44} height={30} rx={3} fill="none" stroke={P} strokeWidth={2.6} />);
      s.push(<path key="p2" d="M -8 -6 L -8 24" stroke={P} strokeWidth={1.8} />);
    } else if (prop === "笏") {
      s.push(<rect key="p" x={40} y={-2} width={13} height={52} rx={3} fill="none" stroke={P} strokeWidth={2.4} />);
    } else if (prop === "棍") {
      s.push(<path key="p" d="M 50 40 L 66 -78" stroke={P} strokeWidth={3.4} strokeLinecap="round" />);
      s.push(<path key="p2" d="M 40 44 L 60 48" stroke={P} strokeWidth={2.4} strokeLinecap="round" />);
    } else if (prop === "杖") {
      s.push(<path key="p" d="M 52 36 C 58 -10, 54 -50, 48 -74" fill="none" stroke={P} strokeWidth={2.8} strokeLinecap="round" />);
      s.push(<circle key="p2" cx={47} cy={-78} r={7} fill="none" stroke={P} strokeWidth={2.4} />);
    } else if (prop === "冕") {
      s.push(<path key="p" d="M -26 -96 L 26 -96 L 20 -106 L -20 -106 Z" fill="none" stroke={P} strokeWidth={2.4} />);
      s.push(<path key="p2" d="M -20 -104 L -20 -120 M 20 -104 L 20 -120" stroke={P} strokeWidth={2} opacity={0.8} />);
    }
    if (kind === "猴") {
      s.push(<path key="m" d="M -22 -104 C -34 -118, -30 -128, -20 -126 M 22 -104 C 34 -118, 30 -128, 20 -126"
        fill="none" stroke={P} strokeWidth={2.4} strokeLinecap="round" />);
    }
    return s;
  };
  return (
    <GraphicShell page={page} ctx={ctx}>
      <svg width={1920} height={1080} style={{ position: "absolute" }}>
        {figs.map((g, i) => {
          const u = ease(f, 12 + i * 6, 26 + i * 6);
          const x = X0 + i * (CW + GX);
          return (
            <g key={g.k} opacity={u}>
              {/* 书叶（双边框） */}
              <rect x={x} y={Y0} width={CW} height={CH} rx={6} fill={PAPER} stroke={INK} strokeWidth={1.4} />
              <rect x={x + 9} y={Y0 + 9} width={CW - 18} height={CH - 18} rx={4} fill="none" stroke={INK} strokeWidth={0.9} opacity={0.6} />
              {/* 人物 */}
              <g transform={`translate(${x + CW / 2 - 14}, ${Y0 + 210})`}>{figure(g.k, g.prop)}</g>
              {/* 竖题签 */}
              <rect x={x + CW - 52} y={Y0 + 20} width={32} height={112} rx={3} fill={hexLerp(P, PAPER, 0.14)} stroke={INK} strokeWidth={1} />
              <text x={x + CW - 36} y={Y0 + 44} fontFamily={FONT_TITLE} fontSize={26} fill={INK}>{g.k}</text>
              <text x={x + CW - 36} y={Y0 + 74} fontFamily={FONT_KAI} fontSize={18} fill={INK2}>{g.label}</text>
              <text x={x + CW - 36} y={Y0 + 104} fontFamily={FONT_KAI} fontSize={18} fill={INK2}>{g.prop}</text>
            </g>
          );
        })}
        {/* 底部结论 */}
        {(() => {
          const u = ease(f, 60, 78);
          return (
            <g opacity={u}>
              <rect x={250} y={742} width={1440} height={116} rx={12}
                fill={hexLerp(P, PAPER, 0.1)} stroke={INK} strokeWidth={1.3} />
              <text x={276} y={790} fontFamily={FONT_TITLE} fontSize={27} fill={INK}>
                半页是画、半页是字——绣像把「说」变成「看」，读的人先见人，再读事
              </text>
              <text x={276} y={830} fontFamily={FONT_KAI} fontSize={19} fill={INK2} opacity={0.85}>
                明刊绣像单叶：上栏插图，下栏题签，人各有貌，事各有位
              </text>
            </g>
          );
        })()}
      </svg>
    </GraphicShell>
  );
};

export const DataGraphic: React.FC<GProps> = (props) => {
  switch (props.page.variant) {
    case "bagua": return <Bagua {...props} />;
    case "starchart": return <Starchart {...props} />;
    case "palaces": return <Palaces {...props} />;
    case "sichua": return <Sichua {...props} />;
    case "lineage": return <Lineage {...props} />;
    case "exam": return <Exam {...props} />;
    case "schools": return <Schools {...props} />;
    case "schoolsmap": return <SchoolsMap {...props} />;
    case "caves": return <Caves {...props} />;
    case "beasts": return <Beasts {...props} />;
    case "crafts": return <Crafts {...props} />;
    case "kilns": return <Kilns {...props} />;
    case "glaze": return <Glaze {...props} />;
    case "taotie": return <Taotie {...props} />;
    case "bronzeware": return <Bronzeware {...props} />;
    case "jade": return <Jade {...props} />;
    case "jadeware": return <Jadeware {...props} />;
    case "inkmountains": return <Inkmountains {...props} />;
    case "cunfa": return <Cunfa {...props} />;
    case "jieqi": return <Jieqi {...props} />;
    case "qihou": return <Qihou {...props} />;
    case "solar": return <Solar {...props} />;
    case "kesi": return <Kesi {...props} />;
    case "buzi": return <Buzi {...props} />;
    case "huigui": return <Huigui {...props} />;
    case "shuke": return <Shuke {...props} />;
    case "xiangzi": return <Xiangzi {...props} />;
    case "facts": return <Facts {...props} />;
    default: return <Bagua {...props} />;
  }
};
