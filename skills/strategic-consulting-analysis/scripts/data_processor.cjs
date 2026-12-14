/**
 * 数据处理工具
 * 处理行业数据、财务数据、对标数据
 */

const fs = require('fs');
const path = require('path');

/**
 * 加载行业数据库
 * @param {string} industry - 行业名称
 * @returns {Object} 行业数据
 */
function loadIndustryDatabase(industry) {
    const dbPath = path.join(__dirname, '..', 'references', 'industry_database.md');
    
    if (!fs.existsSync(dbPath)) {
        console.warn('行业数据库不存在');
        return null;
    }
    
    const content = fs.readFileSync(dbPath, 'utf8');
    
    // 解析行业数据
    const industryData = {};
    
    // 根据行业名称提取对应数据
    const industryMap = {
        '餐饮': 'catering',
        '酒店': 'hospitality',
        '文旅': 'tourism',
        '电商': 'ecommerce',
        '美容': 'beauty',
        '新零售': 'new_retail',
        '医疗健康': 'healthcare'
    };
    
    const key = industryMap[industry];
    if (!key) {
        console.warn(`未找到行业: ${industry}`);
        return null;
    }
    
    // 提取关键指标
    const patterns = {
        marketSize: /#{1,3}\s*1\.1\s*整体市场[\s\S]*?\|[^|]+\|[^|]+\|[^|]+\|/g,
        keyMetrics: /#{1,3}\s*1\.2\s*细分业态指标[\s\S]*?(?=#{1,3}|$)/,
        benchmarks: /#{1,3}\s*标杆企业[\s\S]*?(?=#{1,3}|$)/
    };
    
    return {
        industry: industry,
        key: key,
        raw: content,
        extracted: extractMetrics(content, industry)
    };
}

/**
 * 提取指标数据
 * @param {string} content - 数据库内容
 * @param {string} industry - 行业
 * @returns {Object} 提取的指标
 */
function extractMetrics(content, industry) {
    const metrics = {};
    
    // 提取表格数据
    const tableRegex = /\|([^|]+)\|([^|]+)\|([^|]+)\|/g;
    let match;
    
    while ((match = tableRegex.exec(content)) !== null) {
        const key = match[1].trim();
        const value = match[2].trim();
        const benchmark = match[3].trim();
        
        if (key && !key.includes('---') && !key.includes('指标')) {
            metrics[key] = {
                value: value,
                benchmark: benchmark
            };
        }
    }
    
    return metrics;
}

/**
 * 计算财务指标
 * @param {Object} financialData - 财务数据
 * @returns {Object} 计算后的指标
 */
function calculateFinancialMetrics(financialData) {
    const {
        revenue,
        cost,
        grossProfit,
        operatingExpenses,
        netProfit,
        totalAssets,
        equity
    } = financialData;
    
    return {
        // 盈利能力
        grossMargin: grossProfit && revenue ? ((grossProfit / revenue) * 100).toFixed(2) + '%' : null,
        netMargin: netProfit && revenue ? ((netProfit / revenue) * 100).toFixed(2) + '%' : null,
        roe: netProfit && equity ? ((netProfit / equity) * 100).toFixed(2) + '%' : null,
        roa: netProfit && totalAssets ? ((netProfit / totalAssets) * 100).toFixed(2) + '%' : null,
        
        // 运营效率
        assetTurnover: revenue && totalAssets ? (revenue / totalAssets).toFixed(2) : null,
        
        // 成本结构
        costRatio: cost && revenue ? ((cost / revenue) * 100).toFixed(2) + '%' : null,
        opexRatio: operatingExpenses && revenue ? ((operatingExpenses / revenue) * 100).toFixed(2) + '%' : null
    };
}

/**
 * 行业对标分析
 * @param {Object} companyData - 企业数据
 * @param {Object} industryBenchmark - 行业基准
 * @returns {Object} 对标结果
 */
