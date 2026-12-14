const pptxgen = require('pptxgenjs');
const fs = require('fs');
const path = require('path');

// 创建战略咨询PPT模板
async function createPPTTemplate() {
    const pptx = new pptxgen();
    
    // 设置演示文稿属性
    pptx.layout = 'LAYOUT_16x9';
    pptx.author = '战略咨询分析系统';
    pptx.title = '战略咨询分析报告';
    pptx.subject = '战略咨询分析';
    
    // 定义配色方案
    const colors = {
        primary: '1F4E79',    // 深蓝
        secondary: '2E75B6',  // 中蓝
        accent: '5B9BD5',     // 浅蓝
        text: '333333',       // 深灰
        light: 'F5F5F5',      // 浅灰
        white: 'FFFFFF'
    };
    
    // 幻灯片1: 封面
    const slide1 = pptx.addSlide();
    slide1.background = { color: colors.white };
    
    // 标题背景条
    slide1.addShape(pptx.shapes.RECTANGLE, {
        x: 0, y: 0, w: '100%', h: 2.5,
        fill: { color: colors.primary }
    });
    
    slide1.addText('战略咨询分析报告', {
        x: 0, y: 0.8, w: '100%', h: 1,
        fontSize: 44, bold: true, color: colors.white,
        align: 'center', fontFace: 'Microsoft YaHei'
    });
    
    slide1.addText('[报告副标题]', {
        x: 0, y: 3.5, w: '100%', h: 0.8,
        fontSize: 24, color: colors.secondary,
        align: 'center', fontFace: 'Microsoft YaHei'
    });
    
    slide1.addText('行业：[目标行业]', {
        x: 0, y: 5, w: '100%', h: 0.5,
        fontSize: 18, color: colors.text,
        align: 'center', fontFace: 'Microsoft YaHei'
    });
    
    slide1.addText('企业：[目标企业]', {
        x: 0, y: 5.6, w: '100%', h: 0.5,
        fontSize: 18, color: colors.text,
        align: 'center', fontFace: 'Microsoft YaHei'
    });
    
    slide1.addText('报告日期：[日期]', {
        x: 0, y: 6.2, w: '100%', h: 0.5,
        fontSize: 16, color: '666666',
        align: 'center', fontFace: 'Microsoft YaHei'
    });
    
    // 幻灯片2: 目录
    const slide2 = pptx.addSlide();
    slide2.background = { color: colors.white };
    
    slide2.addText('目录', {
        x: 0.5, y: 0.5, w: '90%', h: 0.8,
        fontSize: 36, bold: true, color: colors.primary,
        fontFace: 'Microsoft YaHei'
    });
    
    const tocItems = [
        '一、执行摘要',
        '二、行业分析',
        '三、竞争分析',
        '四、企业分析',
        '五、战略规划',
        '六、战略解码',
        '七、风险与对策',
        '八、结论与建议'
    ];
    
    tocItems.forEach((item, index) => {
        slide2.addText(item, {
            x: 0.8, y: 1.5 + index * 0.6, w: '80%', h: 0.5,
            fontSize: 20, color: colors.text,
            fontFace: 'Microsoft YaHei'
        });
    });
    
    // 幻灯片3: 执行摘要
    const slide3 = pptx.addSlide();
    slide3.background = { color: colors.white };
    
    // 标题栏
    slide3.addShape(pptx.shapes.RECTANGLE, {
        x: 0, y: 0, w: '100%', h: 1.2,
        fill: { color: colors.primary }
    });
    
    slide3.addText('一、执行摘要', {
        x: 0.5, y: 0.3, w: '90%', h: 0.6,
        fontSize: 28, bold: true, color: colors.white,
        fontFace: 'Microsoft YaHei'
    });
    
    slide3.addText('核心发现：', {
        x: 0.5, y: 1.5, w: '90%', h: 0.5,
        fontSize: 22, bold: true, color: colors.secondary,
        fontFace: 'Microsoft YaHei'
    });
    
    slide3.addText('[在此输入核心发现内容]', {
        x: 0.5, y: 2.1, w: '90%', h: 1,
        fontSize: 16, color: colors.text,
        fontFace: 'Microsoft YaHei'
    });
    
    slide3.addText('关键结论：', {
        x: 0.5, y: 3.2, w: '90%', h: 0.5,
        fontSize: 22, bold: true, color: colors.secondary,
        fontFace: 'Microsoft YaHei'
    });
    
    slide3.addText('[在此输入关键结论]', {
        x: 0.5, y: 3.8, w: '90%', h: 1,
        fontSize: 16, color: colors.text,
        fontFace: 'Microsoft YaHei'
    });
    
    slide3.addText('主要建议：', {
        x: 0.5, y: 4.9, w: '90%', h: 0.5,
        fontSize: 22, bold: true, color: colors.secondary,
        fontFace: 'Microsoft YaHei'
    });
    
    slide3.addText('[在此输入主要建议]', {
        x: 0.5, y: 5.5, w: '90%', h: 1,
        fontSize: 16, color: colors.text,
        fontFace: 'Microsoft YaHei'
    });
    
    // 幻灯片4: 行业分析框架
    const slide4 = pptx.addSlide();
    slide4.background = { color: colors.white };
    
    slide4.addShape(pptx.shapes.RECTANGLE, {
        x: 0, y: 0, w: '100%', h: 1.2,
        fill: { color: colors.primary }
    });
    
    slide4.addText('二、行业分析', {
        x: 0.5, y: 0.3, w: '90%', h: 0.6,
        fontSize: 28, bold: true, color: colors.white,
        fontFace: 'Microsoft YaHei'
    });
    
    // 创建两列布局
    slide4.addText('2.1 行业概况', {
        x: 0.5, y: 1.5, w: '45%', h: 0.5,
        fontSize: 20, bold: true, color: colors.secondary,
        fontFace: 'Microsoft YaHei'
    });
    
    slide4.addText('[行业规模、增长率]', {
        x: 0.5, y: 2.1, w: '45%', h: 2,
        fontSize: 14, color: colors.text,
        fontFace: 'Microsoft YaHei'
    });
    
    slide4.addText('2.2 市场结构', {
        x: 5.5, y: 1.5, w: '45%', h: 0.5,
        fontSize: 20, bold: true, color: colors.secondary,
        fontFace: 'Microsoft YaHei'
    });
    
    slide4.addText('[市场集中度、细分市场]', {
        x: 5.5, y: 2.1, w: '45%', h: 2,
        fontSize: 14, color: colors.text,
        fontFace: 'Microsoft YaHei'
    });
    
    slide4.addText('2.3 发展趋势', {
        x: 0.5, y: 4.2, w: '45%', h: 0.5,
        fontSize: 20, bold: true, color: colors.secondary,
        fontFace: 'Microsoft YaHei'
    });
    
    slide4.addText('[行业趋势、技术变革]', {
        x: 0.5, y: 4.8, w: '45%', h: 2,
        fontSize: 14, color: colors.text,
        fontFace: 'Microsoft YaHei'
    });
    
    // 幻灯片5: 波特五力分析
    const slide5 = pptx.addSlide();
    slide5.background = { color: colors.white };
    
    slide5.addShape(pptx.shapes.RECTANGLE, {
        x: 0, y: 0, w: '100%', h: 1.2,
        fill: { color: colors.primary }
    });
    
    slide5.addText('三、竞争分析 - 波特五力模型', {
        x: 0.5, y: 0.3, w: '90%', h: 0.6,
        fontSize: 28, bold: true, color: colors.white,
        fontFace: 'Microsoft YaHei'
    });
    
    // 五力分析表格
    const fiveForcesData = [
        ['竞争力量', '强度', '关键驱动因素'],
        ['供应商议价能力', '[高/中/低]', '[说明]'],
        ['购买者议价能力', '[高/中/低]', '[说明]'],
        ['新进入者威胁', '[高/中/低]', '[说明]'],
        ['替代品威胁', '[高/中/低]', '[说明]'],
        ['行业内竞争', '[高/中/低]', '[说明]']
    ];
    
    slide5.addTable(fiveForcesData, {
        x: 0.5, y: 1.5, w: 9,
        colW: [3, 1.5, 4.5],
        fontSize: 14,
        fontFace: 'Microsoft YaHei',
        border: { type: 'solid', pt: 1, color: 'CCCCCC' },
        fill: { color: colors.light },
        color: colors.text,
        bold: true,
        rowH: 0.6
    });
    
    // 幻灯片6: SWOT分析
    const slide6 = pptx.addSlide();
    slide6.background = { color: colors.white };
    
    slide6.addShape(pptx.shapes.RECTANGLE, {
        x: 0, y: 0, w: '100%', h: 1.2,
        fill: { color: colors.primary }
    });
    
    slide6.addText('四、企业分析 - SWOT分析', {
        x: 0.5, y: 0.3, w: '90%', h: 0.6,
        fontSize: 28, bold: true, color: colors.white,
        fontFace: 'Microsoft YaHei'
    });
    
    // SWOT四象限
    const swotBoxW = 4.5;
    const swotBoxH = 2.5;
    
    // 优势
    slide6.addShape(pptx.shapes.RECTANGLE, {
        x: 0.3, y: 1.5, w: swotBoxW, h: swotBoxH,
        fill: { color: 'E8F5E9' }
    });
    slide6.addText('优势 (S)', {
        x: 0.3, y: 1.6, w: swotBoxW, h: 0.4,
        fontSize: 18, bold: true, color: '2E7D32',
        align: 'center', fontFace: 'Microsoft YaHei'
    });
    slide6.addText('[优势内容]', {
        x: 0.5, y: 2.1, w: swotBoxW - 0.4, h: 1.8,
        fontSize: 12, color: colors.text,
        fontFace: 'Microsoft YaHei'
    });
    
    // 劣势
    slide6.addShape(pptx.shapes.RECTANGLE, {
        x: 5.2, y: 1.5, w: swotBoxW, h: swotBoxH,
        fill: { color: 'FFEBEE' }
    });
    slide6.addText('劣势 (W)', {
        x: 5.2, y: 1.6, w: swotBoxW, h: 0.4,
        fontSize: 18, bold: true, color: 'C62828',
        align: 'center', fontFace: 'Microsoft YaHei'
    });
    slide6.addText('[劣势内容]', {
        x: 5.4, y: 2.1, w: swotBoxW - 0.4, h: 1.8,
        fontSize: 12, color: colors.text,
        fontFace: 'Microsoft YaHei'
    });
    
    // 机会
    slide6.addShape(pptx.shapes.RECTANGLE, {
        x: 0.3, y: 4.2, w: swotBoxW, h: swotBoxH,
        fill: { color: 'E3F2FD' }
    });
    slide6.addText('机会 (O)', {
        x: 0.3, y: 4.3, w: swotBoxW, h: 0.4,
        fontSize: 18, bold: true, color: '1565C0',
        align: 'center', fontFace: 'Microsoft YaHei'
    });
    slide6.addText('[机会内容]', {
        x: 0.5, y: 4.8, w: swotBoxW - 0.4, h: 1.8,
        fontSize: 12, color: colors.text,
        fontFace: 'Microsoft YaHei'
    });
    
    // 威胁
    slide6.addShape(pptx.shapes.RECTANGLE, {
        x: 5.2, y: 4.2, w: swotBoxW, h: swotBoxH,
        fill: { color: 'FFF3E0' }
    });
    slide6.addText('威胁 (T)', {
        x: 5.2, y: 4.3, w: swotBoxW, h: 0.4,
        fontSize: 18, bold: true, color: 'EF6C00',
        align: 'center', fontFace: 'Microsoft YaHei'
    });
    slide6.addText('[威胁内容]', {
        x: 5.4, y: 4.8, w: swotBoxW - 0.4, h: 1.8,
        fontSize: 12, color: colors.text,
        fontFace: 'Microsoft YaHei'
    });
    
    // 幻灯片7: 战略规划
    const slide7 = pptx.addSlide();
    slide7.background = { color: colors.white };
    
    slide7.addShape(pptx.shapes.RECTANGLE, {
        x: 0, y: 0, w: '100%', h: 1.2,
        fill: { color: colors.primary }
    });
    
    slide7.addText('五、战略规划', {
        x: 0.5, y: 0.3, w: '90%', h: 0.6,
        fontSize: 28, bold: true, color: colors.white,
        fontFace: 'Microsoft YaHei'
    });
    
    slide7.addText('5.1 战略定位', {
        x: 0.5, y: 1.5, w: '90%', h: 0.5,
        fontSize: 22, bold: true, color: colors.secondary,
        fontFace: 'Microsoft YaHei'
    });
    
    slide7.addText('[战略定位描述]', {
        x: 0.5, y: 2.1, w: '90%', h: 1,
        fontSize: 16, color: colors.text,
        fontFace: 'Microsoft YaHei'
    });
    
    slide7.addText('5.2 战略目标', {
        x: 0.5, y: 3.2, w: '90%', h: 0.5,
        fontSize: 22, bold: true, color: colors.secondary,
        fontFace: 'Microsoft YaHei'
    });
    
    slide7.addText('[短期/中期/长期目标]', {
        x: 0.5, y: 3.8, w: '90%', h: 1,
        fontSize: 16, color: colors.text,
        fontFace: 'Microsoft YaHei'
    });
    
    slide7.addText('5.3 战略举措', {
        x: 0.5, y: 4.9, w: '90%', h: 0.5,
        fontSize: 22, bold: true, color: colors.secondary,
        fontFace: 'Microsoft YaHei'
    });
    
    slide7.addText('[关键战略举措]', {
        x: 0.5, y: 5.5, w: '90%', h: 1,
        fontSize: 16, color: colors.text,
        fontFace: 'Microsoft YaHei'
    });
    
    // 幻灯片8: 战略解码
    const slide8 = pptx.addSlide();
    slide8.background = { color: colors.white };
    
    slide8.addShape(pptx.shapes.RECTANGLE, {
        x: 0, y: 0, w: '100%', h: 1.2,
        fill: { color: colors.primary }
    });
    
    slide8.addText('六、战略解码 - 平衡计分卡', {
        x: 0.5, y: 0.3, w: '90%', h: 0.6,
        fontSize: 28, bold: true, color: colors.white,
        fontFace: 'Microsoft YaHei'
    });
    
    // BSC四维度
    const bscData = [
        ['维度', '战略目标', 'KPI指标', '目标值'],
        ['财务维度', '[目标]', '[指标]', '[值]'],
        ['客户维度', '[目标]', '[指标]', '[值]'],
        ['内部流程维度', '[目标]', '[指标]', '[值]'],
        ['学习与成长维度', '[目标]', '[指标]', '[值]']
    ];
    
    slide8.addTable(bscData, {
        x: 0.5, y: 1.5, w: 9,
        colW: [2, 3, 2.5, 1.5],
        fontSize: 14,
        fontFace: 'Microsoft YaHei',
        border: { type: 'solid', pt: 1, color: 'CCCCCC' },
        fill: { color: colors.light },
        color: colors.text,
        bold: true,
        rowH: 0.8
    });
    
    // 幻灯片9: 行动计划
    const slide9 = pptx.addSlide();
    slide9.background = { color: colors.white };
    
    slide9.addShape(pptx.shapes.RECTANGLE, {
        x: 0, y: 0, w: '100%', h: 1.2,
        fill: { color: colors.primary }
    });
    
    slide9.addText('七、行动计划', {
        x: 0.5, y: 0.3, w: '90%', h: 0.6,
        fontSize: 28, bold: true, color: colors.white,
        fontFace: 'Microsoft YaHei'
    });
    
    const actionData = [
        ['序号', '战略举措', '责任人', '时间表', '预期成果'],
        ['1', '[举措1]', '[责任人]', '[时间]', '[成果]'],
        ['2', '[举措2]', '[责任人]', '[时间]', '[成果]'],
        ['3', '[举措3]', '[责任人]', '[时间]', '[成果]'],
        ['4', '[举措4]', '[责任人]', '[时间]', '[成果]'],
        ['5', '[举措5]', '[责任人]', '[时间]', '[成果]']
    ];
    
    slide9.addTable(actionData, {
        x: 0.5, y: 1.5, w: 9,
        colW: [0.8, 3.5, 1.5, 1.5, 1.7],
        fontSize: 12,
        fontFace: 'Microsoft YaHei',
        border: { type: 'solid', pt: 1, color: 'CCCCCC' },
        fill: { color: colors.light },
        color: colors.text,
        bold: true,
        rowH: 0.6
    });
    
    // 幻灯片10: 总结
    const slide10 = pptx.addSlide();
    slide10.background = { color: colors.white };
    
    slide10.addShape(pptx.shapes.RECTANGLE, {
        x: 0, y: 0, w: '100%', h: 1.2,
        fill: { color: colors.primary }
    });
    
    slide10.addText('八、结论与建议', {
        x: 0.5, y: 0.3, w: '90%', h: 0.6,
        fontSize: 28, bold: true, color: colors.white,
        fontFace: 'Microsoft YaHei'
    });
    
    slide10.addText('核心结论', {
        x: 0.5, y: 1.5, w: '90%', h: 0.5,
        fontSize: 22, bold: true, color: colors.secondary,
        fontFace: 'Microsoft YaHei'
    });
    
    slide10.addText('[核心结论内容]', {
        x: 0.5, y: 2.1, w: '90%', h: 1.5,
        fontSize: 16, color: colors.text,
        fontFace: 'Microsoft YaHei'
    });
    
    slide10.addText('下一步行动', {
        x: 0.5, y: 3.8, w: '90%', h: 0.5,
        fontSize: 22, bold: true, color: colors.secondary,
        fontFace: 'Microsoft YaHei'
    });
    
    slide10.addText('[下一步行动建议]', {
        x: 0.5, y: 4.4, w: '90%', h: 1.5,
        fontSize: 16, color: colors.text,
        fontFace: 'Microsoft YaHei'
    });
    
    // 保存PPT
    await pptx.writeFile({ fileName: 'ppt_template.pptx' });
    console.log('PPT模板已生成：ppt_template.pptx');
}

createPPTTemplate().catch(err => {
    console.error('PPT模板生成失败:', err);
    process.exitCode = 1;
});
