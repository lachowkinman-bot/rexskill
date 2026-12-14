/**
 * 战略咨询报告生成器
 * 自动生成高质量的Word、PPT、Excel报告
 */

const { Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
        Header, Footer, AlignmentType, HeadingLevel, BorderStyle, WidthType,
        ShadingType, VerticalAlign, PageNumber, LevelFormat, ImageRun,
        SectionType, PageOrientation } = require('docx');
const pptxgen = require('pptxgenjs');
const fs = require('fs');
const path = require('path');

// MBB配色方案
const COLORS = {
    primary: '003366',      // 深蓝
    secondary: '004080',    // 中蓝
    accent: '0059B3',       // 浅蓝
    text: '333333',         // 深灰
    light: 'F5F5F5',        // 浅灰
    white: 'FFFFFF',
    success: '2E7D32',      // 绿色
    warning: 'EF6C00',      // 橙色
    danger: 'C62828',       // 红色
    chart: ['003366', '004080', '0059B3', '1976D2', '2196F3', '42A5F5', '64B5F6', '90CAF9']
};

/**
 * 生成Word战略分析报告
 * @param {Object} data - 报告数据
 * @param {string} outputPath - 输出路径
 */
async function generateWordReport(data, outputPath) {
    const doc = new Document({
        styles: {
            default: {
                document: {
                    run: { font: "Microsoft YaHei", size: 22 }
                }
            },
            paragraphStyles: [
                {
                    id: "Title",
                    name: "Title",
                    basedOn: "Normal",
                    run: { size: 56, bold: true, color: COLORS.primary, font: "Microsoft YaHei" },
                    paragraph: { spacing: { before: 400, after: 200 }, alignment: AlignmentType.CENTER }
                },
                {
                    id: "Heading1",
                    name: "Heading 1",
                    basedOn: "Normal",
                    next: "Normal",
                    quickFormat: true,
                    run: { size: 36, bold: true, color: COLORS.primary, font: "Microsoft YaHei" },
                    paragraph: { spacing: { before: 480, after: 240 }, outlineLevel: 0 }
                },
                {
                    id: "Heading2",
                    name: "Heading 2",
                    basedOn: "Normal",
                    next: "Normal",
                    quickFormat: true,
                    run: { size: 28, bold: true, color: COLORS.secondary, font: "Microsoft YaHei" },
                    paragraph: { spacing: { before: 360, after: 180 }, outlineLevel: 1 }
                },
                {
                    id: "Heading3",
                    name: "Heading 3",
                    basedOn: "Normal",
                    next: "Normal",
                    quickFormat: true,
                    run: { size: 24, bold: true, color: COLORS.accent, font: "Microsoft YaHei" },
                    paragraph: { spacing: { before: 280, after: 140 }, outlineLevel: 2 }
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
                                new TextRun({ text: data.reportTitle || "战略咨询分析报告", size: 18, color: "666666" })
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
            children: generateWordContent(data)
        }]
    });

    const buffer = await Packer.toBuffer(doc);
    fs.writeFileSync(outputPath, buffer);
    console.log(`Word报告已生成: ${outputPath}`);
}

/**
 * 生成Word文档内容
 */
function generateWordContent(data) {
    const children = [];

    // 封面
    children.push(
        new Paragraph({
            heading: HeadingLevel.TITLE,
            children: [new TextRun(data.reportTitle || "战略咨询分析报告")]
        }),
        new Paragraph({
            alignment: AlignmentType.CENTER,
            spacing: { before: 200, after: 400 },
            children: [new TextRun({
                text: data.subtitle || `${data.clientName || '[客户名称]'} 战略规划与转型建议`,
                size: 32, color: COLORS.primary, bold: true
            })]
        }),
        new Paragraph({
            border: { bottom: { color: COLORS.primary, space: 1, style: BorderStyle.SINGLE, size: 12 } },
            spacing: { before: 600, after: 600 }
        }),
        new Paragraph({
            alignment: AlignmentType.CENTER,
            spacing: { before: 400 },
            children: [new TextRun({ text: `行业：${data.industry || '[目标行业]'}`, size: 24, color: COLORS.text })]
        }),
        new Paragraph({
            alignment: AlignmentType.CENTER,
            spacing: { before: 200 },
            children: [new TextRun({ text: `日期：${data.date || new Date().toLocaleDateString()}`, size: 22, color: "666666" })]
        }),
        new Paragraph({
            alignment: AlignmentType.CENTER,
            spacing: { before: 800 },
            children: [new TextRun({
                text: "本报告仅供内部使用，未经许可不得对外披露",
                size: 18, color: "999999", italics: true
            })]
        })
    );

    // 执行摘要
    if (data.executiveSummary) {
        children.push(
            new Paragraph({ pageBreakBefore: true, heading: HeadingLevel.HEADING_1, children: [new TextRun("执行摘要")] }),
            new Paragraph({
                spacing: { before: 200, after: 200 },
                shading: { fill: "F5F5F5" },
                indent: { left: 200, right: 200 },
                children: [new TextRun({ text: data.executiveSummary.overview, size: 22, color: COLORS.text })]
            })
        );

        // 关键发现
        if (data.executiveSummary.keyFindings) {
            children.push(
                new Paragraph({
                    spacing: { before: 300 },
                    children: [new TextRun({ text: "核心发现", size: 22, bold: true, color: COLORS.secondary })]
                })
            );
            data.executiveSummary.keyFindings.forEach(finding => {
                children.push(new Paragraph({
                    numbering: { reference: "bullet-list", level: 0 },
                    children: [new TextRun({ text: finding, size: 22 })]
                }));
            });
        }

        // 战略建议
        if (data.executiveSummary.recommendations) {
            children.push(
                new Paragraph({
                    spacing: { before: 300 },
                    children: [new TextRun({ text: "战略建议摘要", size: 22, bold: true, color: COLORS.secondary })]
                })
            );
            data.executiveSummary.recommendations.forEach((rec, index) => {
                children.push(new Paragraph({
                    numbering: { reference: "numbered-list", level: 0 },
                    children: [new TextRun({ text: rec, size: 22, bold: true })]
                }));
            });
        }
    }

    // 行业分析
    if (data.industryAnalysis) {
        children.push(
            new Paragraph({ pageBreakBefore: true, heading: HeadingLevel.HEADING_1, children: [new TextRun("一、行业分析")] })
        );

        // 市场规模
        if (data.industryAnalysis.marketSize) {
            children.push(
                new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun("1.1 市场规模与趋势")] }),
                new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun("1.1.1 市场规模")] }),
                new Paragraph({ children: [new TextRun({ text: data.industryAnalysis.marketSize.description, size: 22 })] })
            );

            // 市场规模表格
            if (data.industryAnalysis.marketSize.data) {
                children.push(createDataTable(data.industryAnalysis.marketSize.data));
            }
        }

        // 波特五力
        if (data.industryAnalysis.porterFiveForces) {
            children.push(
                new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun("1.2 竞争格局分析")] }),
                new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun("1.2.1 波特五力分析")] }),
                new Paragraph({ children: [new TextRun({ text: data.industryAnalysis.porterFiveForces.description, size: 22 })] })
            );

            if (data.industryAnalysis.porterFiveForces.data) {
                children.push(createFiveForcesTable(data.industryAnalysis.porterFiveForces.data));
            }
        }
    }

    // 企业诊断
    if (data.companyDiagnosis) {
        children.push(
            new Paragraph({ pageBreakBefore: true, heading: HeadingLevel.HEADING_1, children: [new TextRun("二、企业诊断")] })
        );

        // SWOT分析
        if (data.companyDiagnosis.swot) {
            children.push(
                new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun("2.1 SWOT分析")] }),
                createSwotTable(data.companyDiagnosis.swot)
            );
        }
    }

    // 战略规划
    if (data.strategy) {
        children.push(
            new Paragraph({ pageBreakBefore: true, heading: HeadingLevel.HEADING_1, children: [new TextRun("三、战略规划")] })
        );

        if (data.strategy.positioning) {
            children.push(
                new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun("3.1 战略定位")] }),
                new Paragraph({
                    spacing: { before: 200 },
                    shading: { fill: "F5F5F5" },
                    indent: { left: 200, right: 200 },
                    children: [new TextRun({
                        text: data.strategy.positioning,
                        size: 24, bold: true, color: COLORS.primary
                    })]
                })
            );
        }

        if (data.strategy.goals) {
            children.push(
                new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun("3.2 战略目标")] })
            );
            if (data.strategy.goals.data) {
                children.push(createGoalsTable(data.strategy.goals.data));
            }
        }
    }

    // 实施路径
    if (data.implementation) {
        children.push(
            new Paragraph({ pageBreakBefore: true, heading: HeadingLevel.HEADING_1, children: [new TextRun("四、实施路径")] })
        );

        if (data.implementation.actions) {
            children.push(
                new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun("4.1 关键举措")] })
            );
            data.implementation.actions.forEach((action, index) => {
                children.push(
                    new Paragraph({
                        spacing: { before: 200 },
                        heading: HeadingLevel.HEADING_3,
                        children: [new TextRun(`举措${index + 1}：${action.title}`)]
                    }),
                    new Paragraph({ children: [new TextRun({ text: `目标：${action.goal}`, size: 22 })] }),
                    new Paragraph({ spacing: { before: 150 }, children: [new TextRun({ text: "具体行动：", size: 22, bold: true })] }),
                    ...action.steps.map(step => new Paragraph({
                        numbering: { reference: "numbered-list", level: 0 },
                        children: [new TextRun({ text: step, size: 22 })]
                    }))
                );
            });
        }
    }

    // 风险与对策
    if (data.risks) {
        children.push(
            new Paragraph({ pageBreakBefore: true, heading: HeadingLevel.HEADING_1, children: [new TextRun("五、风险与对策")] })
        );
        if (data.risks.data) {
            children.push(createRisksTable(data.risks.data));
        }
    }

    // 附录
    children.push(
        new Paragraph({ pageBreakBefore: true, heading: HeadingLevel.HEADING_1, children: [new TextRun("附录")] }),
        new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun("附录A：数据来源")] }),
        new Paragraph({ spacing: { before: 200 }, children: [new TextRun({ text: "本报告数据主要来源于以下渠道：", size: 22 })] }),
        new Paragraph({ numbering: { reference: "numbered-list", level: 0 }, children: [new TextRun({ text: "艾瑞咨询", size: 22 })] }),
        new Paragraph({ numbering: { reference: "numbered-list", level: 0 }, children: [new TextRun({ text: "易观分析", size: 22 })] }),
        new Paragraph({ numbering: { reference: "numbered-list", level: 0 }, children: [new TextRun({ text: "国家统计局", size: 22 })] }),
        new Paragraph({ numbering: { reference: "numbered-list", level: 0 }, children: [new TextRun({ text: "行业协会", size: 22 })] }),
        new Paragraph({ numbering: { reference: "numbered-list", level: 0 }, children: [new TextRun({ text: "上市公司财报", size: 22 })] })
    );

    // 结束页
    children.push(
        new Paragraph({
            pageBreakBefore: true,
            alignment: AlignmentType.CENTER,
            spacing: { before: 3000 },
            children: [new TextRun({ text: "— 报告结束 —", size: 24, color: "999999" })]
        })
    );

    return children;
}

