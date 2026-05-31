"""Exit codes and error formatting for scriptable CLI.

For upstream shell/cron scripts, check $? after running organize.py:
  0  - OK
  1  - PARAM_ERROR       (invalid args, profile not found, etc.)
  2  - INPUT_DIR_ERROR   (input dir missing, unreadable, no files)
  3  - EXEC_FAILURE      (file operations failed mid-execution)
  4  - ROLLBACK_FAILURE  (rollback did not complete cleanly)
"""
from typing import Any, Dict, Optional


EXIT_OK = 0
EXIT_PARAM_ERROR = 1
EXIT_INPUT_DIR_ERROR = 2
EXIT_EXEC_FAILURE = 3
EXIT_ROLLBACK_FAILURE = 4

EXIT_CODE_NAMES = {
    EXIT_OK: "OK",
    EXIT_PARAM_ERROR: "PARAM_ERROR",
    EXIT_INPUT_DIR_ERROR: "INPUT_DIR_ERROR",
    EXIT_EXEC_FAILURE: "EXEC_FAILURE",
    EXIT_ROLLBACK_FAILURE: "ROLLBACK_FAILURE",
}


def format_error(code: int, message: str, detail: Optional[Any] = None) -> Dict[str, Any]:
    """Create a structured error dictionary for machine parsing.

    Output format:
    {
        "level": "ERROR",
        "code": <int>,
        "name": "<EXIT_CODE_NAMES[code]>",
        "message": "<human readable message>",
        "detail": <optional detail object>
    }
    """
    entry = {
        "level": "ERROR",
        "code": code,
        "name": EXIT_CODE_NAMES.get(code, "UNKNOWN"),
        "message": message,
    }
    if detail is not None:
        entry["detail"] = detail
    return entry
