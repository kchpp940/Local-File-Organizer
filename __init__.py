"""
Local File Organizer — public API surface.

All public symbols are re-exported here so that external consumers can
import from a single stable entry point instead of reaching into
individual modules.

Usage (when project root is on sys.path):

    from operation_model import Operation          # direct module import
    from organize_manifest import save_manifest    # direct module import

Or use the package-level re-exports:

    from local_file_organizer import Operation, save_manifest  # single entry

Backward-compat shim (emits DeprecationWarning):

    from compat import Operation, save_manifest
"""

__version__ = '0.0.3'

from operation_model import (
    OrganizeMode,
    ExecutionStrategy,
    OperationStatus,
    Operation,
    legacy_operation_list_to_unified,
)

from organize_manifest import (
    get_organize_dir,
    save_manifest,
    load_manifest,
    load_latest_manifest,
)

from organize_rollback import (
    rollback_operations,
    save_rollback_history,
)

from organize_summary import (
    generate_operations_summary,
    print_operations_summary,
    print_dry_run_preview,
)

from data_processing_common import (
    sanitize_filename,
    process_files_by_date,
    process_files_by_type,
    compute_operations,
    execute_operations,
)

__all__ = [
    '__version__',
    'OrganizeMode',
    'ExecutionStrategy',
    'OperationStatus',
    'Operation',
    'legacy_operation_list_to_unified',
    'get_organize_dir',
    'save_manifest',
    'load_manifest',
    'load_latest_manifest',
    'rollback_operations',
    'save_rollback_history',
    'generate_operations_summary',
    'print_operations_summary',
    'print_dry_run_preview',
    'sanitize_filename',
    'process_files_by_date',
    'process_files_by_type',
    'compute_operations',
    'execute_operations',
]
