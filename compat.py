"""
Compatibility layer for migration from data_processing_common.py to modular design.

This module re-exports all public symbols from the new modular structure,
with deprecation warnings. Import from here only if you need backward compatibility.

MIGRATION GUIDE:
    Old: from data_processing_common import Operation
    New: from operation_model import Operation

    Old: from data_processing_common import save_manifest
    New: from organize_manifest import save_manifest

    Old: from data_processing_common import rollback_operations
    New: from organize_rollback import rollback_operations

    Old: from data_processing_common import print_operations_summary
    New: from organize_summary import print_operations_summary
"""

import warnings

_DEPRECATION_MSG = (
    "Importing from data_processing_common is deprecated. "
    "Import from the new modular modules instead: "
    "operation_model, organize_manifest, organize_rollback, organize_summary"
)

from operation_model import (
    OrganizeMode,
    ExecutionStrategy,
    OperationStatus,
    Operation,
    legacy_operation_list_to_unified,
)

warnings.warn(_DEPRECATION_MSG, DeprecationWarning, stacklevel=2)

from organize_manifest import (
    get_organize_dir,
    save_manifest,
    load_manifest,
    load_latest_manifest,
)

warnings.warn(_DEPRECATION_MSG, DeprecationWarning, stacklevel=2)

from organize_rollback import (
    rollback_operations,
    save_rollback_history,
)

warnings.warn(_DEPRECATION_MSG, DeprecationWarning, stacklevel=2)

from organize_summary import (
    generate_operations_summary,
    print_operations_summary,
    print_dry_run_preview,
)

warnings.warn(_DEPRECATION_MSG, DeprecationWarning, stacklevel=2)

from data_processing_common import (
    sanitize_filename,
    process_files_by_date,
    process_files_by_type,
    compute_operations,
    execute_operations,
)

warnings.warn(_DEPRECATION_MSG, DeprecationWarning, stacklevel=2)

__all__ = [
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
