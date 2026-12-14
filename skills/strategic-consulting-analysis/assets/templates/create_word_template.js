const { Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, 
        Header, Footer, AlignmentType, HeadingLevel, BorderStyle, WidthType, 
        ShadingType, VerticalAlign, PageNumber, LevelFormat } = require('docx');
const fs = require('fs');

// 创建战略咨询分析报告模板
const doc = new Document({
  styles: {
    default: { 
      document: { 
        run: { font: "Microsoft YaHei", size: 24 } // 12pt 默认字体
      } 
    },
    paragraphStyles: [
      { 
        id: "Title", 
        name: "Title", 
        basedOn: "Normal",
        run: { size: 56, bold: true, color: "1F4E79", font: "Microsoft YaHei" },
        paragraph: { spacing: { before: 240, after: 120 }, alignment: AlignmentType.CENTER } 
      },
      { 
        id: "Heading1", 
        name: "Heading 1", 
        basedOn: "Normal", 
        next: "Normal", 
        quickFormat: true,
        run: { size: 36, bold: true, color: "1F4E79", font: "Microsoft YaHei" },
        paragraph: { spacing: { before: 360, after: 180 }, outlineLevel: 0 } 
      },
      { 
        id: "Heading2", 
        name: "Heading 2", 
        basedOn: "Normal", 
        next: "Normal", 
        quickFormat: true,
        run: { size: 28, bold: true, color: "2E75B6", font: "Microsoft YaHei" },
        paragraph: { spacing: { before: 240, after: 120 }, outlineLevel: 1 } 
      },
      { 
        id: "Heading3", 
        name: "Heading 3", 
        basedOn: "Normal", 
        next: "Normal", 
        quickFormat: true,
        run: { size: 24, bold: true, color: "5B9BD5", font: "Microsoft YaHei" },
        paragraph: { spacing: { before: 180, after: 100 }, outlineLevel: 2 } 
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
        children: [new Paragraph({ 
          alignment: AlignmentType.RIGHT,
          children: [new TextRun({ text: "战略咨询分析报告", size: 20, color: "808080" })]
        })] 
      })
    },
    footers: {
      default: new Footer({ 
        children: [new Paragraph({ 
          alignment: AlignmentType.CENTER,
          children: [
            new TextRun({ text: "第 ", size: 20 }), 
            new TextRun({ children: [PageNumber.CURRENT], size: 20 }), 
            new TextRun({ text: " 页 / 共 ", size: 20 }), 
            new TextRun({ children: [PageNumber.TOTAL_PAGES], size: 20 }),
            new TextRun({ text: " 页", size: 20 })
          ]
        })] 
      })
    },
    children: [
      // 封面标题
      new Paragraph({ 
        heading: HeadingLevel.TITLE, 
        children: [new TextRun("战略咨询分析报告")] 
      }),
      new Paragraph({ 
        alignment: AlignmentType.CENTER,
        spacing: { before: 400, after: 200 },
        children: [new TextRun({ text: "[报告副标题]", size: 32, color: "666666" })] 
      }),
      new Paragraph({ 
        alignment: AlignmentType.CENTER,
        spacing: { before: 600 },
        children: [new TextRun({ text: "行业：[目标行业]", size: 24 })] 
      }),
      new Paragraph({ 
        alignment: AlignmentType.CENTER,
        spacing: { before: 200 },
        children: [new TextRun({ text: "企业：[目标企业]", size: 24 })] 
      }),
      new Paragraph({ 
        alignment: AlignmentType.CENTER,
        spacing: { before: 200 },
        children: [new TextRun({ text: "报告日期：[日期]", size: 24 })] 
      }),
      new Paragraph({ 
        alignment: AlignmentType.CENTER,
        spacing: { before: 200 },
        children: [new TextRun({ text: "报告版本：[版本号]", size: 24 })] 
      }),

      // 分页
      new Paragraph({ 
        pageBreakBefore: true,
        children: [] 
      }),

      // 目录
      new Paragraph({ 
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("目录")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun({ text: "（目录将根据实际内容自动生成）", italics: true, color: "808080" })] 
      }),

      // 分页
      new Paragraph({ 
        pageBreakBefore: true,
        children: [] 
      }),

      // 执行摘要
      new Paragraph({ 
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("一、执行摘要")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[执行摘要内容：简要概述报告的核心发现、关键结论和战略建议，控制在1页以内]")] 
      }),

      // 分页
      new Paragraph({ 
        pageBreakBefore: true,
        children: [] 
      }),

      // 行业分析
      new Paragraph({ 
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("二、行业分析")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("2.1 行业概况")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[行业规模、增长率、发展阶段等基本信息]")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("2.2 市场结构")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[市场集中度、竞争格局、细分市场分析]")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("2.3 发展趋势")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[行业发展趋势、技术变革、消费趋势等]")] 
      }),

      // 分页
      new Paragraph({ 
        pageBreakBefore: true,
        children: [] 
      }),

      // 竞争分析
      new Paragraph({ 
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("三、竞争分析")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("3.1 波特五力分析")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[供应商议价能力、购买者议价能力、新进入者威胁、替代品威胁、行业内竞争]")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("3.2 主要竞争对手")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[主要竞争对手分析、竞争策略对比]")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("3.3 竞争格局总结")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[竞争态势总结、竞争优势来源]")] 
      }),

      // 分页
      new Paragraph({ 
        pageBreakBefore: true,
        children: [] 
      }),

      // 企业分析
      new Paragraph({ 
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("四、企业分析")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("4.1 SWOT分析")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[优势、劣势、机会、威胁分析]")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("4.2 价值链分析")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[企业内部价值链分析、成本结构、价值创造]")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("4.3 商业模式分析")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[商业模式画布分析]")] 
      }),

      // 分页
      new Paragraph({ 
        pageBreakBefore: true,
        children: [] 
      }),

      // 战略规划
      new Paragraph({ 
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("五、战略规划")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("5.1 战略定位")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[企业的战略定位、差异化策略]")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("5.2 战略目标")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[短期、中期、长期战略目标]")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("5.3 战略举措")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[关键战略举措、行动计划]")] 
      }),

      // 分页
      new Paragraph({ 
        pageBreakBefore: true,
        children: [] 
      }),

      // 战略解码
      new Paragraph({ 
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("六、战略解码")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("6.1 平衡计分卡")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[财务维度、客户维度、内部流程维度、学习与成长维度的KPI设计]")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("6.2 战略地图")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[战略目标之间的因果关系图]")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("6.3 行动计划")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[具体的行动计划、时间表、责任人、资源需求]")] 
      }),

      // 分页
      new Paragraph({ 
        pageBreakBefore: true,
        children: [] 
      }),

      // 风险与对策
      new Paragraph({ 
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("七、风险与对策")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[主要风险识别、风险评估、应对策略]")] 
      }),

      // 分页
      new Paragraph({ 
        pageBreakBefore: true,
        children: [] 
      }),

      // 结论与建议
      new Paragraph({ 
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("八、结论与建议")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[核心结论、关键建议、下一步行动]")] 
      }),

      // 分页
      new Paragraph({ 
        pageBreakBefore: true,
        children: [] 
      }),

      // 附录
      new Paragraph({ 
        heading: HeadingLevel.HEADING_1, 
        children: [new TextRun("附录")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("附录A：数据来源")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[报告中使用的数据来源说明]")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("附录B：分析方法")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[使用的分析方法和工具说明]")] 
      }),
      new Paragraph({ 
        heading: HeadingLevel.HEADING_2, 
        children: [new TextRun("附录C：详细数据")] 
      }),
      new Paragraph({ 
        spacing: { before: 200, after: 200 },
        children: [new TextRun("[详细的数据表格和图表]")] 
      })
    ]
  }]
});

// 保存文档
Packer.toBuffer(doc).then(buffer => {
  fs.writeFileSync("word_report_template.docx", buffer);
  console.log("Word报告模板已生成：word_report_template.docx");
}).catch(err => {
  console.error("Word报告模板生成失败:", err);
  process.exitCode = 1;
});
