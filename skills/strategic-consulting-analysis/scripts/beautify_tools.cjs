/**
 * 报告美化工具
 * 自动美化报告排版、配色、图表
 */

const fs = require('fs');
const path = require('path');

// MBB配色方案
const MBB_COLORS = {
    // 主色调
    primary: {
        dark: '#003366',
        main: '#004080',
        light: '#0059B3',
        lighter: '#1976D2'
    },
    // 辅助色
    secondary: {
        dark: '#1B5E20',
        main: '#2E7D32',
        light: '#4CAF50'
    },
    // 强调色
    accent: {
        orange: '#EF6C00',
        red: '#C62828',
        purple: '#7B1FA2',
        teal: '#00796B'
    },
    // 中性色
    neutral: {
        black: '#1A1A1A',
        darkGray: '#333333',
        gray: '#666666',
        lightGray: '#999999',
        lighterGray: '#CCCCCC',
        white: '#FFFFFF',
        background: '#F5F5F5'
    },
    // 图表色板
    chart: [
        '#003366', '#004080', '#0059B3', '#1976D2', '#2196F3',
        '#42A5F5', '#64B5F6', '#90CAF9', '#BBDEFB', '#E3F2FD'
    ]
};

// 字体配置
const FONTS = {
    chinese: {
        title: 'Microsoft YaHei',
        body: 'Microsoft YaHei',
        chart: 'Arial'
    },
    english: {
        title: 'Calibri',
        body: 'Calibri',
        chart: 'Arial'
    }
};

/**
 * 获取配色方案
 * @param {string} scheme - 配色方案名称
 * @returns {Object} 配色方案
 */
function getColorScheme(scheme = 'default') {
    const schemes = {
        default: MBB_COLORS,
        blue: {
            primary: { dark: '#002147', main: '#003366', light: '#004080', lighter: '#0059B3' },
            chart: ['#002147', '#003366', '#004080', '#0059B3', '#1976D2', '#2196F3', '#42A5F5', '#64B5F6']
        },
        green: {
            primary: { dark: '#1B5E20', main: '#2E7D32', light: '#388E3C', lighter: '#4CAF50' },
            chart: ['#1B5E20', '#2E7D32', '#388E3C', '#4CAF50', '#66BB6A', '#81C784', '#A5D6A7', '#C8E6C9']
        },
        purple: {
            primary: { dark: '#4A148C', main: '#6A1B9A', light: '#7B1FA2', lighter: '#8E24AA' },
            chart: ['#4A148C', '#6A1B9A', '#7B1FA2', '#8E24AA', '#9C27B0', '#AB47BC', '#BA68C8', '#CE93D8']
        }
    };
    
    return schemes[scheme] || schemes.default;
}

/**
 * 生成CSS样式
 * @param {Object} colors - 配色方案
 * @returns {string} CSS代码
 */
