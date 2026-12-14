/**
 * 图表生成器
 * 生成各种战略分析图表
 */

const fs = require('fs');
const path = require('path');

// MBB配色方案
const COLORS = {
    primary: '#003366',
    secondary: '#004080',
    accent: '#0059B3',
    success: '#2E7D32',
    warning: '#EF6C00',
    danger: '#C62828',
    chart: ['#003366', '#004080', '#0059B3', '#1976D2', '#2196F3', '#42A5F5', '#64B5F6', '#90CAF9']
};

/**
 * 生成SWOT分析图（HTML格式，可转换为图片）
 * @param {Object} data - SWOT数据
 * @returns {string} HTML字符串
 */
function generateSwotChart(data) {
    const { strengths, weaknesses, opportunities, threats } = data;
    
    return `
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            width: 800px;
            height: 600px;
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            background: #f5f5f5;
            padding: 20px;
        }
        .swot-container {
            display: grid;
            grid-template-columns: 1fr 1fr;
            grid-template-rows: 1fr 1fr;
            gap: 15px;
            height: 100%;
        }
        .swot-box {
            border-radius: 8px;
            padding: 20px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }
        .swot-box h3 {
            font-size: 20px;
            font-weight: bold;
            margin-bottom: 15px;
            text-align: center;
        }
        .swot-box ul {
            list-style: none;
            font-size: 14px;
            line-height: 1.8;
        }
        .swot-box li {
            margin-bottom: 8px;
            padding-left: 15px;
            position: relative;
        }
        .swot-box li:before {
            content: "•";
            position: absolute;
            left: 0;
            font-weight: bold;
        }
        .strengths {
            background: linear-gradient(135deg, #E8F5E9 0%, #C8E6C9 100%);
            border: 2px solid ${COLORS.success};
        }
        .strengths h3 { color: ${COLORS.success}; }
        .weaknesses {
            background: linear-gradient(135deg, #FFEBEE 0%, #FFCDD2 100%);
            border: 2px solid ${COLORS.danger};
        }
        .weaknesses h3 { color: ${COLORS.danger}; }
        .opportunities {
            background: linear-gradient(135deg, #E3F2FD 0%, #BBDEFB 100%);
            border: 2px solid ${COLORS.accent};
        }
        .opportunities h3 { color: ${COLORS.accent}; }
        .threats {
            background: linear-gradient(135deg, #FFF3E0 0%, #FFE0B2 100%);
            border: 2px solid ${COLORS.warning};
        }
        .threats h3 { color: ${COLORS.warning}; }
    </style>
</head>
<body>
    <div class="swot-container">
        <div class="swot-box strengths">
            <h3>优势 (Strengths)</h3>
            <ul>
                ${(strengths || []).map(s => `<li>${s}</li>`).join('')}
            </ul>
        </div>
        <div class="swot-box weaknesses">
            <h3>劣势 (Weaknesses)</h3>
            <ul>
                ${(weaknesses || []).map(w => `<li>${w}</li>`).join('')}
            </ul>
        </div>
        <div class="swot-box opportunities">
            <h3>机会 (Opportunities)</h3>
            <ul>
                ${(opportunities || []).map(o => `<li>${o}</li>`).join('')}
            </ul>
        </div>
        <div class="swot-box threats">
            <h3>威胁 (Threats)</h3>
            <ul>
                ${(threats || []).map(t => `<li>${t}</li>`).join('')}
            </ul>
        </div>
    </div>
</body>
</html>`;
}

/**
 * 生成波特五力图（HTML格式）
 * @param {Object} data - 五力数据
 * @returns {string} HTML字符串
 */