function benchmarkAnalysis(companyData, industryBenchmark) {
    const results = {};
    
    for (const [key, value] of Object.entries(companyData)) {
        const benchmark = industryBenchmark[key];
        if (benchmark) {
            const companyValue = parseFloat(value);
            const benchmarkValue = parseFloat(benchmark.value);
            const benchmarkAvg = parseFloat(benchmark.benchmark);
            
            let status = 'normal';
            let gap = 0;
            
            if (!isNaN(companyValue) && !isNaN(benchmarkValue)) {
                gap = ((companyValue - benchmarkValue) / benchmarkValue * 100).toFixed(2);
                
                if (gap > 10) {
                    status = 'above';
                } else if (gap < -10) {
                    status = 'below';
                }
            }
            
            results[key] = {
                company: value,
                benchmark: benchmark.value,
                industryAvg: benchmark.benchmark,
                gap: gap + '%',
                status: status
            };
        }
    }
    
    return results;
}

/**
 * 生成对比表格数据
 * @param {Object} benchmarkResults - 对标结果
 * @returns {Array} 表格数据
 */
function generateComparisonTable(benchmarkResults) {
    const headers = ['指标', '企业值', '行业平均', '标杆值', '差距', '评价'];
    const rows = [headers];
    
    for (const [key, data] of Object.entries(benchmarkResults)) {
        const evaluation = data.status === 'above' ? '优秀' : 
                          data.status === 'below' ? '待改进' : '正常';
        
        rows.push([
            key,
            data.company,
            data.industryAvg,
            data.benchmark,
            data.gap,
            evaluation
        ]);
    }
    
    return rows;
}

/**
 * 趋势分析
 * @param {Array} historicalData - 历史数据数组
 * @returns {Object} 趋势分析结果
 */
function trendAnalysis(historicalData) {
    if (!historicalData || historicalData.length < 2) {
        return { trend: 'insufficient_data', growth: 0 };
    }
    
    const values = historicalData.map(d => parseFloat(d.value));
    const firstValue = values[0];
    const lastValue = values[values.length - 1];
    
    const growth = ((lastValue - firstValue) / firstValue * 100).toFixed(2);
    
    let trend = 'stable';
    if (growth > 10) {
        trend = 'rapid_growth';
    } else if (growth > 0) {
        trend = 'growth';
    } else if (growth < -10) {
        trend = 'rapid_decline';
    } else if (growth < 0) {
        trend = 'decline';
    }
    
    // 计算CAGR（复合年增长率）
    const years = historicalData.length - 1;
    const cagr = ((Math.pow(lastValue / firstValue, 1 / years) - 1) * 100).toFixed(2);
    
    return {
        trend: trend,
        growth: growth + '%',
        cagr: cagr + '%',
        values: values
    };
}

/**
 * 评分卡计算
 * @param {Object} metrics - 各项指标
 * @param {Object} weights - 权重配置
 * @returns {Object} 评分结果
 */
function calculateScorecard(metrics, weights) {
    let totalScore = 0;
    let totalWeight = 0;
    const details = {};
    
    for (const [key, config] of Object.entries(weights)) {
        const value = metrics[key];
        if (value !== undefined && value !== null) {
            const score = calculateMetricScore(value, config);
            const weightedScore = score * config.weight;
            
            totalScore += weightedScore;
            totalWeight += config.weight;
            
            details[key] = {
                value: value,
                score: score,
                weight: config.weight,
                weightedScore: weightedScore
            };
        }
    }
    
    const finalScore = totalWeight > 0 ? (totalScore / totalWeight * 100).toFixed(2) : 0;
    
    let grade = 'C';
    if (finalScore >= 90) {
        grade = 'A+';
    } else if (finalScore >= 80) {
        grade = 'A';
    } else if (finalScore >= 70) {
        grade = 'B';
    } else if (finalScore >= 60) {
        grade = 'C';
    } else {
        grade = 'D';
    }
    
    return {
        totalScore: finalScore,
        grade: grade,
        details: details
    };
}

/**
 * 计算单项指标得分
 * @param {number} value - 指标值
 * @param {Object} config - 配置
 * @returns {number} 得分(0-1)
 */