/**
 * 创建数据表格
 */
function createDataTable(data) {
    const headers = data.headers || ['年份', '市场规模（亿元）', '同比增长', '渗透率'];
    const rows = data.rows || [];

    const tableRows = [
        new TableRow({
            children: headers.map(header => new TableCell({
                children: [new Paragraph({ children: [new TextRun({ text: header, bold: true, size: 20 })] })],
                shading: { fill: COLORS.primary },
                verticalAlign: VerticalAlign.CENTER
            }))
        }),
        ...rows.map(row => new TableRow({
            children: row.map(cell => new TableCell({
                children: [new Paragraph({ children: [new TextRun({ text: cell, size: 20 })] })]
            }))
        }))
    ];

    return new Table({
        width: { size: 100, type: WidthType.PERCENTAGE },
        rows: tableRows
    });
}

/**
 * 创建波特五力表格
 */
function createFiveForcesTable(data) {
    const headers = ['竞争力量', '强度', '关键驱动因素', '战略启示'];

    const tableRows = [
        new TableRow({
            children: headers.map(header => new TableCell({
                children: [new Paragraph({ children: [new TextRun({ text: header, bold: true, size: 20 })] })],
                shading: { fill: COLORS.primary },
                verticalAlign: VerticalAlign.CENTER
            }))
        }),
        ...data.map(row => new TableRow({
            children: [
                new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: row.force, size: 20 })] })] }),
                new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: row.intensity, size: 20 })] })] }),
                new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: row.drivers, size: 20 })] })] }),
                new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: row.implications, size: 20 })] })] })
            ]
        }))
    ];

    return new Table({
        width: { size: 100, type: WidthType.PERCENTAGE },
        rows: tableRows
    });
}

