# 数据验证器
"""
数据质量验证模块 - 适用于所有餐饮技能包
功能：数据完整性检查、字段验证、异常检测、质量评分
"""

from __future__ import annotations

import argparse
import json
import sys

try:
    import pandas as pd
    import numpy as np
except ImportError:  # 明确报错而非裸 traceback；CLI 以退出码 2 退出
    pd = None  # type: ignore[assignment]
    np = None  # type: ignore[assignment]
from typing import Dict, List, Any, Tuple, Optional
from dataclasses import dataclass
from enum import Enum


class ValidationLevel(Enum):
    """验证级别"""
    ERROR = "error"      # 严重错误，阻止继续
    WARNING = "warning"  # 警告，可继续但需注意
    INFO = "info"        # 信息提示


@dataclass
class ValidationIssue:
    """验证问题"""
    level: ValidationLevel
    field: str
    message: str
    suggestion: str = ""


class DataValidator:
    """数据验证器"""
    
    # 标准阈值
    COMPLETENESS_THRESHOLD = 95.0  # 完整性阈值(%)
    OUTLIER_THRESHOLD = 3.0        # 异常值阈值(标准差)
    
    def __init__(self, data: pd.DataFrame):
        """
        初始化验证器
        
        Args:
            data: 待验证的数据
        """
        self.data = data
        self.issues: List[ValidationIssue] = []
        self.score = 100.0
        
    def validate_completeness(self) -> Tuple[float, List[ValidationIssue]]:
        """
        验证数据完整性
        
        Returns:
            (完整性评分, 问题列表)
        """
        issues = []
        total_cells = self.data.shape[0] * self.data.shape[1]
        missing_cells = self.data.isna().sum().sum()
        completeness = (1 - missing_cells / total_cells) * 100
        
        # 按字段检查
        for col in self.data.columns:
            col_completeness = (1 - self.data[col].isna().sum() / len(self.data)) * 100
            if col_completeness < self.COMPLETENESS_THRESHOLD:
                issues.append(ValidationIssue(
                    level=ValidationLevel.WARNING,
                    field=col,
                    message=f"字段 '{col}' 完整性 {col_completeness:.1f}% 低于阈值 {self.COMPLETENESS_THRESHOLD}%",
                    suggestion=f"检查数据源，补充缺失的 '{col}' 数据"
                ))
        
        if completeness < self.COMPLETENESS_THRESHOLD:
            issues.append(ValidationIssue(
                level=ValidationLevel.ERROR,
                field="overall",
                message=f"总体数据完整性 {completeness:.1f}% 低于阈值 {self.COMPLETENESS_THRESHOLD}%",
                suggestion="请补充缺失数据后重新上传"
            ))
        
        return completeness, issues
    
    def validate_required_fields(self, required_fields: List[str]) -> List[ValidationIssue]:
        """
        验证必需字段
        
        Args:
            required_fields: 必需字段列表
            
        Returns:
            问题列表
        """
        issues = []
        missing_fields = [f for f in required_fields if f not in self.data.columns]
        
        for field in missing_fields:
            issues.append(ValidationIssue(
                level=ValidationLevel.ERROR,
                field=field,
                message=f"缺少必需字段: {field}",
                suggestion=f"请确保数据包含 '{field}' 字段"
            ))
        
        return issues
    
    def validate_data_types(self, type_mapping: Dict[str, str]) -> List[ValidationIssue]:
        """
        验证数据类型
        
        Args:
            type_mapping: 字段类型映射 {字段名: 类型}
            
        Returns:
            问题列表
        """
        issues = []
        
        for field, expected_type in type_mapping.items():
            if field not in self.data.columns:
                continue
            
            actual_type = self.data[field].dtype
            
            if expected_type == "numeric" and not np.issubdtype(actual_type, np.number):
                issues.append(ValidationIssue(
                    level=ValidationLevel.WARNING,
                    field=field,
                    message=f"字段 '{field}' 应为数值型，实际为 {actual_type}",
                    suggestion=f"请将 '{field}' 转换为数值格式"
                ))
            elif expected_type == "datetime" and not np.issubdtype(actual_type, np.datetime64):
                issues.append(ValidationIssue(
                    level=ValidationLevel.WARNING,
                    field=field,
                    message=f"字段 '{field}' 应为日期型，实际为 {actual_type}",
                    suggestion=f"请将 '{field}' 转换为日期格式 (YYYY-MM-DD)"
                ))
        
        return issues
    
    def validate_outliers(self, numeric_fields: List[str], method: str = "iqr") -> List[ValidationIssue]:
        """
        验证异常值
        
        Args:
            numeric_fields: 数值字段列表
            method: 异常值检测方法 (iqr/zscore)
            
        Returns:
            问题列表
        """
        issues = []
        
        for field in numeric_fields:
            if field not in self.data.columns:
                continue
            
            col_data = self.data[field].dropna()
            
            if method == "iqr":
                Q1 = col_data.quantile(0.25)
                Q3 = col_data.quantile(0.75)
                IQR = Q3 - Q1
                lower_bound = Q1 - 1.5 * IQR
                upper_bound = Q3 + 1.5 * IQR
                outliers = col_data[(col_data < lower_bound) | (col_data > upper_bound)]
            else:  # zscore
                z_scores = np.abs((col_data - col_data.mean()) / col_data.std())
                outliers = col_data[z_scores > self.OUTLIER_THRESHOLD]
            
            if len(outliers) > 0:
                outlier_ratio = len(outliers) / len(col_data) * 100
                if outlier_ratio > 5:  # 异常值超过5%
                    issues.append(ValidationIssue(
                        level=ValidationLevel.WARNING,
                        field=field,
                        message=f"字段 '{field}' 发现 {len(outliers)} 个异常值 ({outlier_ratio:.1f}%)",
                        suggestion=f"请检查 '{field}' 的数据质量，确认异常值是否为真实数据"
                    ))
        
        return issues
    
    def validate_range(self, field: str, min_val: Optional[float] = None, 
                      max_val: Optional[float] = None) -> List[ValidationIssue]:
        """
        验证数值范围
        
        Args:
            field: 字段名
            min_val: 最小值
            max_val: 最大值
            
        Returns:
            问题列表
        """
        issues = []
        
        if field not in self.data.columns:
            return issues
        
        col_data = self.data[field].dropna()
        
        if min_val is not None and (col_data < min_val).any():
            count = (col_data < min_val).sum()
            issues.append(ValidationIssue(
                level=ValidationLevel.WARNING,
                field=field,
                message=f"字段 '{field}' 有 {count} 个值低于最小值 {min_val}",
                suggestion=f"请检查 '{field}' 的数据是否合理"
            ))
        
        if max_val is not None and (col_data > max_val).any():
            count = (col_data > max_val).sum()
            issues.append(ValidationIssue(
                level=ValidationLevel.WARNING,
                field=field,
                message=f"字段 '{field}' 有 {count} 个值超过最大值 {max_val}",
                suggestion=f"请检查 '{field}' 的数据是否合理"
            ))
        
        return issues
    
    def validate_duplicates(self, key_fields: List[str]) -> List[ValidationIssue]:
        """
        验证重复记录
        
        Args:
            key_fields: 关键字段（用于判断重复）
            
        Returns:
            问题列表
        """
        issues = []
        
        existing_fields = [f for f in key_fields if f in self.data.columns]
        if not existing_fields:
            return issues
        
        duplicates = self.data[self.data.duplicated(subset=existing_fields, keep=False)]
        
        if len(duplicates) > 0:
            issues.append(ValidationIssue(
                level=ValidationLevel.WARNING,
                field=",".join(existing_fields),
                message=f"发现 {len(duplicates)} 条重复记录",
                suggestion="请检查并删除重复数据"
            ))
        
        return issues
    
    def run_full_validation(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        运行完整验证
        
        Args:
            config: 验证配置
                - required_fields: 必需字段列表
                - type_mapping: 类型映射
                - numeric_fields: 数值字段列表
                - range_constraints: 范围约束 {字段: {min: x, max: y}}
                - key_fields: 关键字段（用于查重）
                
        Returns:
            验证结果字典
        """
        all_issues = []
        
        # 1. 完整性验证
        completeness, issues = self.validate_completeness()
        all_issues.extend(issues)
        
        # 2. 必需字段验证
        if "required_fields" in config:
            all_issues.extend(self.validate_required_fields(config["required_fields"]))
        
        # 3. 数据类型验证
        if "type_mapping" in config:
            all_issues.extend(self.validate_data_types(config["type_mapping"]))
        
        # 4. 异常值验证
        if "numeric_fields" in config:
            all_issues.extend(self.validate_outliers(config["numeric_fields"]))
        
        # 5. 范围验证
        if "range_constraints" in config:
            for field, constraints in config["range_constraints"].items():
                all_issues.extend(self.validate_range(
                    field, 
                    constraints.get("min"), 
                    constraints.get("max")
                ))
        
        # 6. 重复验证
        if "key_fields" in config:
            all_issues.extend(self.validate_duplicates(config["key_fields"]))
        
        # 计算质量评分
        error_count = sum(1 for i in all_issues if i.level == ValidationLevel.ERROR)
        warning_count = sum(1 for i in all_issues if i.level == ValidationLevel.WARNING)
        
        score = 100.0
        score -= error_count * 20  # 每个错误扣20分
        score -= warning_count * 5   # 每个警告扣5分
        score = max(0, score)
        
        # 判断是否通过
        passed = error_count == 0 and completeness >= self.COMPLETENESS_THRESHOLD
        
        return {
            "passed": passed,
            "score": round(score, 1),
            "completeness": round(completeness, 1),
            "total_issues": len(all_issues),
            "errors": error_count,
            "warnings": warning_count,
            "issues": [
                {
                    "level": i.level.value,
                    "field": i.field,
                    "message": i.message,
                    "suggestion": i.suggestion
                }
                for i in all_issues
            ]
        }


# 便捷函数
def validate_dataframe(data: pd.DataFrame, config: Dict[str, Any]) -> Dict[str, Any]:
    """
    验证DataFrame的便捷函数
    
    Args:
        data: 待验证的数据
        config: 验证配置
        
    Returns:
        验证结果
    """
    validator = DataValidator(data)
    return validator.run_full_validation(config)


def main(argv: List[str] | None = None) -> int:
    """CLI 入口：退出码 0 = 校验通过；1 = 校验未通过；2 = 缺依赖/参数或输入无效。"""
    parser = argparse.ArgumentParser(description="校验 CSV 数据完整性与必需字段（依赖 pandas）")
    parser.add_argument("--input", required=True, help="输入 CSV 路径，如 evals/fixtures/sample_stores.csv")
    parser.add_argument("--required-fields", default="", help="必需字段，逗号分隔，如 store,baseline_revenue")
    parser.add_argument("--numeric-fields", default="", help="数值字段，逗号分隔，如 baseline_revenue")
    parser.add_argument("--key-fields", default="", help="查重关键字段，逗号分隔")
    args = parser.parse_args(argv)
    if pd is None or np is None:
        print("error: 缺少依赖 pandas/numpy，无法校验；请安装后重试", file=sys.stderr)
        return 2
    try:
        data = pd.read_csv(args.input)
    except Exception as exc:
        print(f"error: 输入无法读取: {exc}", file=sys.stderr)
        return 2
    config: Dict[str, Any] = {}
    for key, raw in (("required_fields", args.required_fields), ("numeric_fields", args.numeric_fields), ("key_fields", args.key_fields)):
        fields = [item.strip() for item in raw.split(",") if item.strip()]
        if fields:
            config[key] = fields
    try:
        result = validate_dataframe(data, config)
    except Exception as exc:
        print(f"error: 校验执行失败: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("passed") else 1


if __name__ == "__main__":
    sys.exit(main())