function generateCSS(colors) {
    return `
/* MBB Consulting Style */
:root {
    --primary-dark: ${colors.primary.dark};
    --primary-main: ${colors.primary.main};
    --primary-light: ${colors.primary.light};
    --primary-lighter: ${colors.primary.lighter};
    --text-primary: ${colors.neutral.darkGray};
    --text-secondary: ${colors.neutral.gray};
    --background: ${colors.neutral.background};
    --white: ${colors.neutral.white};
}

* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: '${FONTS.chinese.body}', 'Arial', sans-serif;
    color: var(--text-primary);
    line-height: 1.6;
    background: var(--background);
}

/* 标题样式 */
h1 {
    font-size: 36px;
    font-weight: bold;
    color: var(--primary-dark);
    margin-bottom: 24px;
    border-bottom: 3px solid var(--primary-main);
    padding-bottom: 12px;
}

h2 {
    font-size: 28px;
    font-weight: bold;
    color: var(--primary-main);
    margin-top: 32px;
    margin-bottom: 16px;
}

h3 {
    font-size: 22px;
    font-weight: bold;
    color: var(--primary-light);
    margin-top: 24px;
    margin-bottom: 12px;
}

h4 {
    font-size: 18px;
    font-weight: bold;
    color: var(--text-primary);
    margin-top: 16px;
    margin-bottom: 8px;
}

/* 段落样式 */
p {
    font-size: 14px;
    line-height: 1.8;
    margin-bottom: 12px;
    text-align: justify;
}

/* 列表样式 */
ul, ol {
    margin-left: 24px;
    margin-bottom: 16px;
}

li {
    font-size: 14px;
    line-height: 1.8;
    margin-bottom: 8px;
}

/* 表格样式 */
table {
    width: 100%;
    border-collapse: collapse;
    margin: 20px 0;
    font-size: 13px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.1);
}

th {
    background: var(--primary-main);
    color: white;
    padding: 12px 16px;
    text-align: left;
    font-weight: bold;
    border: 1px solid var(--primary-dark);
}

td {
    padding: 10px 16px;
    border: 1px solid #ddd;
    background: white;
}

tr:nth-child(even) td {
    background: #f9f9f9;
}

tr:hover td {
    background: #f0f0f0;
}

/* 强调框 */
.highlight-box {
    background: linear-gradient(135deg, ${colors.primary.lighter}15 0%, ${colors.primary.light}10 100%);
    border-left: 4px solid var(--primary-main);
    padding: 16px 20px;
    margin: 20px 0;
    border-radius: 0 8px 8px 0;
}

.highlight-box h4 {
    color: var(--primary-main);
    margin-top: 0;
}

/* 关键发现框 */
.key-finding {
    background: white;
    border: 2px solid var(--primary-main);
    padding: 20px;
    margin: 20px 0;
    border-radius: 8px;
    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
}

.key-finding h4 {
    color: var(--primary-main);
    font-size: 16px;
    margin-bottom: 12px;
}

/* 数据卡片 */
.data-card {
    background: white;
    border-radius: 8px;
    padding: 20px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.1);
    margin: 16px 0;
}

.data-card .value {
    font-size: 32px;
    font-weight: bold;
    color: var(--primary-main);
}

.data-card .label {
    font-size: 14px;
    color: var(--text-secondary);
    margin-top: 8px;
}

/* 图表容器 */
.chart-container {
    background: white;
    border-radius: 8px;
    padding: 24px;
    margin: 20px 0;
    box-shadow: 0 2px 8px rgba(0,0,0,0.1);
}

.chart-title {
    font-size: 16px;
    font-weight: bold;
    color: var(--primary-main);
    margin-bottom: 16px;
    text-align: center;
}

/* 页眉页脚 */
.header {
    border-bottom: 2px solid var(--primary-main);
    padding-bottom: 12px;
    margin-bottom: 24px;
}

.footer {
    border-top: 1px solid #ddd;
    padding-top: 12px;
    margin-top: 32px;
    font-size: 12px;
    color: var(--text-secondary);
}

/* 分页 */
.page-break {
    page-break-before: always;
}

/* 打印样式 */
@media print {
    body {
        background: white;
    }
    
    .no-print {
        display: none;
    }
    
    .page-break {
        page-break-before: always;
    }
}
`;
}

/**
 * 美化Word文档样式配置
 * @returns {Object} 样式配置
 */
