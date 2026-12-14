# 餐饮技能包执行脚本框架
"""
统一执行脚本框架 - 适用于所有餐饮技能包
功能：数据读取与验证、智能分析执行、输出生成、质量检查
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
import logging

try:
    import pandas as pd
except ImportError:  # 明确报错而非裸 traceback；CLI 以退出码 2 退出
    pd = None  # type: ignore[assignment]

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class SkillExecutor:
    """餐饮技能包统一执行器"""
    
    def __init__(self, skill_name: str, skill_config: Dict[str, Any]):
        """
        初始化执行器
        
        Args:
            skill_name: 技能名称
            skill_config: 技能配置字典
        """
        self.skill_name = skill_name
        self.config = skill_config
        self.data = None
        self.analysis_results = {}
        self.validation_status = {}
        
    def load_data(self, data_source: str) -> pd.DataFrame:
        """
        加载数据（支持Excel、CSV、JSON）
        
        Args:
            data_source: 数据文件路径或数据内容
            
        Returns:
            DataFrame格式的数据
        """
        if pd is None:
            raise RuntimeError("缺少依赖 pandas，无法读取数据；请安装 pandas 后重试")
        try:
            if data_source.endswith('.xlsx') or data_source.endswith('.xls'):
                df = pd.read_excel(data_source)
            elif data_source.endswith('.csv'):
                df = pd.read_csv(data_source)
            elif data_source.endswith('.json'):
                df = pd.read_json(data_source)
            else:
                # 尝试解析为JSON字符串
                try:
                    data = json.loads(data_source)
                    df = pd.DataFrame(data)
                except Exception as exc:
                    raise ValueError(f"不支持的数据格式: {data_source}") from exc
            
            self.data = df
            logger.info(f"成功加载数据: {len(df)} 行, {len(df.columns)} 列")
            return df
            
        except Exception as e:
            logger.error(f"数据加载失败: {str(e)}")
            raise
    
    def validate_data(self, required_columns: List[str]) -> Tuple[bool, Dict[str, Any]]:
        """
        数据验证
        
        Args:
            required_columns: 必需字段列表
            
        Returns:
            (验证是否通过, 验证详情字典)
        """
        if self.data is None:
            return False, {"error": "数据未加载"}
        
        validation_result = {
            "total_rows": len(self.data),
            "total_columns": len(self.data.columns),
            "missing_columns": [],
            "completeness": {},
            "warnings": [],
            "passed": True
        }
        
        # 检查必需字段
        for col in required_columns:
            if col not in self.data.columns:
                validation_result["missing_columns"].append(col)
                validation_result["passed"] = False
        
        # 计算数据完整性
        for col in self.data.columns:
            completeness = (1 - self.data[col].isna().sum() / len(self.data)) * 100
            validation_result["completeness"][col] = round(completeness, 2)
            
            if completeness < 95:
                validation_result["warnings"].append(f"字段 '{col}' 完整性 {completeness:.1f}% 低于95%")
        
        # 总体完整性
        overall_completeness = sum(validation_result["completeness"].values()) / len(validation_result["completeness"])
        validation_result["overall_completeness"] = round(overall_completeness, 2)
        
        if overall_completeness < 95:
            validation_result["passed"] = False
            validation_result["error"] = f"总体数据完整性 {overall_completeness:.1f}% 低于95%"
        
        self.validation_status = validation_result
        return validation_result["passed"], validation_result
    
    def execute_analysis(self, analysis_type: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        执行智能分析
        
        Args:
            analysis_type: 分析类型 (descriptive/diagnostic/predictive/prescriptive)
            params: 分析参数
            
        Returns:
            分析结果字典
        """
        if self.data is None:
            raise ValueError("请先加载数据")
        
        params = params or {}
        
        analysis_methods = {
            "descriptive": self._descriptive_analysis,
            "diagnostic": self._diagnostic_analysis,
            "predictive": self._predictive_analysis,
            "prescriptive": self._prescriptive_analysis
        }
        
        if analysis_type not in analysis_methods:
            raise ValueError(f"未知的分析类型: {analysis_type}")
        
        result = analysis_methods[analysis_type](params)
        self.analysis_results[analysis_type] = result
        
        logger.info(f"完成 {analysis_type} 分析")
        return result
    
    def _descriptive_analysis(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """描述性分析：现状统计和分布"""
        numeric_cols = self.data.select_dtypes(include=['number']).columns
        
        result = {
            "type": "descriptive",
            "summary": {},
            "distributions": {}
        }
        
        for col in numeric_cols:
            result["summary"][col] = {
                "mean": round(self.data[col].mean(), 2),
                "median": round(self.data[col].median(), 2),
                "std": round(self.data[col].std(), 2),
                "min": round(self.data[col].min(), 2),
                "max": round(self.data[col].max(), 2),
                "q25": round(self.data[col].quantile(0.25), 2),
                "q75": round(self.data[col].quantile(0.75), 2)
            }
        
        return result
    
    def _diagnostic_analysis(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """诊断性分析：根因挖掘和异常识别"""
        result = {
            "type": "diagnostic",
            "anomalies": [],
            "root_causes": []
        }
        
        # 异常检测（基于IQR方法）
        numeric_cols = self.data.select_dtypes(include=['number']).columns
        for col in numeric_cols:
            Q1 = self.data[col].quantile(0.25)
            Q3 = self.data[col].quantile(0.75)
            IQR = Q3 - Q1
            lower_bound = Q1 - 1.5 * IQR
            upper_bound = Q3 + 1.5 * IQR
            
            anomalies = self.data[(self.data[col] < lower_bound) | (self.data[col] > upper_bound)]
            if len(anomalies) > 0:
                result["anomalies"].append({
                    "field": col,
                    "count": len(anomalies),
                    "lower_bound": round(lower_bound, 2),
                    "upper_bound": round(upper_bound, 2)
                })
        
        return result
    
    def _predictive_analysis(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """预测性分析：趋势预测和风险预警"""
        result = {
            "type": "predictive",
            "forecasts": [],
            "risks": []
        }
        
        # 简单的趋势预测（基于线性回归）
        # 实际实现应根据具体技能定制
        
        return result
    
    def _prescriptive_analysis(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """规范性分析：改进建议和行动计划"""
        result = {
            "type": "prescriptive",
            "recommendations": [],
            "action_plan": []
        }
        
        # 基于诊断结果生成建议
        # 实际实现应根据具体技能定制
        
        return result
    
    def generate_output(self, output_format: str, template_path: str, output_path: str) -> str:
        """
        生成输出文档
        
        Args:
            output_format: 输出格式 (xlsx/docx/pptx)
            template_path: 模板文件路径
            output_path: 输出文件路径
            
        Returns:
            生成的文件路径
        """
        # 根据输出格式选择生成方法
        if output_format == "xlsx":
            generated = self._generate_excel(template_path, output_path)
        elif output_format == "docx":
            generated = self._generate_word(template_path, output_path)
        elif output_format == "pptx":
            generated = self._generate_pptx(template_path, output_path)
        else:
            raise ValueError(f"不支持的输出格式: {output_format}")
        # 输出验证：生成方法返回后必须确认文件真实存在且非空，杜绝空壳假成功
        target = Path(generated)
        if not target.is_file() or target.stat().st_size == 0:
            raise RuntimeError(f"输出验证失败: {generated} 未生成或为空")
        return generated
    
    def _generate_excel(self, template_path: str, output_path: str) -> str:
        """生成Excel报告"""
        # 实际实现应使用openpyxl或xlsxwriter
        # 这里提供框架逻辑
        
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            # 写入数据
            if self.data is not None:
                self.data.to_excel(writer, sheet_name='原始数据', index=False)
            
            # 写入分析结果
            for analysis_type, result in self.analysis_results.items():
                if isinstance(result, dict):
                    result_df = pd.DataFrame([result])
                    result_df.to_excel(writer, sheet_name=f'{analysis_type}分析', index=False)
        
        logger.info(f"Excel报告已生成: {output_path}")
        return output_path

    def _generate_word(self, template_path: str, output_path: str) -> str:
        """生成Word报告（python-docx 可用时真实写入；缺依赖显式报错，不假成功）"""
        try:
            from docx import Document
        except ImportError as exc:
            raise RuntimeError("缺少依赖 python-docx，无法生成 Word 报告；请安装后重试") from exc
        document = Document()
        document.add_heading("年度运营目标分解报告", level=1)
        document.add_paragraph(f"技能: {self.skill_name}")
        if self.data is not None and pd is not None:
            table = document.add_table(rows=1, cols=len(self.data.columns))
            for index, column in enumerate(self.data.columns):
                table.rows[0].cells[index].text = str(column)
            for _, row in self.data.iterrows():
                cells = table.add_row().cells
                for index, value in enumerate(row):
                    cells[index].text = "" if pd.isna(value) else str(value)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        document.save(output_path)
        logger.info(f"Word报告已生成: {output_path}")
        return output_path

    def _generate_pptx(self, template_path: str, output_path: str) -> str:
        """生成PPT报告（python-pptx 可用时真实写入；缺依赖显式报错，不假成功）"""
        try:
            from pptx import Presentation
        except ImportError as exc:
            raise RuntimeError("缺少依赖 python-pptx，无法生成 PPT 报告；请安装后重试") from exc
        presentation = Presentation()
        slide = presentation.slides.add_slide(presentation.slide_layouts[0])
        slide.shapes.title.text = "年度运营目标分解报告"
        if slide.placeholders is not None and len(slide.placeholders) > 1:
            slide.placeholders[1].text = f"技能: {self.skill_name}"
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        presentation.save(output_path)
        logger.info(f"PPT报告已生成: {output_path}")
        return output_path
    
    def quality_check(self) -> Tuple[bool, List[str]]:
        """
        质量检查
        
        Returns:
            (检查是否通过, 问题列表)
        """
        issues = []
        
        # 检查1: 数据验证是否通过
        if not self.validation_status.get("passed", False):
            issues.append("数据验证未通过")
        
        # 检查2: 是否有分析结果
        if not self.analysis_results:
            issues.append("未执行任何分析")
        
        # 检查3: 关键字段是否完整
        if self.data is not None:
            numeric_cols = self.data.select_dtypes(include=['number']).columns
            if len(numeric_cols) == 0:
                issues.append("数据中缺少数值型字段")
        
        passed = len(issues) == 0
        return passed, issues
    
    def run_full_pipeline(self, data_source: str, required_columns: List[str], 
                         output_formats: List[str], output_dir: str) -> Dict[str, Any]:
        """
        运行完整流程
        
        Args:
            data_source: 数据源
            required_columns: 必需字段
            output_formats: 输出格式列表
            output_dir: 输出目录
            
        Returns:
            执行结果汇总
        """
        results = {
            "skill_name": self.skill_name,
            "start_time": datetime.now().isoformat(),
            "steps": [],
            "outputs": [],
            "status": "running"
        }
        
        try:
            # Step 1: 加载数据
            self.load_data(data_source)
            results["steps"].append({"step": "数据加载", "status": "success"})
            
            # Step 2: 数据验证
            passed, validation = self.validate_data(required_columns)
            results["steps"].append({
                "step": "数据验证", 
                "status": "success" if passed else "warning",
                "details": validation
            })
            
            # Step 3: 执行分析
            for analysis_type in ["descriptive", "diagnostic", "predictive", "prescriptive"]:
                try:
                    self.execute_analysis(analysis_type)
                    results["steps"].append({"step": f"{analysis_type}分析", "status": "success"})
                except Exception as e:
                    results["steps"].append({"step": f"{analysis_type}分析", "status": "error", "error": str(e)})
            
            # Step 4: 生成输出
            output_dir_path = Path(output_dir)
            output_dir_path.mkdir(parents=True, exist_ok=True)
            
            for fmt in output_formats:
                template_path = f"templates/template.{fmt}"
                output_path = output_dir_path / f"{self.skill_name}_report.{fmt}"
                try:
                    generated_path = self.generate_output(fmt, template_path, str(output_path))
                    results["outputs"].append({"format": fmt, "path": generated_path, "status": "success"})
                except Exception as e:
                    results["outputs"].append({"format": fmt, "status": "error", "error": str(e)})
            
            # Step 5: 质量检查
            qc_passed, qc_issues = self.quality_check()
            results["steps"].append({
                "step": "质量检查",
                "status": "success" if qc_passed else "warning",
                "issues": qc_issues
            })
            
            results["status"] = "completed"
            
        except Exception as e:
            results["status"] = "failed"
            results["error"] = str(e)
        
        results["end_time"] = datetime.now().isoformat()
        return results


# 便捷函数
def create_executor(skill_name: str, config: Dict[str, Any] = None) -> SkillExecutor:
    """创建技能执行器实例"""
    config = config or {}
    return SkillExecutor(skill_name, config)


def main(argv: List[str] | None = None) -> int:
    """CLI 入口：退出码 0 = 完成且全部输出已验证；2 = 缺依赖/参数无效；1 = 执行或校验失败。"""
    parser = argparse.ArgumentParser(description="通用餐饮数据执行器（依赖 pandas；目标分解数值请优先用 decompose_targets.py）")
    parser.add_argument("--input", required=True, help="输入数据文件路径，如 evals/fixtures/sample_stores.csv")
    parser.add_argument("--required-columns", default="", help="必需列，逗号分隔，如 store,baseline_revenue")
    parser.add_argument("--output-formats", default="xlsx", help="输出格式列表，逗号分隔，如 xlsx,docx（默认 xlsx）")
    parser.add_argument("--output-dir", default="out", help="输出目录（默认 out）")
    parser.add_argument("--skill-name", default="target-decomposition", help="技能名（默认 target-decomposition）")
    args = parser.parse_args(argv)
    if pd is None:
        print("error: 缺少依赖 pandas，无法执行；请安装 pandas 后重试，或改用 decompose_targets.py", file=sys.stderr)
        return 2
    required = [item.strip() for item in args.required_columns.split(",") if item.strip()]
    formats = [item.strip() for item in args.output_formats.split(",") if item.strip()]
    if not formats:
        print("error: --output-formats 不能为空", file=sys.stderr)
        return 2
    executor = SkillExecutor(args.skill_name, {})
    results = executor.run_full_pipeline(args.input, required, formats, args.output_dir)
    print(json.dumps(results, ensure_ascii=False, default=str, indent=2))
    outputs_ok = all(item.get("status") == "success" for item in results.get("outputs", [])) and bool(results.get("outputs"))
    return 0 if results.get("status") == "completed" and outputs_ok else 1


if __name__ == "__main__":
    sys.exit(main())
