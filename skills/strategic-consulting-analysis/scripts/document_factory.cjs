/**
 * 文档工厂
 * 根据文档类型自动生成专业级文档
 */

const fs = require('fs').promises;
const path = require('path');
const { generateWordReport, generatePPT } = require('./report_generator.cjs');

// 文档模板定义
const DOCUMENT_TEMPLATES = {
    'MBB研究报告': {
        sections: ['封面', '执行摘要', '目录', '行业分析', '企业诊断', '战略规划', '实施路径', '风险与对策', '附录'],
        defaultFormat: 'word',
        charts: ['swot', 'porter', 'strategy_map']
    },
    '商业计划书': {
        sections: ['执行摘要', '市场机会', '产品与服务', '商业模式', '市场策略', '竞争分析', '财务预测', '团队介绍', '融资计划'],
        defaultFormat: 'ppt',
        charts: ['business_model_canvas', 'market_size']
    },
    '胜任力指标定义方案': {
        sections: ['方案概述', '胜任力模型', '指标定义', '评估方法', '实施方案', '附录'],
        defaultFormat: 'word',
        charts: ['competency_matrix']
    },
    '绩效指标设计方案': {
        sections: ['方案概述', 'KPI框架', '指标设计', '目标设定', '评估流程', '实施方案'],
        defaultFormat: 'excel',
        charts: ['kpi_tree', 'scorecard']
    },
    '项目实施方案': {
        sections: ['项目背景', '项目目标', '项目范围', '交付物', '实施计划', '资源配置', '预算', '风险管理', '治理机制'],
        defaultFormat: 'word',
        charts: ['gantt_chart']
    },
    '组织架构方案': {
        sections: ['现状分析', '设计原则', '目标架构', '部门设计', '汇报关系', '过渡方案', '实施计划'],
        defaultFormat: 'ppt',
        charts: ['org_chart']
    },
    '市场洞察报告': {
        sections: ['市场概览', '趋势分析', '竞争格局', '客户洞察', '机会识别', '战略启示'],
        defaultFormat: 'ppt',
        charts: ['market_trends', 'competitive_map']
    },
    '用户观察报告': {
        sections: ['研究方法', '用户画像', '行为观察', '痛点洞察', '需求分析', '设计建议'],
        defaultFormat: 'word',
        charts: ['persona', 'journey_map']
    }
};

/**
 * 文档工厂类
 */
class DocumentFactory {
    constructor(platform = 'stepfun_desktop') {
        this.platform = platform;
        this.outputDir = './outputs';
    }
    
    /**
     * 创建文档
     * @param {string} documentType - 文档类型
     * @param {Object} data - 文档数据
     * @param {Object} options - 选项
     * @returns {Promise<Object>} 生成的文档信息
     */
    async createDocument(documentType, data, options = {}) {
        const template = DOCUMENT_TEMPLATES[documentType];
        
        if (!template) {
            throw new Error(`不支持的文档类型: ${documentType}`);
        }
        
        console.log(`开始生成文档: ${documentType}`);
        
        // 准备文档数据
        const documentData = this.prepareDocumentData(documentType, data, template);
        
        // 选择格式
        const format = options.format || template.defaultFormat;
        
        // 生成文档
        let outputPath;
        switch (format) {
            case 'word':
                outputPath = await this.generateWord(documentData, options);
                break;
            case 'ppt':
                outputPath = await this.generatePPT(documentData, options);
                break;
            case 'markdown':
                outputPath = await this.generateMarkdown(documentData, options);
                break;
            case 'json':
                outputPath = await this.generateJSON(documentData, options);
                break;
            default:
                throw new Error(`不支持的格式: ${format}`);
        }
        
        console.log(`文档生成完成: ${outputPath}`);
        
        return {
            type: documentType,
            format: format,
            path: outputPath,
            sections: template.sections,
            charts: template.charts,
            generatedAt: new Date().toISOString()
        };
    }
    
    /**
     * 准备文档数据
     */
    prepareDocumentData(documentType, data, template) {
        return {
            reportTitle: data.title || `${documentType}`,
            clientName: data.client || '[客户名称]',
            industry: data.industry || '[行业]',
            date: data.date || new Date().toLocaleDateString('zh-CN'),
            executiveSummary: {
                overview: data.overview || '本报告基于深入的行业研究和企业诊断...',
                keyFindings: data.findings || [],
                recommendations: data.recommendations || []
            },
            companyDiagnosis: {
                swot: data.swot || {
                    strengths: ['优势1', '优势2', '优势3'],
                    weaknesses: ['劣势1', '劣势2', '劣势3'],
                    opportunities: ['机会1', '机会2', '机会3'],
                    threats: ['威胁1', '威胁2', '威胁3']
                }
            },
            strategy: {
                positioning: data.positioning || '[战略定位]',
                goals: data.goals || []
            },
            implementation: {
                actions: data.actions || []
            }
        };
    }
    