function generatePorterFiveForcesChart(data) {
    const forces = data || [
        { name: '供应商议价能力', intensity: '中', color: COLORS.chart[0] },
        { name: '购买者议价能力', intensity: '高', color: COLORS.chart[1] },
        { name: '新进入者威胁', intensity: '中', color: COLORS.chart[2] },
        { name: '替代品威胁', intensity: '低', color: COLORS.chart[3] },
        { name: '行业内竞争', intensity: '高', color: COLORS.chart[4] }
    ];
    
    return `
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            width: 800px;
            height: 600px;
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            background: #f5f5f5;
            display: flex;
            justify-content: center;
            align-items: center;
            padding: 20px;
        }
        .forces-container {
            position: relative;
            width: 600px;
            height: 500px;
        }
        .center-box {
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            width: 180px;
            height: 120px;
            background: linear-gradient(135deg, ${COLORS.primary} 0%, ${COLORS.secondary} 100%);
            border-radius: 10px;
            display: flex;
            align-items: center;
            justify-content: center;
            color: white;
            font-size: 18px;
            font-weight: bold;
            box-shadow: 0 4px 12px rgba(0,0,0,0.2);
            z-index: 10;
        }
        .force-box {
            position: absolute;
            width: 160px;
            padding: 15px;
            border-radius: 8px;
            text-align: center;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }
        .force-box h4 {
            font-size: 14px;
            margin-bottom: 8px;
            color: #333;
        }
        .force-box .intensity {
            font-size: 24px;
            font-weight: bold;
        }
        .force-box .intensity.high { color: ${COLORS.danger}; }
        .force-box .intensity.medium { color: ${COLORS.warning}; }
        .force-box .intensity.low { color: ${COLORS.success}; }
        .force-top {
            top: 0;
            left: 50%;
            transform: translateX(-50%);
            background: linear-gradient(180deg, #fff 0%, #f0f0f0 100%);
            border: 2px solid ${forces[0].color};
        }
        .force-bottom {
            bottom: 0;
            left: 50%;
            transform: translateX(-50%);
            background: linear-gradient(0deg, #fff 0%, #f0f0f0 100%);
            border: 2px solid ${forces[1].color};
        }
        .force-left {
            top: 50%;
            left: 0;
            transform: translateY(-50%);
            background: linear-gradient(90deg, #fff 0%, #f0f0f0 100%);
            border: 2px solid ${forces[2].color};
        }
        .force-right {
            top: 50%;
            right: 0;
            transform: translateY(-50%);
            background: linear-gradient(270deg, #fff 0%, #f0f0f0 100%);
            border: 2px solid ${forces[3].color};
        }
        .arrow {
            position: absolute;
            width: 40px;
            height: 40px;
            z-index: 5;
        }
        .arrow-top {
            top: 80px;
            left: 50%;
            transform: translateX(-50%);
        }
        .arrow-bottom {
            bottom: 80px;
            left: 50%;
            transform: translateX(-50%) rotate(180deg);
        }
        .arrow-left {
            top: 50%;
            left: 140px;
            transform: translateY(-50%) rotate(-90deg);
        }
        .arrow-right {
            top: 50%;
            right: 140px;
            transform: translateY(-50%) rotate(90deg);
        }
    </style>
</head>
<body>
    <div class="forces-container">
        <div class="center-box">行业竞争</div>
        
        <div class="force-box force-top">
            <h4>${forces[0].name}</h4>
            <div class="intensity ${forces[0].intensity === '高' ? 'high' : forces[0].intensity === '中' ? 'medium' : 'low'}">${forces[0].intensity}</div>
        </div>
        
        <div class="force-box force-bottom">
            <h4>${forces[1].name}</h4>
            <div class="intensity ${forces[1].intensity === '高' ? 'high' : forces[1].intensity === '中' ? 'medium' : 'low'}">${forces[1].intensity}</div>
        </div>
        
        <div class="force-box force-left">
            <h4>${forces[2].name}</h4>
            <div class="intensity ${forces[2].intensity === '高' ? 'high' : forces[2].intensity === '中' ? 'medium' : 'low'}">${forces[2].intensity}</div>
        </div>
        
        <div class="force-box force-right">
            <h4>${forces[3].name}</h4>
            <div class="intensity ${forces[3].intensity === '高' ? 'high' : forces[3].intensity === '中' ? 'medium' : 'low'}">${forces[3].intensity}</div>
        </div>
        
        <!-- 箭头SVG -->
        <svg class="arrow arrow-top" viewBox="0 0 40 40">
            <polygon points="20,5 35,35 5,35" fill="#666"/>
        </svg>
        <svg class="arrow arrow-bottom" viewBox="0 0 40 40">
            <polygon points="20,5 35,35 5,35" fill="#666"/>
        </svg>
        <svg class="arrow arrow-left" viewBox="0 0 40 40">
            <polygon points="20,5 35,35 5,35" fill="#666"/>
        </svg>
        <svg class="arrow arrow-right" viewBox="0 0 40 40">
            <polygon points="20,5 35,35 5,35" fill="#666"/>
        </svg>
    </div>
</body>
</html>`;
}

