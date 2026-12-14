# 餐饮专业Word文档生成指南

## 目录

- [核心架构：数据与模板分离](#核心架构数据与模板分离)
- [工作流程](#工作流程)
- [JSON数据文件规范](#json数据文件规范)
- [JS生成脚本规范](#js生成脚本规范)
- [餐饮文档类型适配](#餐饮文档类型适配)

本指南用于将餐饮运营相关的计划、标准、制度等内容输出为专业排版的Word文档(.docx)。

## 核心架构：数据与模板分离

生成包含大量中文引号的专业文档时，**必须**采用JSON数据文件 + JS生成脚本的分离架构：

```
文档名_data.json   ← 所有文本内容（中文引号用 \u201C \u201D 转义）
文档名_gen.js      ← 排版逻辑 + docx-js 生成代码
```

**原因**：中文文档大量使用 `"..."` 引号，直接写在JS字符串中会导致引号嵌套冲突。JSON天然支持Unicode转义，彻底消除此问题。

## 工作流程

1. **读取用户素材** → 提取核心内容要点
2. **确定文档类型** → 选择对应的主色和结构模板
3. **编写JSON数据文件** → 所有文本内容，中文引号用 `\u201C` `\u201D` 转义
4. **编写JS生成脚本** → 读取JSON，用docx-js生成文档
5. **执行并验证** → `node gen.js`，用Read工具检查输出

## JSON数据文件规范

### Unicode转义速查

| 字符 | 转义 | 说明 |
|------|------|------|
| `"` | `\u201C` | 左双引号 |
| `"` | `\u201D` | 右双引号 |
| `'` | `\u2018` | 左单引号 |
| `'` | `\u2019` | 右单引号 |
| `→` | `\u2192` | 右箭头 |
| `·` | `\u00b7` | 中间点 |
| `≤` | `\u2264` | 小于等于 |
| `≥` | `\u2265` | 大于等于 |
| `—` | `\u2014` | 破折号 |
| `…` | `\u2026` | 省略号 |
| `①` | `\u2460` | 带圈数字1 |
| `②` | `\u2461` | 带圈数字2 |

### 顶层结构

按文档章节组织，每个章节一个顶层key：

```json
{
  "title": "公司名称",
  "subtitle": "文档标题",
  "engTitle": "English Title (optional)",
  "docInfo": {
    "fileNo": "编号",
    "scope": "适用范围",
    "version": "V1.0",
    "date": "2026年3月",
    "level": "密级"
  },
  "sec1": { ... },
  "sec2": { ... }
}
```

### 常见章节数据结构

#### 简单表格章节

```json
{
  "title": "章节标题",
  "intro": "章节说明文字",
  "rows": [
    {"col1": "值1", "col2": "值2", "col3": "值3"}
  ],
  "tips": ["提示1", "提示2"]
}
```

#### 分级对照表（适用于客诉分级、奖惩分级等）

```json
{
  "title": "分级标题",
  "intro": "说明",
  "levels": [
    {"level": "级别名", "color": "28A745", "cases": "典型情况", "owner": "责任人", "time": "时限", "report": "上报要求"}
  ]
}
```

#### 流程步骤章节（适用于SOP操作流程）

```json
{
  "title": "流程标题",
  "motto": "口诀",
  "steps": [
    {
      "name": "步骤名称",
      "dos": ["必须做1", "必须做2"],
      "donts": ["不能做1", "不能做2"],
      "caseTitle": "案例标题",
      "caseLines": ["案例内容行1", "案例内容行2"],
      "tips": ["技巧1", "技巧2"]
    }
  ]
}
```

#### 奖罚明细章节（适用于绩效考核、行为规范）

```json
{
  "title": "奖罚标题",
  "rewards": [
    {"case": "奖励情形", "reward": "奖励内容", "note": "备注"}
  ],
  "penalties": [
    {"case": "处罚情形", "penalty": "处罚内容", "note": "备注"}
  ]
}
```

#### KPI指标章节

```json
{
  "title": "考核指标体系",
  "intro": "说明",
  "indicators": [
    {
      "category": "指标类别",
      "name": "指标名称",
      "formula": "计算公式",
      "target": "目标值",
      "weight": "权重",
      "source": "数据来源",
      "cycle": "考核周期"
    }
  ]
}
```

## JS生成脚本规范

### 必须封装的辅助函数

| 函数 | 用途 | 关键参数 |
|------|------|----------|
| `hC(text, width, fill)` | 表头单元格 | 白色加粗文字，深色背景 |
| `dC(text, width, opts)` | 数据单元格 | 支持fill/bold/fontColor/align |
| `mC(lines, width, opts)` | 多行单元格 | 数组每项一个段落 |
| `secT(text)` | 章节标题 | 品牌主色，28号加粗 |
| `subT(text)` | 小节标题 | 深色，24号加粗 |
| `bT(text, opts)` | 正文段落 | 20号，支持加粗/颜色 |
| `tipBox(title, lines)` | 提示框 | 金色左边框+浅黄背景 |
| `caseBox(title, lines)` | 案例框 | 蓝色左边框+浅蓝背景 |
| `infoBox(lines, fill)` | 信息框 | 自定义背景色 |
| `sp(n)` | 空行间距 | 参数为spacing值 |
| `pb()` | 分页符 | PageBreak包裹在Paragraph中 |

### 辅助函数完整实现

```javascript
// 颜色常量
const C = {
  primary: "8B0000",     // 品牌主色（根据客户调整）
  accent: "D4A017",      // 强调色/金色
  dark: "1A1A1A",        // 深色文字
  gray: "555555",        // 灰色文字
  lightGray: "F5F5F5",   // 浅灰背景
  rowAlt: "FFF8F0",      // 表格交替行
  white: "FFFFFF",
  warnBg: "FFF3CD",      // 提示框背景
  greenBg: "D4EDDA",     // 成功/正确
  redBg: "F8D7DA",       // 警告/错误
  blueBg: "D6EAF8",      // 信息/案例
  tb: "999999"           // 表格边框
};

// 边框定义
const bd = { style: BorderStyle.SINGLE, size: 1, color: C.tb };
const cb = { top: bd, bottom: bd, left: bd, right: bd };

// 表头单元格
function hC(t, w, fill) {
  return new TableCell({
    borders: cb,
    width: { size: w, type: WidthType.DXA },
    shading: { fill: fill || C.primary, type: ShadingType.CLEAR },
    verticalAlign: VerticalAlign.CENTER,
    children: [new Paragraph({
      alignment: AlignmentType.CENTER,
      spacing: { before: 60, after: 60 },
      children: [new TextRun({
        text: t, bold: true, color: C.white, size: 20, font: "Microsoft YaHei"
      })]
    })]
  });
}

// 数据单元格
function dC(t, w, opts) {
  opts = opts || {};
  return new TableCell({
    borders: cb,
    width: { size: w, type: WidthType.DXA },
    shading: { fill: opts.fill || C.white, type: ShadingType.CLEAR },
    verticalAlign: VerticalAlign.CENTER,
    columnSpan: opts.cs || 1,
    children: [new Paragraph({
      alignment: opts.al || AlignmentType.LEFT,
      spacing: { before: 40, after: 40 },
      indent: { left: 80 },
      children: [new TextRun({
        text: t, size: opts.sz || 18, color: opts.fc || C.dark,
        font: "Microsoft YaHei", bold: opts.b || false
      })]
    })]
  });
}

// 多行单元格
function mC(lines, w, opts) {
  opts = opts || {};
  return new TableCell({
    borders: cb,
    width: { size: w, type: WidthType.DXA },
    shading: { fill: opts.fill || C.white, type: ShadingType.CLEAR },
    verticalAlign: VerticalAlign.TOP,
    children: lines.map(l => new Paragraph({
      spacing: { before: 25, after: 25 },
      indent: { left: 80 },
      children: [new TextRun({
        text: l, size: 18, color: opts.fc || C.dark,
        font: "Microsoft YaHei", bold: opts.b || false
      })]
    }))
  });
}

// 章节标题
function secT(t) {
  return new Paragraph({
    spacing: { before: 360, after: 200 },
    children: [new TextRun({
      text: "  " + t, bold: true, size: 28, color: C.primary, font: "Microsoft YaHei"
    })]
  });
}

// 小节标题
function subT(t) {
  return new Paragraph({
    spacing: { before: 240, after: 120 },
    children: [new TextRun({
      text: "  " + t, bold: true, size: 24, color: C.dark, font: "Microsoft YaHei"
    })]
  });
}

// 正文段落
function bT(t, opts) {
  opts = opts || {};
  return new Paragraph({
    alignment: opts.al || AlignmentType.LEFT,
    spacing: { before: 80, after: 80 },
    indent: { left: 200 },
    children: [new TextRun({
      text: t, size: 20, color: opts.fc || C.dark,
      font: "Microsoft YaHei", bold: opts.b || false
    })]
  });
}

// 提示框（金色左边框+浅黄背景）
function tipBox(title, lines) {
  return new Table({
    columnWidths: [9000],
    rows: [new TableRow({
      children: [new TableCell({
        borders: {
          top: { style: BorderStyle.SINGLE, size: 2, color: C.accent },
          bottom: { style: BorderStyle.SINGLE, size: 1, color: "E0D5B0" },
          left: { style: BorderStyle.SINGLE, size: 6, color: C.accent },
          right: { style: BorderStyle.SINGLE, size: 1, color: "E0D5B0" }
        },
        width: { size: 9000, type: WidthType.DXA },
        shading: { fill: C.warnBg, type: ShadingType.CLEAR },
        children: [
          new Paragraph({
            spacing: { before: 60, after: 40 }, indent: { left: 120 },
            children: [new TextRun({
              text: title, bold: true, size: 18, color: "856404", font: "Microsoft YaHei"
            })]
          }),
          ...lines.map(l => new Paragraph({
            spacing: { before: 20, after: 20 }, indent: { left: 120 },
            children: [new TextRun({
              text: l, size: 17, color: "856404", font: "Microsoft YaHei"
            })]
          }))
        ]
      })]
    })]
  });
}

// 案例框（蓝色左边框+浅蓝背景）
function caseBox(title, lines) {
  return new Table({
    columnWidths: [9000],
    rows: [new TableRow({
      children: [new TableCell({
        borders: {
          top: { style: BorderStyle.SINGLE, size: 2, color: "0D6EFD" },
          bottom: { style: BorderStyle.SINGLE, size: 1, color: "B6D4FE" },
          left: { style: BorderStyle.SINGLE, size: 6, color: "0D6EFD" },
          right: { style: BorderStyle.SINGLE, size: 1, color: "B6D4FE" }
        },
        width: { size: 9000, type: WidthType.DXA },
        shading: { fill: C.blueBg, type: ShadingType.CLEAR },
        children: [
          new Paragraph({
            spacing: { before: 60, after: 40 }, indent: { left: 120 },
            children: [new TextRun({
              text: title, bold: true, size: 18, color: "084298", font: "Microsoft YaHei"
            })]
          }),
          ...lines.map(l => new Paragraph({
            spacing: { before: 20, after: 20 }, indent: { left: 120 },
            children: [new TextRun({
              text: l, size: 17, color: "084298", font: "Microsoft YaHei"
            })]
          }))
        ]
      })]
    })]
  });
}

// 工具函数
function sp(n) { return new Paragraph({ spacing: { before: n || 120 }, children: [] }); }
function pb() { return new Paragraph({ children: [new PageBreak()] }); }
```

### 视觉设计规范

**颜色体系**（根据品牌调整主色）：

| 用途 | 色值 | 说明 |
|------|------|------|
| 品牌主色 | 按客户品牌 | 标题、强调 |
| 深色文字 | `1A1A1A` | 正文 |
| 灰色文字 | `555555` | 页眉页脚 |
| 交替行背景 | `FFF8F0` | 表格斑马纹 |
| 提示框背景 | `FFF3CD` | 金色系提示 |
| 成功/正确 | `D4EDDA` | 绿色系 |
| 警告/错误 | `F8D7DA` | 红色系 |
| 信息/案例 | `D6EAF8` | 蓝色系 |

**表格规范**：
- 表头：品牌主色背景 + 白色加粗文字，居中对齐
- 数据行：斑马纹交替（白色/浅暖色），左对齐，左缩进80
- 边框：`999999` 单线细边框
- 单元格内边距：spacing before/after 40，indent left 80
- **必须**同时设置 `columnWidths` 和每个 cell 的 `width`
- **必须**使用 `ShadingType.CLEAR`，不用 `ShadingType.SOLID`

**提示框/案例框**：
- 左边框加粗（size:6），其余边框细线
- 提示框：金色边框 `D4A017` + 浅黄背景 `FFF3CD` + 深黄文字 `856404`
- 案例框：蓝色边框 `0D6EFD` + 浅蓝背景 `D6EAF8` + 深蓝文字 `084298`

**页面设置**：
- 页边距：上下1440(1英寸)，左右1200
- 默认字体：`Microsoft YaHei`（中文文档）
- 页眉：右对齐，公司名+文档类型，16号灰色
- 页脚：居中，"第X页/共X页"格式

### 文档骨架模板

```javascript
const doc = new Document({
  styles: { default: { document: { run: { font: "Microsoft YaHei", size: 20 } } } },
  sections: [{
    properties: { page: { margin: { top: 1440, right: 1200, bottom: 1440, left: 1200 } } },
    headers: { default: new Header({ children: [new Paragraph({
      alignment: AlignmentType.RIGHT,
      children: [new TextRun({
        text: "公司名  |  文档类型", size: 16, color: C.gray, font: "Microsoft YaHei"
      })]
    })] }) },
    footers: { default: new Footer({ children: [new Paragraph({
      alignment: AlignmentType.CENTER,
      children: [
        new TextRun({ text: "第 ", size: 16, color: C.gray, font: "Microsoft YaHei" }),
        new TextRun({ children: [PageNumber.CURRENT], size: 16, color: C.gray, font: "Microsoft YaHei" }),
        new TextRun({ text: " 页 / 共 ", size: 16, color: C.gray, font: "Microsoft YaHei" }),
        new TextRun({ children: [PageNumber.TOTAL_PAGES], size: 16, color: C.gray, font: "Microsoft YaHei" }),
        new TextRun({ text: " 页", size: 16, color: C.gray, font: "Microsoft YaHei" })
      ]
    })] }) },
    children: children
  }]
});

Packer.toBuffer(doc).then(buf => {
  fs.writeFileSync("output.docx", buf);
  console.log("OK");
});
```

### 关键注意事项

1. **PageBreak必须包裹在Paragraph中**：`new Paragraph({children:[new PageBreak()]})`
2. **不要用 `\n` 换行**：用多个Paragraph代替
3. **列表必须用numbering config**：不要用Unicode符号模拟
4. **图片必须指定type参数**：`type: "png"` / `type: "jpg"`
5. **中文字体统一用 `Microsoft YaHei`**：每个TextRun都要显式指定font

## 餐饮文档类型适配

| 文档类型 | 主色建议 | 特殊要素 | 典型应用场景 |
|----------|----------|----------|--------------|
| SOP/流程标准 | 深红/深蓝 | 流程步骤表、权限表、奖罚表 | 出品标准、服务流程 |
| 培训手册 | 蓝色系 | 案例框、必须做vs不能做对照表 | 新员工培训、技能提升 |
| 制度文件 | 深蓝/黑 | 条款编号、签批栏 | 考勤制度、奖惩制度 |
| 运营报告 | 深蓝/绿 | 数据表格、结论框 | 月度经营分析、专项报告 |
| 绩效方案 | 深红/金 | KPI指标表、权重分配表 | 店长考核、全员绩效 |
| 客诉处理手册 | 橙/红 | 分级处理表、响应时限表 | 服务标准、危机处理 |