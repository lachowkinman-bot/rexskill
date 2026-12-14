// 中国文化系列 · 14 支 composition + 14 张封面页入口
import { registerRoot, Composition } from "remotion";
import React from "react";
import { CultureVideo } from "./CultureVideo";
import { Cover } from "./cover";
import { ContentData } from "./theme";
import daojia from "./data/daojia.json";
import ziwei from "./data/ziwei.json";
import rujia from "./data/rujia.json";
import shijia from "./data/shijia.json";
import zhuzi from "./data/zhuzi.json";
import dunhuang from "./data/dunhuang.json";
import shanhaijing from "./data/shanhaijing.json";
import tiangongkaiwu from "./data/tiangongkaiwu.json";
import ciqi from "./data/ciqi.json";
import qingtong from "./data/qingtong.json";
import yuqi from "./data/yuqi.json";
import shanshui from "./data/shanshui.json";
import jieqi from "./data/jieqi.json";
import sisu from "./data/sisu.json";
import mingzhu from "./data/mingzhu.json";

const DATAS: ContentData[] = [
  daojia,
  ziwei,
  rujia,
  shijia,
  zhuzi,
  dunhuang,
  shanhaijing,
  tiangongkaiwu,
  ciqi,
  qingtong,
  yuqi,
  shanshui,
  jieqi,
  sisu,
  mingzhu,
].map((d) => d as unknown as ContentData);

export const RemotionCultureRoot: React.FC = () => (
  <>
    {DATAS.map((d) => (
      <Composition
        key={d.id}
        id={`Culture-${d.id}`}
        component={CultureVideo}
        durationInFrames={d.totalFrames}
        fps={d.fps}
        width={1920}
        height={1080}
        defaultProps={{ data: d }}
      />
    ))}
    {/* 封面页：每支片一张 1920×1080 海报（Culture-cover-<id>，单帧） */}
    {DATAS.map((d) => (
      <Composition
        key={`cover-${d.id}`}
        id={`Culture-cover-${d.id}`}
        component={Cover}
        durationInFrames={1}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={{ data: d }}
      />
    ))}
  </>
);

registerRoot(RemotionCultureRoot);