function getWordStyles() {
    return {
        default: {
            document: {
                run: {
                    font: FONTS.chinese.body,
                    size: 22 // 11pt
                }
            }
        },
        paragraphStyles: [
            {
                id: "Title",
                name: "Title",
                basedOn: "Normal",
                run: {
                    size: 56, // 28pt
                    bold: true,
                    color: MBB_COLORS.primary.dark,
                    font: FONTS.chinese.title
                },
                paragraph: {
                    spacing: { before: 400, after: 200 },
                    alignment: 'center'
                }
            },
            {
                id: "Heading1",
                name: "Heading 1",
                basedOn: "Normal",
                next: "Normal",
                quickFormat: true,
                run: {
                    size: 36, // 18pt
                    bold: true,
                    color: MBB_COLORS.primary.dark,
                    font: FONTS.chinese.title
                },
                paragraph: {
                    spacing: { before: 480, after: 240 },
                    outlineLevel: 0
                }
            },
            {
                id: "Heading2",
                name: "Heading 2",
                basedOn: "Normal",
                next: "Normal",
                quickFormat: true,
                run: {
                    size: 28, // 14pt
                    bold: true,
                    color: MBB_COLORS.primary.main,
                    font: FONTS.chinese.title
                },
                paragraph: {
                    spacing: { before: 360, after: 180 },
                    outlineLevel: 1
                }
            },
            {
                id: "Heading3",
                name: "Heading 3",
                basedOn: "Normal",
                next: "Normal",
                quickFormat: true,
                run: {
                    size: 24, // 12pt
                    bold: true,
                    color: MBB_COLORS.primary.light,
                    font: FONTS.chinese.title
                },
                paragraph: {
                    spacing: { before: 280, after: 140 },
                    outlineLevel: 2
                }
            },
            {
                id: "BodyText",
                name: "Body Text",
                basedOn: "Normal",
                run: {
                    size: 22, // 11pt
                    color: MBB_COLORS.neutral.darkGray,
                    font: FONTS.chinese.body
                },
                paragraph: {
                    spacing: { before: 120, after: 120, line: 360 },
                    alignment: 'both'
                }
            },
            {
                id: "KeyFinding",
                name: "Key Finding",
                basedOn: "Normal",
                run: {
                    size: 22,
                    bold: true,
                    color: MBB_COLORS.primary.main,
                    font: FONTS.chinese.body
                },
                paragraph: {
                    spacing: { before: 200, after: 100 }
                }
            },
            {
                id: "ChartTitle",
                name: "Chart Title",
                basedOn: "Normal",
                run: {
                    size: 20, // 10pt
                    bold: true,
                    color: MBB_COLORS.neutral.gray,
                    font: FONTS.chinese.body
                },
                paragraph: {
                    spacing: { before: 200, after: 100 },
                    alignment: 'center'
                }
            },
            {
                id: "SourceNote",
                name: "Source Note",
                basedOn: "Normal",
                run: {
                    size: 18, // 9pt
                    italics: true,
                    color: MBB_COLORS.neutral.lightGray,
                    font: FONTS.chinese.body
                },
                paragraph: {
                    spacing: { before: 60, after: 120 }
                }
            }
        ]
    };
}

/**
 * 美化表格样式
 * @param {Object} options - 表格选项
 * @returns {Object} 美化后的样式
 */
function getTableStyles(options = {}) {
    const {
        headerColor = MBB_COLORS.primary.main,
        borderColor = '#CCCCCC',
        hasAlternatingRows = true
    } = options;
    
    return {
        width: { size: 100, type: 'pct' },
        borders: {
            top: { style: 'single', size: 8, color: borderColor },
            bottom: { style: 'single', size: 8, color: borderColor },
            left: { style: 'single', size: 8, color: borderColor },
            right: { style: 'single', size: 8, color: borderColor },
            insideHorizontal: { style: 'single', size: 4, color: borderColor },
            insideVertical: { style: 'single', size: 4, color: borderColor }
        },
        headerStyle: {
            shading: { fill: headerColor },
            run: { bold: true, color: 'FFFFFF', size: 20 }
        },
        cellStyle: {
            run: { size: 20 },
            paragraph: { spacing: { before: 60, after: 60 } }
        },
        alternatingRows: hasAlternatingRows ? {
            even: { shading: { fill: '#F5F5F5' } }
        } : null
    };
}

/**
 * 生成图表颜色序列
 * @param {number} count - 需要的颜色数量
 * @param {string} scheme - 配色方案
 * @returns {Array} 颜色数组
 */
function generateChartColors(count, scheme = 'default') {
    const colors = getColorScheme(scheme).chart;
    const result = [];
    
    for (let i = 0; i < count; i++) {
        result.push(colors[i % colors.length]);
    }
    
    return result;
}

/**
 * 格式化数字
 * @param {number} num - 数字
 * @param {string} type - 类型
 * @returns {string} 格式化后的字符串
 */
function formatNumber(num, type = 'default') {
    const n = parseFloat(num);
    
    if (isNaN(n)) return '-';
    
    switch (type) {
        case 'percentage':
            return (n * 100).toFixed(2) + '%';
        case 'currency':
            return '¥' + n.toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
        case 'currency_wan':
            return '¥' + (n / 10000).toFixed(2) + '万';
        case 'currency_yi':
            return '¥' + (n / 100000000).toFixed(2) + '亿';
        case 'number':
            return n.toLocaleString('zh-CN');
        case 'decimal':
            return n.toFixed(2);
        default:
            return n.toString();
    }
}

