#!/usr/bin/env python3
"""
Local File Organizer - Scriptable CLI Entry Point

Exit codes (see exit_codes.py for full definitions):
  0  - OK
  1  - PARAM_ERROR       (invalid args, profile not found, etc.)
  2  - INPUT_DIR_ERROR   (input dir missing, unreadable, no files)
  3  - EXEC_FAILURE      (file operations failed mid-execution)
  4  - ROLLBACK_FAILURE  (rollback did not complete cleanly)

Runtime paths (see path_manager.py for full definitions):
  <output>/.organize/manifest_*.json   - operation manifests
  <output>/.organize/logs/              - JSON log files
  <output>/.organize/rollback_history/  - archived manifests

For cron/automation usage:
  organize -i ./downloads -m type --no-dry-run --silent

Rollback a failed or unwanted run:
  organize --rollback ./organized/.organize/manifest_latest.json
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cli._cli import main_cli

if __name__ == "__main__":
    sys.exit(main_cli())
