// 主组合：页面时序 + 音频装配
import React, { useMemo } from "react";
import { Sequence, Audio, staticFile, useVideoConfig } from "remotion";
import { ContentData, PageData } from "./theme";
import { GlobalStyles } from "./parts";
import { TitleInk, ThemeCard, PaintingPanel, ScrollPanel, QuoteScroll, RootList, EndCard, PageCtx } from "./pages";
import { DataGraphic } from "./graphics";
import { BreathGap } from "./parts";

const SFX = {
  wipe: "culture-sfx/whoosh-fast.mp3",
  seal: "culture-sfx/impact-deep-whoosh.mp3",
  page: "culture-sfx/wind-woosh-throw.mp3",
};

const PageComp: React.FC<{ page: PageData; ctx: PageCtx }> = ({ page, ctx }) => {
  switch (page.type) {
    case "TitleInk": return <TitleInk page={page} ctx={ctx} />;
    case "ThemeCard": return <ThemeCard page={page} ctx={ctx} />;
    case "PaintingPanel": return <PaintingPanel page={page} ctx={ctx} />;
    case "ScrollPanel": return <ScrollPanel page={page} ctx={ctx} />;
    case "QuoteScroll": return <QuoteScroll page={page} ctx={ctx} />;
    case "RootList": return <RootList page={page} ctx={ctx} />;
    case "DataGraphic": return <DataGraphic page={page} ctx={ctx} />;
    case "BreathGap": return <BreathGap />;
    case "EndCard": return <EndCard page={page} ctx={ctx} />;
    default: return <BreathGap />;
  }
};

export const CultureVideo: React.FC<{ data: ContentData }> = ({ data }) => {
  const { fps } = useVideoConfig();
  const total = data.totalFrames;

  // 每页章节标签：沿用最近一张字卡的章节
  const chapterOf = useMemo(() => {
    const map: Record<string, string> = {};
    let cur = "序";
    for (const p of data.pages) {
      if (p.type === "TitleInk") cur = "序";
      else if (p.type === "ThemeCard") cur = `${p.chapter} · ${p.char}`;
      else if (p.type === "EndCard") cur = "终";
      map[p.id] = cur;
    }
    return map;
  }, [data]);

  const credit = `数据与图片：Wikimedia Commons / Met Open Access 公版 · ${data.music_credit}`;

  const bgmVolume = (f: number) => {
    const fadeIn = Math.min(1, f / (1.2 * fps));
    const fadeOut = Math.min(1, Math.max(0, (total - f) / (3 * fps)));
    return 0.24 * fadeIn * fadeOut;
  };

  return (
    <div style={{ position: "absolute", inset: 0, background: "#DED4C7", overflow: "hidden" }}>
      <GlobalStyles />
      <Audio src={staticFile(`culture-bgm/${data.id}.mp3`)} loop volume={bgmVolume} />
      {data.pages.map((p) => {
        const ctx: PageCtx = {
          theme: data.theme,
          credit,
          progress: (p.t0 || 0) / data.totalSec,
          chapter: chapterOf[p.id] || "序",
        };
        const hasNarr = (p.narrDur || 0) > 0 && p.type !== "ThemeCard";
        return (
          <Sequence key={p.id} from={p.startFrame || 0} durationInFrames={p.frames || 1} name={p.id}>
            <PageComp page={p} ctx={ctx} />
            {hasNarr ? <Audio src={staticFile(`culture-audio/${data.id}/${p.id}.mp3`)} /> : null}
            {p.type === "ThemeCard" ? <Audio src={staticFile(SFX.wipe)} volume={0.5} /> : null}
            {p.type === "TitleInk" ? <Audio src={staticFile(SFX.seal)} volume={0.45} /> : null}
            {p.type === "BreathGap" ? <Audio src={staticFile(SFX.page)} volume={0.35} /> : null}
          </Sequence>
        );
      })}
    </div>
  );
};