/**
 * 生成战略地图（HTML格式）
 * @param {Object} data - BSC数据
 * @returns {string} HTML字符串
 */
function generateStrategyMap(data) {
    const perspectives = data || [
        { name: '财务维度', items: ['收入增长', '利润提升'], color: COLORS.chart[0] },
        { name: '客户维度', items: ['客户满意度', '市场份额'], color: COLORS.chart[1] },
        { name: '内部流程', items: ['运营效率', '产品质量'], color: COLORS.chart[2] },
        { name: '学习成长', items: ['员工能力', '信息系统'], color: COLORS.chart[3] }
    ];
    
    return `
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            width: 800px;
            height: 600px;
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            background: #f5f5f5;
            padding: 30px;
        }
        .strategy-map {
            display: flex;
            flex-direction: column;
            gap: 20px;
            height: 100%;
        }
        .perspective {
            flex: 1;
            display: flex;
            align-items: center;
            gap: 20px;
            padding: 15px 20px;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }
        .perspective-label {
            width: 120px;
            font-size: 16px;
            font-weight: bold;
            color: white;
            padding: 10px 15px;
            border-radius: 5px;
            text-align: center;
        }
        .perspective-items {
            flex: 1;
            display: flex;
            gap: 15px;
            flex-wrap: wrap;
        }
        .strategy-item {
            background: white;
            padding: 10px 20px;
            border-radius: 5px;
            font-size: 14px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }
        .arrow-down {
            text-align: center;
            font-size: 24px;
            color: #666;
            margin: -10px 0;
        }
    </style>
</head>
<body>
    <div class="strategy-map">
        ${perspectives.map((p, index) => `
        <div class="perspective" style="background: linear-gradient(90deg, ${p.color}20 0%, ${p.color}10 100%); border-left: 4px solid ${p.color};">
            <div class="perspective-label" style="background: ${p.color};">${p.name}</div>
            <div class="perspective-items">
                ${p.items.map(item => `<div class="strategy-item">${item}</div>`).join('')}
            </div>
        </div>
        ${index < perspectives.length - 1 ? '<div class="arrow-down">↓</div>' : ''}
        `).join('')}
    </div>
</body>
</html>`;
}

/**
 * 生成价值链图（HTML格式）
 * @param {Object} data - 价值链数据
 * @returns {string} HTML字符串
 */