    /**
     * 生成Word文档
     */
    async generateWord(data, options) {
        const timestamp = Date.now();
        const filename = `${data.reportTitle}_${timestamp}.docx`;
        const outputPath = path.join(this.outputDir, filename);
        
        // 确保输出目录存在
        await fs.mkdir(this.outputDir, { recursive: true });
        
        await generateWordReport(data, outputPath);
        
        return outputPath;
    }
    
    /**
     * 生成PPT演示
     */
    async generatePPT(data, options) {
        const timestamp = Date.now();
        const filename = `${data.reportTitle}_${timestamp}.pptx`;
        const outputPath = path.join(this.outputDir, filename);
        
        await fs.mkdir(this.outputDir, { recursive: true });
        
        await generatePPT(data, outputPath);
        
        return outputPath;
    }
    
    /**
     * 生成Markdown
     */
    async generateMarkdown(data, options) {
        const timestamp = Date.now();
        const filename = `${data.reportTitle}_${timestamp}.md`;
        const outputPath = path.join(this.outputDir, filename);
        
        await fs.mkdir(this.outputDir, { recursive: true });
        
        let markdown = `# ${data.reportTitle}\n\n`;
        markdown += `**客户**: ${data.clientName}\n\n`;
        markdown += `**行业**: ${data.industry}\n\n`;
        markdown += `**日期**: ${data.date}\n\n`;
        
        markdown += `## 执行摘要\n\n`;
        markdown += `${data.executiveSummary.overview}\n\n`;
        
        if (data.executiveSummary.keyFindings.length > 0) {
            markdown += `### 核心发现\n\n`;
            data.executiveSummary.keyFindings.forEach(finding => {
                markdown += `- ${finding}\n`;
            });
            markdown += '\n';
        }
        
        if (data.executiveSummary.recommendations.length > 0) {
            markdown += `### 战略建议\n\n`;
            data.executiveSummary.recommendations.forEach((rec, index) => {
                markdown += `${index + 1}. ${rec}\n`;
            });
            markdown += '\n';
        }
        
        await fs.writeFile(outputPath, markdown, 'utf8');
        
        return outputPath;
    }
    
    /**
     * 生成JSON
     */
    async generateJSON(data, options) {
        const timestamp = Date.now();
        const filename = `${data.reportTitle}_${timestamp}.json`;
        const outputPath = path.join(this.outputDir, filename);
        
        await fs.mkdir(this.outputDir, { recursive: true });
        
        await fs.writeFile(outputPath, JSON.stringify(data, null, 2), 'utf8');
        
        return outputPath;
    }
    
    /**
     * 获取支持的文档类型
     */
    getSupportedDocumentTypes() {
        return Object.keys(DOCUMENT_TEMPLATES);
    }
    
    /**
     * 获取文档模板信息
     */
    getDocumentTemplate(documentType) {
        return DOCUMENT_TEMPLATES[documentType];
    }
}

// 导出
module.exports = { DocumentFactory, DOCUMENT_TEMPLATES };

// 如果直接运行
if (require.main === module) {
    (async () => {
        const factory = new DocumentFactory();
        
        // 示例数据
        const testData = {
            title: '示例企业战略分析报告',
            client: '示例企业',
            industry: '餐饮行业',
            overview: '本报告为示例企业提供了全面的战略分析和转型建议。',
            findings: [
                '市场机会：消费升级趋势明显',
                '竞争态势：行业集中度低',
                '企业优势：品牌知名度高'
            ],
            recommendations: [
                '聚焦高端市场，提升品牌价值',
                '优化供应链，提升运营效率',
                '数字化升级，提升客户体验'
            ],
            swot: {
                strengths: ['品牌知名度高', '供应链成熟', '管理团队经验丰富'],
                weaknesses: ['数字化程度低', '会员体系不完善', '运营效率有待提升'],
                opportunities: ['消费升级趋势', '外卖市场增长', '下沉市场机会'],
                threats: ['竞争加剧', '成本上升', '消费者口味变化']
            }
        };
        
        try {
            // 生成Word报告
            const wordResult = await factory.createDocument('MBB研究报告', testData, { format: 'word' });
            console.log('Word报告生成成功:', wordResult);
            
            // 生成Markdown
            const mdResult = await factory.createDocument('MBB研究报告', testData, { format: 'markdown' });
            console.log('Markdown生成成功:', mdResult);
            
            // 生成JSON
            const jsonResult = await factory.createDocument('MBB研究报告', testData, { format: 'json' });
            console.log('JSON生成成功:', jsonResult);
            
        } catch (error) {
            console.error('生成失败:', error);
            process.exitCode = 1;
        }
    })();
}