function calculateMetricScore(value, config) {
    const numValue = parseFloat(value);
    
    if (isNaN(numValue)) {
        return 0.5; // 默认值
    }
    
    const { min, max, target, direction } = config;
    
    if (direction === 'higher_better') {
        if (numValue >= target) {
            return 1;
        } else if (numValue <= min) {
            return 0;
        } else {
            return (numValue - min) / (target - min);
        }
    } else if (direction === 'lower_better') {
        if (numValue <= target) {
            return 1;
        } else if (numValue >= max) {
            return 0;
        } else {
            return (max - numValue) / (max - target);
        }
    } else {
        // 越接近target越好
        const range = max - min;
        const distance = Math.abs(numValue - target);
        return Math.max(0, 1 - distance / range);
    }
}

/**
 * 数据验证
 * @param {Object} data - 数据对象
 * @param {Array} requiredFields - 必填字段
 * @returns {Object} 验证结果
 */
function validateData(data, requiredFields) {
    const missing = [];
    const invalid = [];
    
    for (const field of requiredFields) {
        if (data[field] === undefined || data[field] === null || data[field] === '') {
            missing.push(field);
        } else if (typeof data[field] === 'number' && isNaN(data[field])) {
            invalid.push(field);
        }
    }
    
    return {
        valid: missing.length === 0 && invalid.length === 0,
        missing: missing,
        invalid: invalid
    };
}

/**
 * 数据格式化
 * @param {Object} data - 原始数据
 * @param {Object} formatConfig - 格式配置
 * @returns {Object} 格式化后的数据
 */
function formatData(data, formatConfig) {
    const formatted = {};
    
    for (const [key, value] of Object.entries(data)) {
        const config = formatConfig[key];
        
        if (config) {
            if (config.type === 'percentage') {
                formatted[key] = (parseFloat(value) * 100).toFixed(config.decimals || 2) + '%';
            } else if (config.type === 'currency') {
                formatted[key] = (config.prefix || '¥') + parseFloat(value).toFixed(config.decimals || 2);
            } else if (config.type === 'number') {
                formatted[key] = parseFloat(value).toFixed(config.decimals || 0);
            } else {
                formatted[key] = value;
            }
        } else {
            formatted[key] = value;
        }
    }
    
    return formatted;
}

/**
 * 生成数据摘要
 * @param {Object} data - 数据对象
 * @returns {string} 摘要文本
 */
function generateDataSummary(data) {
    const parts = [];
    
    for (const [key, value] of Object.entries(data)) {
        if (value !== undefined && value !== null) {
            parts.push(`${key}: ${value}`);
        }
    }
    
    return parts.join('，');
}

// 导出函数
module.exports = {
    loadIndustryDatabase,
    extractMetrics,
    calculateFinancialMetrics,
    benchmarkAnalysis,
    generateComparisonTable,
    trendAnalysis,
    calculateScorecard,
    calculateMetricScore,
    validateData,
    formatData,
    generateDataSummary
};

// 如果直接运行
if (require.main === module) {
    // 示例：财务指标计算
    const financialData = {
        revenue: 100000000,
        cost: 60000000,
        grossProfit: 40000000,
        operatingExpenses: 25000000,
        netProfit: 15000000,
        totalAssets: 200000000,
        equity: 100000000
    };
    
    const metrics = calculateFinancialMetrics(financialData);
    console.log('财务指标计算结果:');
    console.log(metrics);
    
    // 示例：趋势分析
    const historicalData = [
        { year: '2022', value: 80 },
        { year: '2023', value: 90 },
        { year: '2024', value: 100 }
    ];
    
    const trend = trendAnalysis(historicalData);
    console.log('\n趋势分析结果:');
    console.log(trend);
    
    // 示例：评分卡计算
    const scoreMetrics = {
        revenue_growth: 15,
        profit_margin: 20,
        customer_satisfaction: 85
    };
    
    const weights = {
        revenue_growth: { weight: 0.3, min: 0, max: 30, target: 20, direction: 'higher_better' },
        profit_margin: { weight: 0.4, min: 5, max: 30, target: 25, direction: 'higher_better' },
        customer_satisfaction: { weight: 0.3, min: 60, max: 100, target: 90, direction: 'higher_better' }
    };
    
    const scorecard = calculateScorecard(scoreMetrics, weights);
    console.log('\n评分卡结果:');
    console.log(scorecard);
}