function generateValueChainChart(data) {
    const primary = data?.primary || [
        { name: '进料物流', color: COLORS.chart[0] },
        { name: '生产运营', color: COLORS.chart[1] },
        { name: '出货物流', color: COLORS.chart[2] },
        { name: '营销销售', color: COLORS.chart[3] },
        { name: '售后服务', color: COLORS.chart[4] }
    ];
    
    const support = data?.support || [
        { name: '基础设施', color: COLORS.chart[5] },
        { name: '人力资源', color: COLORS.chart[5] },
        { name: '技术开发', color: COLORS.chart[5] },
        { name: '采购', color: COLORS.chart[5] }
    ];
    
    return `
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            width: 900px;
            height: 500px;
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            background: #f5f5f5;
            padding: 30px;
        }
        .value-chain {
            display: flex;
            flex-direction: column;
            gap: 20px;
            height: 100%;
        }
        .support-activities {
            display: flex;
            gap: 10px;
            padding: 15px;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }
        .support-activities h4 {
            width: 100px;
            font-size: 14px;
            color: #666;
            display: flex;
            align-items: center;
        }
        .support-items {
            flex: 1;
            display: flex;
            gap: 10px;
        }
        .primary-activities {
            display: flex;
            gap: 10px;
            padding: 15px;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }
        .primary-activities h4 {
            width: 100px;
            font-size: 14px;
            color: #666;
            display: flex;
            align-items: center;
        }
        .primary-items {
            flex: 1;
            display: flex;
            gap: 10px;
        }
        .activity-box {
            flex: 1;
            padding: 20px 15px;
            border-radius: 5px;
            text-align: center;
            color: white;
            font-size: 14px;
            font-weight: bold;
            display: flex;
            align-items: center;
            justify-content: center;
        }
        .margin-box {
            width: 80px;
            padding: 20px 10px;
            background: ${COLORS.primary};
            border-radius: 5px;
            text-align: center;
            color: white;
            font-size: 14px;
            font-weight: bold;
            display: flex;
            align-items: center;
            justify-content: center;
        }
    </style>
</head>
<body>
    <div class="value-chain">
        <div class="support-activities">
            <h4>辅助活动</h4>
            <div class="support-items">
                ${support.map(s => `<div class="activity-box" style="background: ${s.color};">${s.name}</div>`).join('')}
            </div>
        </div>
        <div class="primary-activities">
            <h4>主要活动</h4>
            <div class="primary-items">
                ${primary.map(p => `<div class="activity-box" style="background: ${p.color};">${p.name}</div>`).join('')}
            </div>
            <div class="margin-box">利润</div>
        </div>
    </div>
</body>
</html>`;
}

/**
 * 生成商业模式画布（HTML格式）
 * @param {Object} data - 商业模式数据
 * @returns {string} HTML字符串
 */
function generateBusinessModelCanvas(data) {
    const canvas = data || {
        partners: ['供应商', '渠道商', '技术伙伴'],
        activities: ['产品研发', '生产制造', '营销推广'],
        resources: ['技术专利', '品牌', '人才团队'],
        valueProposition: ['高品质产品', '优质服务', '创新体验'],
        customerRelationships: ['会员服务', '客户支持', '社群运营'],
        channels: ['线上商城', '线下门店', '第三方平台'],
        customerSegments: ['高端用户', '年轻群体', '企业客户'],
        costStructure: ['研发成本', '营销费用', '运营成本'],
        revenueStreams: ['产品销售收入', '服务收入', '会员费']
    };
    
    return `
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            width: 1000px;
            height: 600px;
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            background: #f5f5f5;
            padding: 20px;
        }
        .bmc-container {
            display: grid;
            grid-template-columns: repeat(5, 1fr);
            grid-template-rows: 1fr 1fr 0.8fr;
            gap: 10px;
            height: 100%;
        }
        .bmc-box {
            background: white;
            border-radius: 8px;
            padding: 15px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
            display: flex;
            flex-direction: column;
        }
        .bmc-box h4 {
            font-size: 14px;
            font-weight: bold;
            color: ${COLORS.primary};
            margin-bottom: 10px;
            padding-bottom: 8px;
            border-bottom: 2px solid ${COLORS.primary};
        }
        .bmc-box ul {
            list-style: none;
            font-size: 12px;
            line-height: 1.6;
            flex: 1;
        }
        .bmc-box li {
            margin-bottom: 5px;
            padding-left: 12px;
            position: relative;
        }
        .bmc-box li:before {
            content: "•";
            position: absolute;
            left: 0;
            color: ${COLORS.accent};
        }
        .partners { grid-column: 1; grid-row: 1 / 3; }
        .activities { grid-column: 2; grid-row: 1; }
        .resources { grid-column: 2; grid-row: 2; }
        .value-prop { 
            grid-column: 3; 
            grid-row: 1 / 3; 
            background: linear-gradient(135deg, ${COLORS.primary}15 0%, ${COLORS.accent}15 100%);
            border: 2px solid ${COLORS.primary};
        }
        .relationships { grid-column: 4; grid-row: 1; }
        .channels { grid-column: 4; grid-row: 2; }
        .segments { grid-column: 5; grid-row: 1 / 3; }
        .cost-structure { grid-column: 1 / 3; grid-row: 3; }
        .revenue-streams { grid-column: 4 / 6; grid-row: 3; }
    </style>
</head>
<body>
    <div class="bmc-container">
        <div class="bmc-box partners">
            <h4>重要合作</h4>
            <ul>${canvas.partners.map(p => `<li>${p}</li>`).join('')}</ul>
        </div>
        <div class="bmc-box activities">
            <h4>关键业务</h4>
            <ul>${canvas.activities.map(a => `<li>${a}</li>`).join('')}</ul>
        </div>
        <div class="bmc-box resources">
            <h4>核心资源</h4>
            <ul>${canvas.resources.map(r => `<li>${r}</li>`).join('')}</ul>
        </div>
        <div class="bmc-box value-prop">
            <h4>价值主张</h4>
            <ul>${canvas.valueProposition.map(v => `<li>${v}</li>`).join('')}</ul>
        </div>
        <div class="bmc-box relationships">
            <h4>客户关系</h4>
            <ul>${canvas.customerRelationships.map(c => `<li>${c}</li>`).join('')}</ul>
        </div>
        <div class="bmc-box channels">
            <h4>渠道通路</h4>
            <ul>${canvas.channels.map(c => `<li>${c}</li>`).join('')}</ul>
        </div>
        <div class="bmc-box segments">
            <h4>客户细分</h4>
            <ul>${canvas.customerSegments.map(s => `<li>${s}</li>`).join('')}</ul>
        </div>
        <div class="bmc-box cost-structure">
            <h4>成本结构</h4>
            <ul>${canvas.costStructure.map(c => `<li>${c}</li>`).join('')}</ul>
        </div>
        <div class="bmc-box revenue-streams">
            <h4>收入来源</h4>
            <ul>${canvas.revenueStreams.map(r => `<li>${r}</li>`).join('')}</ul>
        </div>
    </div>
</body>
</html>`;
}

