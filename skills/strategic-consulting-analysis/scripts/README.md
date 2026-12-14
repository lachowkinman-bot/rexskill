# 脚本工具使用指南

## 概述

本技能提供了一系列脚本工具，用于自动化生成高质量的战略咨询报告和图表，提升文档排版质量至MBB级别。

## 脚本列表

### 1. 报告生成器 (report_generator.cjs)

**功能**: 自动生成Word和PPT格式的战略咨询报告

**使用方法**:
```javascript
const { generateWordReport, generatePPT } = require('./scripts/report_generator.cjs');

// 准备数据
const data = {
    reportTitle: "战略咨询分析报告",
    clientName: "示例企业",
    industry: "餐饮行业",
    executiveSummary: {
        overview: "报告概述...",
        keyFindings: ["发现1", "发现2", "发现3"],
        recommendations: ["建议1", "建议2", "建议3"]
    },
    companyDiagnosis: {
        swot: {
            strengths: ["S1", "S2", "S3"],
            weaknesses: ["W1", "W2", "W3"],
            opportunities: ["O1", "O2", "O3"],
            threats: ["T1", "T2", "T3"]
        }
    }
};

// 生成Word报告
await generateWordReport(data, './output.docx');

// 生成PPT演示
await generatePPT(data, './output.pptx');
```

**特点**:
- MBB级别排版
- 自动目录生成
- 专业配色方案
- 标准表格样式

---

### 2. 图表生成器 (chart_generator.cjs)

**功能**: 生成战略分析图表的HTML代码，可转换为图片

**使用方法**:
```javascript
const {
    generateSwotChart,
    generatePorterFiveForcesChart,
    generateStrategyMap,
    generateValueChainChart,
    generateBusinessModelCanvas,
    saveHtmlChart
} = require('./scripts/chart_generator.cjs');

// 生成SWOT图
const swotHtml = generateSwotChart({
    strengths: ["S1", "S2", "S3"],
    weaknesses: ["W1", "W2", "W3"],
    opportunities: ["O1", "O2", "O3"],
    threats: ["T1", "T2", "T3"]
});
saveHtmlChart(swotHtml, './swot_chart.html');

// 生成波特五力图
const fiveForcesHtml = generatePorterFiveForcesChart([
    { name: '供应商议价能力', intensity: '中', color: '#003366' },
    { name: '购买者议价能力', intensity: '高', color: '#004080' },
    // ...
]);
saveHtmlChart(fiveForcesHtml, './five_forces_chart.html');

// 生成战略地图
const strategyMapHtml = generateStrategyMap([
    { name: '财务维度', items: ['收入增长', '利润提升'], color: '#003366' },
    { name: '客户维度', items: ['客户满意度', '市场份额'], color: '#004080' },
    // ...
]);
saveHtmlChart(strategyMapHtml, './strategy_map.html');

// 生成价值链图
const valueChainHtml = generateValueChainChart({
    primary: [
        { name: '进料物流', color: '#003366' },
        { name: '生产运营', color: '#004080' },
        // ...
    ],
    support: [
        { name: '基础设施', color: '#42A5F5' },
        { name: '人力资源', color: '#42A5F5' },
        // ...
    ]
});
saveHtmlChart(valueChainHtml, './value_chain_chart.html');

// 生成商业模式画布
const bmcHtml = generateBusinessModelCanvas({
    partners: ['供应商', '渠道商'],
    activities: ['产品研发', '生产制造'],
    resources: ['技术专利', '品牌'],
    valueProposition: ['高品质', '优质服务'],
    customerRelationships: ['会员服务', '客户支持'],
    channels: ['线上商城', '线下门店'],
    customerSegments: ['高端用户', '年轻群体'],
    costStructure: ['研发成本', '营销费用'],
    revenueStreams: ['产品销售收入', '服务收入']
});
saveHtmlChart(bmcHtml, './bmc_chart.html');
```

**特点**:
- 高质量HTML图表
- MBB配色方案
- 响应式设计
- 可转换为图片

---

### 3. 数据处理器 (data_processor.cjs)

**功能**: 处理行业数据、财务数据、对标分析