/**
 * 创建SWOT表格
 */
function createSwotTable(data) {
    return new Table({
        width: { size: 100, type: WidthType.PERCENTAGE },
        rows: [
            new TableRow({
                children: [
                    new TableCell({
                        children: [new Paragraph({
                            alignment: AlignmentType.CENTER,
                            children: [new TextRun({ text: "优势 (Strengths)", bold: true, size: 22, color: COLORS.success })]
                        })],
                        shading: { fill: "E8F5E9" },
                        width: { size: 50, type: WidthType.PERCENTAGE }
                    }),
                    new TableCell({
                        children: [new Paragraph({
                            alignment: AlignmentType.CENTER,
                            children: [new TextRun({ text: "劣势 (Weaknesses)", bold: true, size: 22, color: COLORS.danger })]
                        })],
                        shading: { fill: "FFEBEE" },
                        width: { size: 50, type: WidthType.PERCENTAGE }
                    })
                ]
            }),
            new TableRow({
                children: [
                    new TableCell({
                        children: (data.strengths || []).map(s => new Paragraph({ children: [new TextRun({ text: s, size: 20 })] })),
                        width: { size: 50, type: WidthType.PERCENTAGE }
                    }),
                    new TableCell({
                        children: (data.weaknesses || []).map(w => new Paragraph({ children: [new TextRun({ text: w, size: 20 })] })),
                        width: { size: 50, type: WidthType.PERCENTAGE }
                    })
                ]
            }),
            new TableRow({
                children: [
                    new TableCell({
                        children: [new Paragraph({
                            alignment: AlignmentType.CENTER,
                            children: [new TextRun({ text: "机会 (Opportunities)", bold: true, size: 22, color: COLORS.accent })]
                        })],
                        shading: { fill: "E3F2FD" },
                        width: { size: 50, type: WidthType.PERCENTAGE }
                    }),
                    new TableCell({
                        children: [new Paragraph({
                            alignment: AlignmentType.CENTER,
                            children: [new TextRun({ text: "威胁 (Threats)", bold: true, size: 22, color: COLORS.warning })]
                        })],
                        shading: { fill: "FFF3E0" },
                        width: { size: 50, type: WidthType.PERCENTAGE }
                    })
                ]
            }),
            new TableRow({
                children: [
                    new TableCell({
                        children: (data.opportunities || []).map(o => new Paragraph({ children: [new TextRun({ text: o, size: 20 })] })),
                        width: { size: 50, type: WidthType.PERCENTAGE }
                    }),
                    new TableCell({
                        children: (data.threats || []).map(t => new Paragraph({ children: [new TextRun({ text: t, size: 20 })] })),
                        width: { size: 50, type: WidthType.PERCENTAGE }
                    })
                ]
            })
        ]
    });
}

