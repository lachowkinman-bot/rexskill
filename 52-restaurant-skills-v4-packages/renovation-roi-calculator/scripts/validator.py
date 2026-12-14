#!/usr/bin/env python3
"""翻新 ROI 输入预检（标准库实现）。

在运行 scripts/calculate_renovation_roi.py 之前使用：读取 JSON/CSV，
复用计算脚本的字段与范围校验，逐项报告问题。
退出码：0 = 输入合法；2 = 输入不合法（问题清单在 stderr）；1 = 读取失败。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from calculate_renovation_roi import InputError, load_scenarios, validate_scenarios  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="校验翻新 ROI 输入文件（JSON/CSV）的必填字段与数值范围。")
    parser.add_argument("--input", required=True, help="待校验的 JSON 或 CSV 路径（相对路径以当前工作目录为准）")
    args = parser.parse_args(argv)

    try:
        rows = load_scenarios(Path(args.input))
        scenarios = validate_scenarios(rows)
    except InputError as exc:
        print(f"error: 输入校验失败:\n{exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: 读取输入失败: {exc}", file=sys.stderr)
        return 1

    for s in scenarios:
        print(f"OK 场景「{s['scenario']}」: 字段与范围校验通过")
    print(f"校验通过: {len(scenarios)} 个场景")
    return 0


if __name__ == "__main__":
    sys.exit(main())