**使用方法**:
```javascript
const {
    loadIndustryDatabase,
    calculateFinancialMetrics,
    benchmarkAnalysis,
    generateComparisonTable,
    trendAnalysis,
    calculateScorecard,
    validateData,
    formatData
} = require('./scripts/data_processor.cjs');

// 加载行业数据库
const industryData = loadIndustryDatabase('餐饮');

// 计算财务指标
const financialMetrics = calculateFinancialMetrics({
    revenue: 100000000,
    cost: 60000000,
    grossProfit: 40000000,
    operatingExpenses: 25000000,
    netProfit: 15000000,
    totalAssets: 200000000,
    equity: 100000000
});

// 行业对标分析
const benchmarkResults = benchmarkAnalysis(
    { revenue: 100000000, margin: 15 },
    {
        revenue: { value: 120000000, benchmark: 80000000 },
        margin: { value: 18, benchmark: 12 }
    }
);

// 生成对比表格
const comparisonTable = generateComparisonTable(benchmarkResults);

// 趋势分析
const trend = trendAnalysis([
    { year: '2022', value: 80 },
    { year: '2023', value: 90 },
    { year: '2024', value: 100 }
]);

// 评分卡计算
const scorecard = calculateScorecard(
    { revenue_growth: 15, profit_margin: 20, customer_satisfaction: 85 },
    {
        revenue_growth: { weight: 0.3, min: 0, max: 30, target: 20, direction: 'higher_better' },
        profit_margin: { weight: 0.4, min: 5, max: 30, target: 25, direction: 'higher_better' },
        customer_satisfaction: { weight: 0.3, min: 60, max: 100, target: 90, direction: 'higher_better' }
    }
);

// 数据验证
const validation = validateData(
    { name: '示例', revenue: 1000000 },
    ['name', 'revenue']
);

// 数据格式化
const formatted = formatData(
    { revenue: 1000000, margin: 0.1567 },
    { revenue: { type: 'currency_wan' }, margin: { type: 'percentage' } }
);
```

**特点**:
- 行业数据库支持
- 自动财务计算
- 对标分析
- 趋势分析
- 评分卡计算

---

### 4. 美化工具 (beautify_tools.cjs)

**功能**: 提供MBB级别的样式配置和美化功能

**使用方法**:
```javascript
const {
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
} = require('./scripts/beautify_tools.cjs');

// 获取配色方案
const colors = getColorScheme('blue'); // default, blue, green, purple

// 生成CSS样式
const css = generateCSS(colors);
fs.writeFileSync('./styles.css', css);

// 获取Word样式配置
const wordStyles = getWordStyles();

// 获取表格样式
const tableStyles = getTableStyles({
    headerColor: '#003366',
    hasAlternatingRows: true
});

// 生成图表颜色
const chartColors = generateChartColors(5, 'default');

// 格式化数字
console.log(formatNumber(0.1567, 'percentage')); // 15.67%
console.log(formatNumber(1234567.89, 'currency')); // ¥1,234,567.89
console.log(formatNumber(123456789, 'currency_wan')); // ¥12345.68万

// 获取可视化建议
const vizRec = getVisualizationRecommendation('trend', data);

// 获取排版建议
const layoutRec = getLayoutRecommendation('industry_analysis');

// 导出完整样式配置
const config = exportStyleConfig();
fs.writeFileSync('./style_config.json', JSON.stringify(config, null, 2));
```

**特点**:
- MBB配色方案
- 专业字体配置
- 自动样式生成
- 可视化建议
- 排版建议

---

## 快速开始

### 1. 安装依赖
```bash
cd scripts
npm install docx pptxgenjs
```

### 2. 生成示例报告
```bash
node report_generator.cjs
```

### 3. 生成示例图表
```bash
node chart_generator.cjs
```

### 4. 运行数据处理示例
```bash
node data_processor.cjs
```

### 5. 导出样式配置
```bash
node beautify_tools.cjs
```

---

## 集成使用示例

### 完整报告生成流程
```javascript
const { generateWordReport, generatePPT } = require('./report_generator.cjs');
const { generateSwotChart, saveHtmlChart } = require('./chart_generator.cjs');
const { calculateFinancialMetrics, benchmarkAnalysis } = require('./data_processor.cjs');
const { exportStyleConfig } = require('./beautify_tools.cjs');

async function generateCompleteReport(companyData) {
    // 1. 数据处理
    const financialMetrics = calculateFinancialMetrics(companyData.financial);
    const benchmarkResults = benchmarkAnalysis(companyData.metrics, industryBenchmark);
    
    // 2. 生成图表
    const swotHtml = generateSwotChart(companyData.swot);
    saveHtmlChart(swotHtml, './charts/swot.html');
    
    // 3. 准备报告数据
    const reportData = {
        reportTitle: `${companyData.name} 战略咨询报告`,
        clientName: companyData.name,
        industry: companyData.industry,
        executiveSummary: {
            overview: generateOverview(companyData),
            keyFindings: generateFindings(companyData),
            recommendations: generateRecommendations(companyData)
        },
        companyDiagnosis: {
            swot: companyData.swot,
            financialMetrics: financialMetrics,
            benchmark: benchmarkResults
        }
    };
    
    // 4. 生成报告
    await generateWordReport(reportData, `./reports/${companyData.name}_战略报告.docx`);
    await generatePPT(reportData, `./reports/${companyData.name}_战略演示.pptx`);
    
    console.log('报告生成完成！');
}
```

---

## 注意事项

1. **依赖安装** - 使用前确保安装所需依赖
2. **数据格式** - 确保输入数据格式正确
3. **路径配置** - 根据实际情况调整文件路径
4. **样式定制** - 可通过参数定制样式
5. **性能优化** - 大数据量建议分批处理

---

## 更新日志

### v2.0.0 (2025-03-21)
- 新增报告生成器
- 新增图表生成器
- 新增数据处理器
- 新增美化工具
- MBB级别排版质量