/**
 * 创建目标表格
 */
function createGoalsTable(data) {
    const headers = ['指标', '当前值', '1年目标', '3年目标'];

    const tableRows = [
        new TableRow({
            children: headers.map(header => new TableCell({
                children: [new Paragraph({ children: [new TextRun({ text: header, bold: true, size: 20 })] })],
                shading: { fill: COLORS.primary },
                verticalAlign: VerticalAlign.CENTER
            }))
        }),
        ...data.map(row => new TableRow({
            children: [
                new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: row.metric, size: 20 })] })] }),
                new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: row.current, size: 20 })] })] }),
                new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: row.target1, size: 20 })] })] }),
                new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: row.target3, size: 20 })] })] })
            ]
        }))
    ];

    return new Table({
        width: { size: 100, type: WidthType.PERCENTAGE },
        rows: tableRows
    });
}

/**
 * 创建风险表格
 */
function createRisksTable(data) {
    const headers = ['风险类别', '风险描述', '可能性', '影响程度', '应对措施'];

    const tableRows = [
        new TableRow({
            children: headers.map(header => new TableCell({
                children: [new Paragraph({ children: [new TextRun({ text: header, bold: true, size: 20 })] })],
                shading: { fill: COLORS.primary },
                verticalAlign: VerticalAlign.CENTER
            }))
        }),
        ...data.map(row => new TableRow({
            children: [
                new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: row.category, size: 20 })] })] }),
                new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: row.description, size: 20 })] })] }),
                new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: row.probability, size: 20 })] })] }),
                new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: row.impact, size: 20 })] })] }),
                new TableCell({ children: [new Paragraph({ children: [new TextRun({ text: row.mitigation, size: 20 })] })] })
            ]
        }))
    ];

    return new Table({
        width: { size: 100, type: WidthType.PERCENTAGE },
        rows: tableRows
    });
}