/**
 * 保存HTML图表到文件
 * @param {string} html - HTML内容
 * @param {string} outputPath - 输出路径
 */
function saveHtmlChart(html, outputPath) {
    fs.writeFileSync(outputPath, html, 'utf8');
    console.log(`图表HTML已保存: ${outputPath}`);
}

// 导出函数
module.exports = {
    generateSwotChart,
    generatePorterFiveForcesChart,
    generateStrategyMap,
    generateValueChainChart,
    generateBusinessModelCanvas,
    saveHtmlChart,
    COLORS
};

// 如果直接运行
if (require.main === module) {
    // 示例数据
    const swotData = {
        strengths: ['S1: 品牌知名度高', 'S2: 供应链成熟', 'S3: 管理团队经验丰富'],
        weaknesses: ['W1: 数字化程度低', 'W2: 会员体系不完善', 'W3: 运营效率有待提升'],
        opportunities: ['O1: 消费升级趋势', 'O2: 外卖市场增长', 'O3: 下沉市场机会'],
        threats: ['T1: 竞争加剧', 'T2: 成本上升', 'T3: 消费者口味变化']
    };
    
    const fiveForcesData = [
        { name: '供应商议价能力', intensity: '中', color: COLORS.chart[0] },
        { name: '购买者议价能力', intensity: '高', color: COLORS.chart[1] },
        { name: '新进入者威胁', intensity: '中', color: COLORS.chart[2] },
        { name: '替代品威胁', intensity: '低', color: COLORS.chart[3] },
        { name: '行业内竞争', intensity: '高', color: COLORS.chart[4] }
    ];
    
    // 生成示例图表
    saveHtmlChart(generateSwotChart(swotData), './swot_chart.html');
    saveHtmlChart(generatePorterFiveForcesChart(fiveForcesData), './porter_five_forces_chart.html');
    saveHtmlChart(generateStrategyMap(), './strategy_map.html');
    saveHtmlChart(generateValueChainChart(), './value_chain_chart.html');
    saveHtmlChart(generateBusinessModelCanvas(), './business_model_canvas.html');
    
    console.log('所有示例图表已生成');
}
