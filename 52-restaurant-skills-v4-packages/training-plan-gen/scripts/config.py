"""Shared constants for training-plan-gen scripts.

No filesystem paths are defined here: every input/output location comes
from command-line arguments, so the scripts run from any directory with
forward-slash relative paths.
"""

DEFAULT_TITLE = "新员工入职培训计划"

REQUIRED_FIELDS = ["day", "module", "topic", "trainer_role", "duration_hours", "assessment"]
OPTIONAL_FIELDS = ["sign_off"]

EXIT_OK = 0
EXIT_INPUT_ERROR = 3
EXIT_OUTPUT_ERROR = 4