/**
 * 生成PPT演示文稿
 * @param {Object} data - 演示数据
 * @param {string} outputPath - 输出路径
 */
async function generatePPT(data, outputPath) {
    const pptx = new pptxgen();
    pptx.layout = 'LAYOUT_16x9';
    pptx.author = '战略咨询分析系统';
    pptx.title = data.reportTitle || '战略咨询分析报告';
    pptx.subject = '战略咨询分析';

    // 封面
    const slide1 = pptx.addSlide();
    slide1.background = { color: COLORS.white };
    slide1.addShape(pptx.shapes.RECTANGLE, {
        x: 0, y: 0, w: '100%', h: 2.5,
        fill: { color: COLORS.primary }
    });
    slide1.addText(data.reportTitle || '战略咨询分析报告', {
        x: 0, y: 0.8, w: '100%', h: 1,
        fontSize: 44, bold: true, color: COLORS.white,
        align: 'center', fontFace: 'Microsoft YaHei'
    });
    slide1.addText(data.subtitle || `${data.clientName || '[客户名称]'} 战略规划`, {
        x: 0, y: 3.5, w: '100%', h: 0.8,
        fontSize: 24, color: COLORS.secondary,
        align: 'center', fontFace: 'Microsoft YaHei'
    });
    slide1.addText(`行业：${data.industry || '[目标行业]'}`, {
        x: 0, y: 5, w: '100%', h: 0.5,
        fontSize: 18, color: COLORS.text,
        align: 'center', fontFace: 'Microsoft YaHei'
    });
    slide1.addText(`日期：${data.date || new Date().toLocaleDateString()}`, {
        x: 0, y: 5.6, w: '100%', h: 0.5,
        fontSize: 16, color: '666666',
        align: 'center', fontFace: 'Microsoft YaHei'
    });

    // 执行摘要
    const slide2 = pptx.addSlide();
    slide2.background = { color: COLORS.white };
    slide2.addShape(pptx.shapes.RECTANGLE, {
        x: 0, y: 0, w: '100%', h: 1.2,
        fill: { color: COLORS.primary }
    });
    slide2.addText('执行摘要', {
        x: 0.5, y: 0.3, w: '90%', h: 0.6,
        fontSize: 28, bold: true, color: COLORS.white,
        fontFace: 'Microsoft YaHei'
    });

    if (data.executiveSummary) {
        let yPos = 1.5;

        if (data.executiveSummary.keyFindings) {
            slide2.addText('核心发现：', {
                x: 0.5, y: yPos, w: '90%', h: 0.5,
                fontSize: 20, bold: true, color: COLORS.secondary,
                fontFace: 'Microsoft YaHei'
            });
            yPos += 0.5;
            data.executiveSummary.keyFindings.forEach((finding, index) => {
                slide2.addText(`• ${finding}`, {
                    x: 0.7, y: yPos, w: '85%', h: 0.4,
                    fontSize: 16, color: COLORS.text,
                    fontFace: 'Microsoft YaHei'
                });
                yPos += 0.4;
            });
        }
    }

    // SWOT分析页
    if (data.companyDiagnosis && data.companyDiagnosis.swot) {
        const swotSlide = pptx.addSlide();
        swotSlide.background = { color: COLORS.white };
        swotSlide.addShape(pptx.shapes.RECTANGLE, {
            x: 0, y: 0, w: '100%', h: 1.2,
            fill: { color: COLORS.primary }
        });
        swotSlide.addText('SWOT分析', {
            x: 0.5, y: 0.3, w: '90%', h: 0.6,
            fontSize: 28, bold: true, color: COLORS.white,
            fontFace: 'Microsoft YaHei'
        });

        const swot = data.companyDiagnosis.swot;
        const boxW = 4.5;
        const boxH = 2.5;

        // 优势
        swotSlide.addShape(pptx.shapes.RECTANGLE, {
            x: 0.3, y: 1.5, w: boxW, h: boxH,
            fill: { color: 'E8F5E9' }
        });
        swotSlide.addText('优势 (S)', {
            x: 0.3, y: 1.6, w: boxW, h: 0.4,
            fontSize: 18, bold: true, color: COLORS.success,
            align: 'center', fontFace: 'Microsoft YaHei'
        });
        swotSlide.addText((swot.strengths || []).join('\n'), {
            x: 0.5, y: 2.1, w: boxW - 0.4, h: 1.8,
            fontSize: 12, color: COLORS.text,
            fontFace: 'Microsoft YaHei'
        });

        // 劣势
        swotSlide.addShape(pptx.shapes.RECTANGLE, {
            x: 5.2, y: 1.5, w: boxW, h: boxH,
            fill: { color: 'FFEBEE' }
        });
        swotSlide.addText('劣势 (W)', {
            x: 5.2, y: 1.6, w: boxW, h: 0.4,
            fontSize: 18, bold: true, color: COLORS.danger,
            align: 'center', fontFace: 'Microsoft YaHei'
        });
        swotSlide.addText((swot.weaknesses || []).join('\n'), {
            x: 5.4, y: 2.1, w: boxW - 0.4, h: 1.8,
            fontSize: 12, color: COLORS.text,
            fontFace: 'Microsoft YaHei'
        });

        // 机会
        swotSlide.addShape(pptx.shapes.RECTANGLE, {
            x: 0.3, y: 4.2, w: boxW, h: boxH,
            fill: { color: 'E3F2FD' }
        });
        swotSlide.addText('机会 (O)', {
            x: 0.3, y: 4.3, w: boxW, h: 0.4,
            fontSize: 18, bold: true, color: COLORS.accent,
            align: 'center', fontFace: 'Microsoft YaHei'
        });
        swotSlide.addText((swot.opportunities || []).join('\n'), {
            x: 0.5, y: 4.8, w: boxW - 0.4, h: 1.8,
            fontSize: 12, color: COLORS.text,
            fontFace: 'Microsoft YaHei'
        });

        // 威胁
        swotSlide.addShape(pptx.shapes.RECTANGLE, {
            x: 5.2, y: 4.2, w: boxW, h: boxH,
            fill: { color: 'FFF3E0' }
        });
        swotSlide.addText('威胁 (T)', {
            x: 5.2, y: 4.3, w: boxW, h: 0.4,
            fontSize: 18, bold: true, color: COLORS.warning,
            align: 'center', fontFace: 'Microsoft YaHei'
        });
        swotSlide.addText((swot.threats || []).join('\n'), {
            x: 5.4, y: 4.8, w: boxW - 0.4, h: 1.8,
            fontSize: 12, color: COLORS.text,
            fontFace: 'Microsoft YaHei'
        });
    }

    // 保存
    await pptx.writeFile({ fileName: outputPath });
    console.log(`PPT演示文稿已生成: ${outputPath}`);
}

