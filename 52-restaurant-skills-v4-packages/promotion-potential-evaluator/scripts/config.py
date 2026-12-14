"""Shared scoring configuration for promotion-potential-evaluator.

Standard library only. Weights are an explicit, overridable heuristic,
not a validated psychometric standard.
"""

DIMENSIONS = [
    "business_results",
    "people_management",
    "operations_execution",
    "leadership",
    "learning_agility",
    "integrity",
]

DIMENSION_LABELS = {
    "business_results": "业务结果",
    "people_management": "带人育人",
    "operations_execution": "运营执行",
    "leadership": "领导力",
    "learning_agility": "学习敏捷",
    "integrity": "品行合规",
}

# Weights must sum to 1.0. Integrity is mainly a gate (see below).
DEFAULT_WEIGHTS = {
    "business_results": 0.25,
    "people_management": 0.25,
    "operations_execution": 0.20,
    "leadership": 0.15,
    "learning_agility": 0.10,
    "integrity": 0.05,
}

REQUIRED_COLUMNS = ["candidate_id", "target_role", "evidence_months"] + DIMENSIONS

SCORE_MIN = 0.0
SCORE_MAX = 5.0

# Gates and bands on the 0-5 scale / 100-point scale.
INTEGRITY_GATE = 3.0          # below this -> defer regardless of total
MIN_DIMENSION_FOR_READY = 3.0  # any dimension below this blocks "ready"
READY_TOTAL = 80.0            # 100-point weighted total
CONDITIONAL_TOTAL = 65.0
MIN_EVIDENCE_MONTHS = 3        # below this, "ready" is downgraded