/**
 * 生成数据可视化建议
 * @param {string} dataType - 数据类型
 * @param {Object} data - 数据
 * @returns {Object} 可视化建议
 */
function getVisualizationRecommendation(dataType, data) {
    const recommendations = {
        trend: {
            chartType: 'line',
            description: '使用折线图展示趋势变化',
            bestFor: ['时间序列数据', '趋势分析']
        },
        comparison: {
            chartType: 'bar',
            description: '使用柱状图进行对比',
            bestFor: ['类别对比', '排名展示']
        },
        composition: {
            chartType: 'pie',
            description: '使用饼图展示构成',
            bestFor: ['占比分析', '构成展示']
        },
        distribution: {
            chartType: 'histogram',
            description: '使用直方图展示分布',
            bestFor: ['数据分布', '频率分析']
        },
        correlation: {
            chartType: 'scatter',
            description: '使用散点图展示相关性',
            bestFor: ['相关性分析', '回归分析']
        },
        geographic: {
            chartType: 'map',
            description: '使用地图展示地理分布',
            bestFor: ['区域分析', '地理数据']
        }
    };
    
    return recommendations[dataType] || recommendations.comparison;
}

/**
 * 生成报告排版建议
 * @param {string} sectionType - 章节类型
 * @returns {Object} 排版建议
 */
function getLayoutRecommendation(sectionType) {
    const layouts = {
        cover: {
            structure: ['标题', '副标题', '客户信息', '日期', '保密声明'],
            style: 'centered',
            pageBreak: false
        },
        executive_summary: {
            structure: ['核心发现', '关键结论', '主要建议', '预期效果'],
            style: 'highlighted',
            pageBreak: true
        },
        industry_analysis: {
            structure: ['市场规模', '竞争格局', '发展趋势', '关键成功因素'],
            style: 'detailed',
            pageBreak: true
        },
        company_diagnosis: {
            structure: ['现状评估', 'SWOT分析', '核心问题'],
            style: 'analytical',
            pageBreak: true
        },
        strategy: {
            structure: ['战略定位', '战略目标', '竞争策略'],
            style: 'strategic',
            pageBreak: true
        },
        implementation: {
            structure: ['关键举措', '实施计划', '资源配置'],
            style: 'actionable',
            pageBreak: true
        },
        risk: {
            structure: ['风险识别', '风险评估', '应对措施'],
            style: 'cautionary',
            pageBreak: true
        },
        appendix: {
            structure: ['数据来源', '分析方法', '详细数据'],
            style: 'reference',
            pageBreak: true
        }
    };
    
    return layouts[sectionType] || layouts.executive_summary;
}

/**
 * 导出样式配置
 * @returns {Object} 完整样式配置
 */
function exportStyleConfig() {
    return {
        colors: MBB_COLORS,
        fonts: FONTS,
        wordStyles: getWordStyles(),
        tableStyles: getTableStyles(),
        css: generateCSS(MBB_COLORS)
    };
}

// 导出函数
module.exports = {
    MBB_COLORS,
    FONTS,
    getColorScheme,
    generateCSS,
    getWordStyles,
    getTableStyles,
    generateChartColors,
    formatNumber,
    getVisualizationRecommendation,
    getLayoutRecommendation,
    exportStyleConfig
};

// 如果直接运行
if (require.main === module) {
    // 导出CSS文件
    const css = generateCSS(MBB_COLORS);
    fs.writeFileSync('./report_styles.css', css, 'utf8');
    console.log('CSS样式文件已生成: report_styles.css');
    
    // 导出样式配置
    const config = exportStyleConfig();
    fs.writeFileSync('./style_config.json', JSON.stringify(config, null, 2), 'utf8');
    console.log('样式配置文件已生成: style_config.json');
    
    // 示例：格式化数字
    console.log('\n数字格式化示例:');
    console.log('百分比:', formatNumber(0.1567, 'percentage'));
    console.log('货币:', formatNumber(1234567.89, 'currency'));
    console.log('万元:', formatNumber(123456789, 'currency_wan'));
    console.log('亿元:', formatNumber(1234567890, 'currency_yi'));
}