// 导出函数
module.exports = {
    generateWordReport,
    generatePPT,
    COLORS
};

// 如果直接运行
if (require.main === module) {
    // 示例数据
    const exampleData = {
        reportTitle: "战略咨询分析报告",
        clientName: "示例企业",
        industry: "餐饮行业",
        date: "2025-03-21",
        executiveSummary: {
            overview: "本报告基于深入的行业研究和企业诊断，为客户提供全面的战略分析和转型建议。",
            keyFindings: [
                "市场机会：消费升级趋势明显，高端餐饮市场增长迅速",
                "竞争态势：行业集中度低，存在整合机会",
                "企业优势：品牌知名度高，供应链成熟"
            ],
            recommendations: [
                "聚焦高端市场，提升品牌价值",
                "优化供应链，提升运营效率",
                "数字化升级，提升客户体验"
            ]
        },
        companyDiagnosis: {
            swot: {
                strengths: ["S1: 品牌知名度高", "S2: 供应链成熟", "S3: 管理团队经验丰富"],
                weaknesses: ["W1: 数字化程度低", "W2: 会员体系不完善", "W3: 运营效率有待提升"],
                opportunities: ["O1: 消费升级趋势", "O2: 外卖市场增长", "O3: 下沉市场机会"],
                threats: ["T1: 竞争加剧", "T2: 成本上升", "T3: 消费者口味变化"]
            }
        }
    };

    // 生成示例报告
    generateWordReport(exampleData, './示例战略分析报告.docx')
        .then(() => console.log('示例Word报告生成完成'))
        .catch(err => { console.error('生成失败:', err); process.exitCode = 1; });

    generatePPT(exampleData, './示例战略分析演示.pptx')
        .then(() => console.log('示例PPT演示生成完成'))
        .catch(err => { console.error('生成失败:', err); process.exitCode = 1; });
}
