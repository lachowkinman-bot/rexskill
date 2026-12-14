const { Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, 
        Header, Footer, AlignmentType, HeadingLevel, BorderStyle, WidthType, 
        ShadingType, VerticalAlign, PageNumber, LevelFormat, ImageRun } = require('docx');
const fs = require('fs');

// MBB级别战略咨询报告模板
const doc = new Document({
  styles: {
    default: { 
      document: { 
        run: { font: "Microsoft YaHei", size: 22 } // 11pt 默认字体
      } 
    },
    paragraphStyles: [
      { 
        id: "Title", 
        name: "Title", 
        basedOn: "Normal",
        run: { size: 56, bold: true, color: "1A1A1A", font: "Microsoft YaHei" },
        paragraph: { spacing: { before: 400, after: 200 }, alignment: AlignmentType.CENTER } 
      },
      { 
        id: "Heading1", 
        name: "Heading 1", 
        basedOn: "Normal", 
        next: "Normal", 
        quickFormat: true,
        run: { size: 36, bold: true, color: "003366", font: "Microsoft YaHei" },
        paragraph: { spacing: { before: 480, after: 240 }, outlineLevel: 0 } 
      },
      { 
        id: "Heading2", 
        name: "Heading 2", 
        basedOn: "Normal", 
        next: "Normal", 
        quickFormat: true,
        run: { size: 28, bold: true, color: "004080", font: "Microsoft YaHei" },
        paragraph: { spacing: { before: 360, after: 180 }, outlineLevel: 1 } 
      },
      { 
        id: "Heading3", 
        name: "Heading 3", 
        basedOn: "Normal", 
        next: "Normal", 
        quickFormat: true,
        run: { size: 24, bold: true, color: "0059B3", font: "Microsoft YaHei" },
        paragraph: { spacing: { before: 280, after: 140 }, outlineLevel: 2 } 
      },
      {
        id: "ExecutiveSummary",
        name: "Executive Summary",
        basedOn: "Normal",
        run: { size: 22, color: "333333", font: "Microsoft YaHei" },
        paragraph: { spacing: { before: 120, after: 120 }, indent: { left: 360, right: 360 } }
      },
      {
        id: "KeyFinding",
        name: "Key Finding",
        basedOn: "Normal",
        run: { size: 22, bold: true, color: "003366", font: "Microsoft YaHei" },
        paragraph: { spacing: { before: 200, after: 100 } }
      },
      {
        id: "ChartTitle",
        name: "Chart Title",
        basedOn: "Normal",
        run: { size: 20, bold: true, color: "666666", font: "Microsoft YaHei" },
        paragraph: { spacing: { before: 200, after: 100 }, alignment: AlignmentType.CENTER }
      },
      {
        id: "SourceNote",
        name: "Source Note",
        basedOn: "Normal",
        run: { size: 18, italics: true, color: "999999", font: "Microsoft YaHei" },
        paragraph: { spacing: { before: 60, after: 120 } }
      }
    ]
  },
  numbering: {
    config: [
      { 
        reference: "bullet-list",
        levels: [{ 
          level: 0, 
          format: LevelFormat.BULLET, 
          text: "•", 
          alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 720, hanging: 360 } } } 
        }] 
      },
      { 
        reference: "numbered-list",
        levels: [{ 
          level: 0, 
          format: LevelFormat.DECIMAL, 
          text: "%1.", 
          alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 720, hanging: 360 } } } 
        }] 
      }
    ]
  },
  sections: [{
    properties: { 
      page: { 
        margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 }
      } 
    },
    headers: {
      default: new Header({ 
        children: [
          new Paragraph({ 
            alignment: AlignmentType.RIGHT,
            children: [
              new TextRun({ text: "CONFIDENTIAL", size: 18, color: "999999", bold: true }),
              new TextRun({ text: "  |  ", size: 18, color: "999999" }),
              new TextRun({ text: "战略咨询分析报告", size: 18, color: "666666" })
            ]
          })
        ] 
      })
    },
    footers: {
      default: new Footer({ 
        children: [
          new Paragraph({ 
            alignment: AlignmentType.CENTER,
            children: [
              new TextRun({ text: "— ", size: 18, color: "999999" }), 
              new TextRun({ children: [PageNumber.CURRENT], size: 18, color: "666666" }), 
              new TextRun({ text: " —", size: 18, color: "999999" })
            ]
          })
        ] 
      })
    },
    children: [
      // ========== 封面页 ==========
      new Paragraph({ 
        heading: HeadingLevel.TITLE, 
        children: [new TextRun("战略咨询分析报告")] 
      }),
      new Paragraph({ 
        alignment: AlignmentType.CENTER,
        spacing: { before: 200, after: 400 },
        children: [new TextRun({ text: "[客户名称] 战略规划与转型建议", size: 32, color: "003366", bold: true })] 
      }),
      
      // 分隔线
      new Paragraph({
        border: {
          bottom: { color: "003366", space: 1, style: BorderStyle.SINGLE, size: 12 }
        },
        spacing: { before: 600, after: 600 }
      }),
      
      new Paragraph({ 
        alignment: AlignmentType.CENTER,
        spacing: { before: 400 },
        children: [new TextRun({ text: "行业：[目标行业]", size: 24, color: "333333" })] 
      }),
      new Paragraph({ 
        alignment: AlignmentType.CENTER,
        spacing: { before: 200 },
        children: [new TextRun({ text: "日期：[报告日期]", size: 22, color: "666666" })] 
      }),
      new Paragraph({ 
        alignment: AlignmentType.CENTER,
        spacing: { before: 200 },
        children: [new TextRun({ text: "版本：V1.0", size: 22, color: "666666" })] 
      }),
      
      // 保密声明
      new Paragraph({ 
        alignment: AlignmentType.CENTER,
        spacing: { before: 800 },
        children: [new TextRun({ text: "本报告仅供内部使用，未经许可不得对外披露", size: 18, color: "999999", italics: true })] 
      }),

      // ========== 执行摘要 ==========
      new Paragraph({ 
        pageBreakBefore: true,
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("执行摘要")] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        shading: { fill: "F5F5F5" },
        indent: { left: 200, right: 200 },
        children: [new TextRun({ 
          text: "本报告基于深入的行业研究和企业诊断，为客户提供全面的战略分析和转型建议。核心发现包括：", 
          size: 22, color: "333333" 
        })] 
      }),
      
      // 关键发现
      new Paragraph({ 
        spacing: { before: 300 },
        style: "KeyFinding",
        children: [new TextRun("核心发现")] 
      }),
      
      new Paragraph({ 
        numbering: { reference: "bullet-list", level: 0 },
        children: [new TextRun({ text: "[关键发现1：市场机会或威胁的描述]", size: 22 })] 
      }),
      new Paragraph({ 
        numbering: { reference: "bullet-list", level: 0 },
        children: [new TextRun({ text: "[关键发现2：竞争态势的洞察]", size: 22 })] 
      }),
      new Paragraph({ 
        numbering: { reference: "bullet-list", level: 0 },
        children: [new TextRun({ text: "[关键发现3：企业内部能力的评估]", size: 22 })] 
      }),
      
      // 战略建议摘要
      new Paragraph({ 
        spacing: { before: 300 },
        style: "KeyFinding",
        children: [new TextRun("战略建议摘要")] 
      }),
      
      new Paragraph({ 
        numbering: { reference: "numbered-list", level: 0 },
        children: [new TextRun({ text: "[战略建议1：一句话概括]", size: 22, bold: true })] 
      }),
      new Paragraph({ 
        indent: { left: 720 },
        children: [new TextRun({ text: "详细说明：...", size: 22 })] 
      }),
      new Paragraph({ 
        numbering: { reference: "numbered-list", level: 0 },
        children: [new TextRun({ text: "[战略建议2：一句话概括]", size: 22, bold: true })] 
      }),
      new Paragraph({ 
        indent: { left: 720 },
        children: [new TextRun({ text: "详细说明：...", size: 22 })] 
      }),
      
      // 预期效果
      new Paragraph({ 
        spacing: { before: 300 },
        style: "KeyFinding",
        children: [new TextRun("预期效果")] 
      }),
      
      new Paragraph({ 
        children: [new TextRun({ text: "实施本报告建议的战略举措，预计在3年内实现：", size: 22 })] 
      }),
      new Paragraph({ 
        numbering: { reference: "bullet-list", level: 0 },
        children: [new TextRun({ text: "收入增长 [X]%", size: 22 })] 
      }),
      new Paragraph({ 
        numbering: { reference: "bullet-list", level: 0 },
        children: [new TextRun({ text: "利润率提升 [X] 个百分点", size: 22 })] 
      }),
      new Paragraph({ 
        numbering: { reference: "bullet-list", level: 0 },
        children: [new TextRun({ text: "市场份额提升至 [X]%", size: 22 })] 
      }),

      // ========== 目录 ==========
      new Paragraph({ 
        pageBreakBefore: true,
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("目录")] 
      }),
      
      new Paragraph({ 
        spacing: { before: 300 },
        children: [new TextRun({ text: "一、行业分析", size: 24, bold: true, color: "003366" })] 
      }),
      new Paragraph({ 
        indent: { left: 400 },
        children: [new TextRun({ text: "1.1 市场规模与趋势", size: 22 })] 
      }),
      new Paragraph({ 
        indent: { left: 400 },
        children: [new TextRun({ text: "1.2 竞争格局分析", size: 22 })] 
      }),
      new Paragraph({ 
        indent: { left: 400 },
        children: [new TextRun({ text: "1.3 关键成功因素", size: 22 })] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200 },
        children: [new TextRun({ text: "二、企业诊断", size: 24, bold: true, color: "003366" })] 
      }),
      new Paragraph({ 
        indent: { left: 400 },
        children: [new TextRun({ text: "2.1 现状评估", size: 22 })] 
      }),
      new Paragraph({ 
        indent: { left: 400 },
        children: [new TextRun({ text: "2.2 SWOT分析", size: 22 })] 
      }),
      new Paragraph({ 
        indent: { left: 400 },
        children: [new TextRun({ text: "2.3 核心问题识别", size: 22 })] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200 },
        children: [new TextRun({ text: "三、战略规划", size: 24, bold: true, color: "003366" })] 
      }),
      new Paragraph({ 
        indent: { left: 400 },
        children: [new TextRun({ text: "3.1 战略定位", size: 22 })] 
      }),
      new Paragraph({ 
        indent: { left: 400 },
        children: [new TextRun({ text: "3.2 战略目标", size: 22 })] 
      }),
      new Paragraph({ 
        indent: { left: 400 },
        children: [new TextRun({ text: "3.3 竞争策略", size: 22 })] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200 },
        children: [new TextRun({ text: "四、实施路径", size: 24, bold: true, color: "003366" })] 
      }),
      new Paragraph({ 
        indent: { left: 400 },
        children: [new TextRun({ text: "4.1 关键举措", size: 22 })] 
      }),
      new Paragraph({ 
        indent: { left: 400 },
        children: [new TextRun({ text: "4.2 实施计划", size: 22 })] 
      }),
      new Paragraph({ 
        indent: { left: 400 },
        children: [new TextRun({ text: "4.3 资源配置", size: 22 })] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200 },
        children: [new TextRun({ text: "五、风险与对策", size: 24, bold: true, color: "003366" })] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200 },
        children: [new TextRun({ text: "附录", size: 24, bold: true, color: "003366" })] 
      }),

      // ========== 第一章：行业分析 ==========
      new Paragraph({ 
        pageBreakBefore: true,
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("一、行业分析")] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun({ 
          text: "本章深入分析[目标行业]的市场规模、发展趋势、竞争格局和关键成功因素，为后续战略规划提供基础。", 
          size: 22, color: "333333" 
        })] 
      }),
      
      // 1.1 市场规模
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("1.1 市场规模与趋势")] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200 },
        heading: HeadingLevel.HEADING_3, 
        children: [new TextRun("1.1.1 市场规模")] 
      }),
      
      new Paragraph({ 
        children: [new TextRun({ text: "[目标行业]市场规模持续增长，2024年市场规模达到[X]亿元，同比增长[X]%。", size: 22 })] 
      }),
      
      // 市场规模表格
      new Paragraph({ 
        spacing: { before: 200 },
        style: "ChartTitle",
        children: [new TextRun("表1-1：[目标行业]市场规模")] 
      }),
      
      new Table({
        width: { size: 100, type: WidthType.PERCENTAGE },
        rows: [
          new TableRow({
            children: [
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "年份", bold: true, size: 20 })] })],
                shading: { fill: "003366" },
                verticalAlign: VerticalAlign.CENTER
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "市场规模（亿元）", bold: true, size: 20 })] })],
                shading: { fill: "003366" },
                verticalAlign: VerticalAlign.CENTER
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "同比增长", bold: true, size: 20 })] })],
                shading: { fill: "003366" },
                verticalAlign: VerticalAlign.CENTER
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "渗透率", bold: true, size: 20 })] })],
                shading: { fill: "003366" },
                verticalAlign: VerticalAlign.CENTER
              })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "2022", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "2023", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "2024", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "2025E", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[预测]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[预测]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[预测]", size: 20 })] })] })
            ]
          })
        ]
      }),
      
      new Paragraph({ 
        style: "SourceNote",
        children: [new TextRun({ text: "数据来源：[具体数据来源]，注：E表示预测值", size: 18 })] 
      }),
      
      // 1.2 竞争格局
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("1.2 竞争格局分析")] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200 },
        heading: HeadingLevel.HEADING_3, 
        children: [new TextRun("1.2.1 波特五力分析")] 
      }),
      
      new Paragraph({ 
        children: [new TextRun({ text: "通过波特五力模型分析，[目标行业]的竞争格局呈现以下特征：", size: 22 })] 
      }),
      
      // 五力分析表格
      new Table({
        width: { size: 100, type: WidthType.PERCENTAGE },
        rows: [
          new TableRow({
            children: [
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "竞争力量", bold: true, size: 20 })] })],
                shading: { fill: "003366" },
                width: { size: 25, type: WidthType.PERCENTAGE }
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "强度", bold: true, size: 20 })] })],
                shading: { fill: "003366" },
                width: { size: 15, type: WidthType.PERCENTAGE }
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "关键驱动因素", bold: true, size: 20 })] })],
                shading: { fill: "003366" },
                width: { size: 35, type: WidthType.PERCENTAGE }
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "战略启示", bold: true, size: 20 })] })],
                shading: { fill: "003366" },
                width: { size: 25, type: WidthType.PERCENTAGE }
              })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "供应商议价能力", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[高/中/低]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[分析]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[启示]", size: 20 })] })] })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "购买者议价能力", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[高/中/低]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[分析]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[启示]", size: 20 })] })] })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "新进入者威胁", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[高/中/低]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[分析]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[启示]", size: 20 })] })] })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "替代品威胁", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[高/中/低]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[分析]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[启示]", size: 20 })] })] })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "行业内竞争", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[高/中/低]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[分析]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[启示]", size: 20 })] })] })
            ]
          })
        ]
      }),

      // ========== 第二章：企业诊断 ==========
      new Paragraph({ 
        pageBreakBefore: true,
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("二、企业诊断")] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun({ 
          text: "本章对客户企业进行全面的诊断分析，识别核心优势和关键问题，为战略规划提供依据。", 
          size: 22, color: "333333" 
        })] 
      }),
      
      // 2.1 现状评估
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("2.1 现状评估")] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200 },
        heading: HeadingLevel.HEADING_3, 
        children: [new TextRun("2.1.1 财务表现")] 
      }),
      
      new Paragraph({ 
        children: [new TextRun({ text: "客户企业近三年的财务表现如下：", size: 22 })] 
      }),
      
      // 财务数据表格
      new Table({
        width: { size: 100, type: WidthType.PERCENTAGE },
        rows: [
          new TableRow({
            children: [
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "指标", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "2022年", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "2023年", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "2024年", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "行业平均", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "营业收入（亿元）", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "毛利率", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "净利率", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] })
            ]
          })
        ]
      }),

      // 2.2 SWOT分析
      new Paragraph({ 
        pageBreakBefore: true,
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("2.2 SWOT分析")] 
      }),
      
      new Paragraph({ 
        children: [new TextRun({ text: "基于深入调研和分析，我们识别了客户企业的优势、劣势、机会和威胁：", size: 22 })] 
      }),
      
      // SWOT表格
      new Table({
        width: { size: 100, type: WidthType.PERCENTAGE },
        rows: [
          new TableRow({
            children: [
              new TableCell({ 
                children: [
                  new Paragraph({ 
                    alignment: AlignmentType.CENTER,
                    children: [new TextRun({ text: "优势 (Strengths)", bold: true, size: 22, color: "2E7D32" })] 
                  })
                ],
                shading: { fill: "E8F5E9" },
                width: { size: 50, type: WidthType.PERCENTAGE }
              }),
              new TableCell({ 
                children: [
                  new Paragraph({ 
                    alignment: AlignmentType.CENTER,
                    children: [new TextRun({ text: "劣势 (Weaknesses)", bold: true, size: 22, color: "C62828" })] 
                  })
                ],
                shading: { fill: "FFEBEE" },
                width: { size: 50, type: WidthType.PERCENTAGE }
              })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ 
                children: [
                  new Paragraph({ children: [new TextRun({ text: "S1: [优势1]", size: 20 })] }),
                  new Paragraph({ children: [new TextRun({ text: "S2: [优势2]", size: 20 })] }),
                  new Paragraph({ children: [new TextRun({ text: "S3: [优势3]", size: 20 })] })
                ],
                width: { size: 50, type: WidthType.PERCENTAGE }
              }),
              new TableCell({ 
                children: [
                  new Paragraph({ children: [new TextRun({ text: "W1: [劣势1]", size: 20 })] }),
                  new Paragraph({ children: [new TextRun({ text: "W2: [劣势2]", size: 20 })] }),
                  new Paragraph({ children: [new TextRun({ text: "W3: [劣势3]", size: 20 })] })
                ],
                width: { size: 50, type: WidthType.PERCENTAGE }
              })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ 
                children: [
                  new Paragraph({ 
                    alignment: AlignmentType.CENTER,
                    children: [new TextRun({ text: "机会 (Opportunities)", bold: true, size: 22, color: "1565C0" })] 
                  })
                ],
                shading: { fill: "E3F2FD" },
                width: { size: 50, type: WidthType.PERCENTAGE }
              }),
              new TableCell({ 
                children: [
                  new Paragraph({ 
                    alignment: AlignmentType.CENTER,
                    children: [new TextRun({ text: "威胁 (Threats)", bold: true, size: 22, color: "EF6C00" })] 
                  })
                ],
                shading: { fill: "FFF3E0" },
                width: { size: 50, type: WidthType.PERCENTAGE }
              })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ 
                children: [
                  new Paragraph({ children: [new TextRun({ text: "O1: [机会1]", size: 20 })] }),
                  new Paragraph({ children: [new TextRun({ text: "O2: [机会2]", size: 20 })] }),
                  new Paragraph({ children: [new TextRun({ text: "O3: [机会3]", size: 20 })] })
                ],
                width: { size: 50, type: WidthType.PERCENTAGE }
              }),
              new TableCell({ 
                children: [
                  new Paragraph({ children: [new TextRun({ text: "T1: [威胁1]", size: 20 })] }),
                  new Paragraph({ children: [new TextRun({ text: "T2: [威胁2]", size: 20 })] }),
                  new Paragraph({ children: [new TextRun({ text: "T3: [威胁3]", size: 20 })] })
                ],
                width: { size: 50, type: WidthType.PERCENTAGE }
              })
            ]
          })
        ]
      }),

      // ========== 第三章：战略规划 ==========
      new Paragraph({ 
        pageBreakBefore: true,
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("三、战略规划")] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun({ 
          text: "基于行业分析和企业诊断，我们为客户制定了清晰的战略规划和实施路径。", 
          size: 22, color: "333333" 
        })] 
      }),
      
      // 3.1 战略定位
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("3.1 战略定位")] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200 },
        shading: { fill: "F5F5F5" },
        indent: { left: 200, right: 200 },
        children: [new TextRun({ 
          text: "战略愿景：成为[目标领域]的领导者，为客户创造[核心价值]", 
          size: 24, bold: true, color: "003366" 
        })] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200 },
        children: [new TextRun({ text: "战略定位说明：", size: 22, bold: true })] 
      }),
      
      new Paragraph({ 
        children: [new TextRun({ text: "[详细阐述战略定位，包括目标客户、价值主张、差异化优势等]", size: 22 })] 
      }),

      // 3.2 战略目标
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("3.2 战略目标")] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200 },
        heading: HeadingLevel.HEADING_3, 
        children: [new TextRun("3.2.1 财务目标")] 
      }),
      
      new Table({
        width: { size: 100, type: WidthType.PERCENTAGE },
        rows: [
          new TableRow({
            children: [
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "指标", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "当前值", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "1年目标", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "3年目标", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "营业收入", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[目标]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[目标]", size: 20 })] })] })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "毛利率", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[目标]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[目标]", size: 20 })] })] })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "净利率", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[数据]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[目标]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[目标]", size: 20 })] })] })
            ]
          })
        ]
      }),

      // ========== 第四章：实施路径 ==========
      new Paragraph({ 
        pageBreakBefore: true,
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("四、实施路径")] 
      }),
      
      // 4.1 关键举措
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("4.1 关键举措")] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200 },
        heading: HeadingLevel.HEADING_3, 
        children: [new TextRun("举措一：[举措名称]")] 
      }),
      
      new Paragraph({ 
        children: [new TextRun({ text: "目标：", size: 22, bold: true })] 
      }),
      new Paragraph({ 
        children: [new TextRun({ text: "[具体目标描述]", size: 22 })] 
      }),
      
      new Paragraph({ 
        spacing: { before: 150 },
        children: [new TextRun({ text: "具体行动：", size: 22, bold: true })] 
      }),
      new Paragraph({ 
        numbering: { reference: "numbered-list", level: 0 },
        children: [new TextRun({ text: "[行动1]", size: 22 })] 
      }),
      new Paragraph({ 
        numbering: { reference: "numbered-list", level: 0 },
        children: [new TextRun({ text: "[行动2]", size: 22 })] 
      }),
      new Paragraph({ 
        numbering: { reference: "numbered-list", level: 0 },
        children: [new TextRun({ text: "[行动3]", size: 22 })] 
      }),
      
      new Paragraph({ 
        spacing: { before: 150 },
        children: [new TextRun({ text: "资源需求：", size: 22, bold: true })] 
      }),
      new Paragraph({ 
        children: [new TextRun({ text: "人力：[需求]  资金：[需求]  时间：[周期]", size: 22 })] 
      }),
      
      new Paragraph({ 
        spacing: { before: 150 },
        children: [new TextRun({ text: "预期效果：", size: 22, bold: true })] 
      }),
      new Paragraph({ 
        children: [new TextRun({ text: "[量化效果描述]", size: 22 })] 
      }),

      // 4.2 实施计划
      new Paragraph({ 
        pageBreakBefore: true,
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("4.2 实施计划")] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200 },
        children: [new TextRun({ text: "战略实施分为三个阶段：", size: 22 })] 
      }),
      
      // 阶段表格
      new Table({
        width: { size: 100, type: WidthType.PERCENTAGE },
        rows: [
          new TableRow({
            children: [
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "阶段", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "时间", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "重点任务", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "里程碑", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "第一阶段\n基础建设", size: 20, bold: true })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "0-6个月", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[任务描述]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[里程碑]", size: 20 })] })] })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "第二阶段\n能力提升", size: 20, bold: true })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "6-18个月", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[任务描述]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[里程碑]", size: 20 })] })] })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "第三阶段\n规模扩张", size: 20, bold: true })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "18-36个月", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[任务描述]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[里程碑]", size: 20 })] })] })
            ]
          })
        ]
      }),

      // ========== 第五章：风险与对策 ==========
      new Paragraph({ 
        pageBreakBefore: true,
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("五、风险与对策")] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun({ 
          text: "战略实施过程中可能面临以下主要风险，需要提前识别并制定应对措施。", 
          size: 22, color: "333333" 
        })] 
      }),
      
      // 风险表格
      new Table({
        width: { size: 100, type: WidthType.PERCENTAGE },
        rows: [
          new TableRow({
            children: [
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "风险类别", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "风险描述", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "可能性", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "影响程度", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              }),
              new TableCell({ 
                children: [new Paragraph({ children: [new TextRun({ text: "应对措施", bold: true, size: 20 })] })],
                shading: { fill: "003366" }
              })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "市场风险", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[描述]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[高/中/低]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[高/中/低]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[措施]", size: 20 })] })] })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "竞争风险", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[描述]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[高/中/低]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[高/中/低]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[措施]", size: 20 })] })] })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "执行风险", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[描述]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[高/中/低]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[高/中/低]", size: 20 })] })] }),
              new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: "[措施]", size: 20 })] })] })
            ]
          })
        ]
      }),

      // ========== 附录 ==========
      new Paragraph({ 
        pageBreakBefore: true,
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("附录")] 
      }),
      
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("附录A：数据来源")] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200 },
        children: [new TextRun({ text: "本报告数据主要来源于以下渠道：", size: 22 })] 
      }),
      
      new Paragraph({ 
        numbering: { reference: "numbered-list", level: 0 },
        children: [new TextRun({ text: "[数据来源1]", size: 22 })] 
      }),
      new Paragraph({ 
        numbering: { reference: "numbered-list", level: 0 },
        children: [new TextRun({ text: "[数据来源2]", size: 22 })] 
      }),
      new Paragraph({ 
        numbering: { reference: "numbered-list", level: 0 },
        children: [new TextRun({ text: "[数据来源3]", size: 22 })] 
      }),
      
      new Paragraph({ 
        spacing: { before: 400 },
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("附录B：分析团队")] 
      }),
      
      new Paragraph({ 
        spacing: { before: 200 },
        children: [new TextRun({ text: "项目经理：[姓名]", size: 22 })] 
      }),
      new Paragraph({ 
        children: [new TextRun({ text: "行业专家：[姓名]", size: 22 })] 
      }),
      new Paragraph({ 
        children: [new TextRun({ text: "数据分析：[姓名]", size: 22 })] 
      }),
      new Paragraph({ 
        children: [new TextRun({ text: "报告撰写：[姓名]", size: 22 })] 
      }),
      
      // 结束页
      new Paragraph({ 
        pageBreakBefore: true,
        alignment: AlignmentType.CENTER,
        spacing: { before: 3000 },
        children: [new TextRun({ text: "— 报告结束 —", size: 24, color: "999999" })] 
      })
    ]
  }]
});

// 保存文档
Packer.toBuffer(doc).then(buffer => {
  fs.writeFileSync("word_report_template_mbb.docx", buffer);
  console.log("MBB级别Word报告模板已生成：word_report_template_mbb.docx");
}).catch(err => {
  console.error("Word报告模板生成失败:", err);
  process.exitCode = 1;
});
