import os
import json
import datetime
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any


@dataclass
class OperationRecord:
    """Record of a single file operation for manifest and rollback.
    
    This is a pure data container - no interpretation of duplicate strategy.
    Duplicate decisions are made by apply_duplicate_plan in data_processing_common.
    """
    source: str
    destination: str
    link_type: str
    status: str  # 'success', 'failed', 'skipped'
    error_message: Optional[str] = None
    duplicate_info: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ExecutionResult:
    """Result of executing file operations.
    
    Pure aggregation of operation results - no re-interpretation of strategy.
    """
    total_files: int = 0
    successful: int = 0
    failed: int = 0
    skipped: int = 0
    operations: List[OperationRecord] = field(default_factory=list)
    duplicate_groups_detail: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    duplicate_summary: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            'total_files': self.total_files,
            'successful': self.successful,
            'failed': self.failed,
            'skipped': self.skipped,
            'operations': [op.to_dict() for op in self.operations],
            'duplicate_groups_detail': self.duplicate_groups_detail,
            'duplicate_summary': self.duplicate_summary,
        }


def build_execution_result(operations_results: List[Dict]) -> ExecutionResult:
    """Build ExecutionResult from raw operation results.
    
    This function ONLY consumes the final results - it does NOT re-interpret
    duplicate strategies. All duplicate decisions were already made by
    apply_duplicate_plan in data_processing_common.
    
    It aggregates:
    - Counts (success/failed/skipped) from operation status
    - Duplicate group info from duplicate_info attached to each operation
    """
    result = ExecutionResult()
    duplicate_groups: Dict[str, Dict[str, Any]] = {}

    for op in operations_results:
        dup_info = op.get('duplicate_info')
        record = OperationRecord(
            source=op.get('source', ''),
            destination=op.get('destination', ''),
            link_type=op.get('link_type', 'hardlink'),
            status=op.get('status', 'pending'),
            error_message=op.get('error_message'),
            duplicate_info=dup_info,
        )
        result.operations.append(record)

        if record.status == 'success':
            result.successful += 1
        elif record.status == 'failed':
            result.failed += 1
        elif record.status == 'skipped':
            result.skipped += 1

        if dup_info and dup_info.get('is_duplicate'):
            file_hash = dup_info.get('file_hash')
            strategy = dup_info.get('strategy', 'unknown')
            if file_hash and file_hash not in duplicate_groups:
                duplicate_groups[file_hash] = {
                    'primary': None,
                    'strategy': strategy,
                    'duplicates': [],
                }
            if dup_info.get('is_primary'):
                duplicate_groups[file_hash]['primary'] = dup_info.get('file_path')
            else:
                duplicate_groups[file_hash]['duplicates'].append({
                    'file_path': dup_info.get('file_path'),
                    'primary_path': dup_info.get('primary_path'),
                    'target_folder': dup_info.get('target_folder'),
                    'skipped_entirely': record.status == 'skipped',
                })

    result.total_files = len(result.operations)
    result.duplicate_groups_detail = duplicate_groups

    dup_skipped = 0
    dup_moved = 0
    dup_kept = 0
    dup_primary = 0
    for rec in result.operations:
        di = rec.duplicate_info
        if di and di.get('is_duplicate'):
            strategy = di.get('strategy', 'unknown')
            if di.get('is_primary'):
                dup_primary += 1
            elif strategy == 'skip_duplicates':
                dup_skipped += 1
            elif strategy == 'move_to_duplicates':
                dup_moved += 1
            else:
                dup_kept += 1

    result.duplicate_summary = {
        'duplicate_groups': len(duplicate_groups),
        'duplicate_files_primary': dup_primary,
        'duplicate_files_skipped': dup_skipped,
        'duplicate_files_moved': dup_moved,
        'duplicate_files_kept': dup_kept,
    }

    return result


def create_manifest(result: ExecutionResult, output_path: str,
                    silent: bool = False, 
                    log_file: Optional[str] = None) -> str:
    """Create manifest JSON from ExecutionResult.
    
    Pure serialization of execution results - no interpretation.
    The manifest is a snapshot of what happened, for rollback and audit.
    
    Both log and manifest reference the same hash groups (from duplicate_info).
    """
    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    manifest_filename = f'manifest_{timestamp}.json'
    manifest_path = os.path.join(output_path, manifest_filename)

    manifest_data = {
        'timestamp': timestamp,
        'generated_at': datetime.datetime.now().isoformat(),
        'summary': {
            'total_files': result.total_files,
            'successful': result.successful,
            'failed': result.failed,
            'skipped': result.skipped,
        },
        'duplicate_summary': result.duplicate_summary,
        'duplicate_groups_detail': result.duplicate_groups_detail,
        'operations': [op.to_dict() for op in result.operations],
    }

    with open(manifest_path, 'w', encoding='utf-8') as f:
        json.dump(manifest_data, f, indent=2, ensure_ascii=False)

    message = f"Manifest saved to: {manifest_path}"
    if silent and log_file:
        with open(log_file, 'a') as f:
            f.write(message + '\n')
    elif not silent:
        print(message)

    return manifest_path


def rollback(manifest_path: str, dry_run: bool = False,
             silent: bool = False, 
             log_file: Optional[str] = None) -> Dict[str, int]:
    """Rollback operations from a manifest file.
    
    Pure consumption of manifest data - no interpretation.
    Only removes files with status == 'success' (because only those were created).
    
    Rollback logic:
    - For each operation in manifest
    - If status == 'success' and destination exists: remove it
    - Otherwise: skip
    """
    if not os.path.exists(manifest_path):
        error_msg = f"Manifest file not found: {manifest_path}"
        if silent and log_file:
            with open(log_file, 'a') as f:
                f.write(f"Error: {error_msg}\n")
        elif not silent:
            print(error_msg)
        return {'total': 0, 'rolled_back': 0, 'failed': 0, 'skipped': 0}

    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest_data = json.load(f)

    operations = manifest_data.get('operations', [])
    stats = {'total': len(operations), 'rolled_back': 0, 'failed': 0, 'skipped': 0}

    if not silent:
        print(f"Rolling back from manifest: {manifest_path}")
        print(f"Total operations to review: {stats['total']}")

    for op_data in operations:
        source = op_data.get('source')
        destination = op_data.get('destination')
        status = op_data.get('status')
        dup_info = op_data.get('duplicate_info')

        if status != 'success':
            stats['skipped'] += 1
            continue

        if not destination or not os.path.exists(destination):
            stats['skipped'] += 1
            continue

        file_label = os.path.basename(destination)
        if dup_info and dup_info.get('is_duplicate'):
            file_hash = dup_info.get('file_hash', 'unknown')
            if dup_info.get('is_primary'):
                file_label = f"{file_label} [DUPLICATE_PRIMARY, hash: {file_hash[:12]}...]"
            else:
                strategy = dup_info.get('strategy', 'unknown')
                file_label = f"{file_label} [DUPLICATE_{strategy.upper()}, hash: {file_hash[:12]}...]"

        if dry_run:
            message = f"Dry run: would remove '{destination}' ({file_label})"
            stats['rolled_back'] += 1
        else:
            try:
                if os.path.islink(destination) or os.path.isfile(destination):
                    os.remove(destination)
                    message = f"Removed '{destination}' ({file_label})"
                    stats['rolled_back'] += 1
                else:
                    message = f"Skipping non-file destination: '{destination}'"
                    stats['skipped'] += 1
            except Exception as e:
                message = f"Error removing '{destination}': {e}"
                stats['failed'] += 1

        if silent and log_file:
            with open(log_file, 'a') as f:
                f.write(message + '\n')
        elif not silent:
            print(message)

    summary_msg = (f"Rollback complete: {stats['rolled_back']} rolled back, "
                   f"{stats['failed']} failed, {stats['skipped']} skipped")
    if silent and log_file:
        with open(log_file, 'a') as f:
            f.write(summary_msg + '\n')
    elif not silent:
        print(summary_msg)

    return stats


def print_summary(result: ExecutionResult,
                  silent: bool = False,
                  log_file: Optional[str] = None) -> None:
    """Print formatted execution summary including duplicate details.
    
    Pure display of aggregated results - no interpretation.
    """
    lines = [
        "=" * 60,
        "EXECUTION SUMMARY",
        "=" * 60,
        f"Total files processed: {result.total_files}",
        f"  Successful: {result.successful}",
        f"  Failed: {result.failed}",
        f"  Skipped: {result.skipped}",
    ]

    ds = result.duplicate_summary
    if ds and ds.get('duplicate_groups', 0) > 0:
        lines.append("-" * 60)
        lines.append("DUPLICATE HANDLING")
        lines.append("-" * 60)
        lines.append(f"Total duplicate groups: {ds.get('duplicate_groups', 0)}")
        lines.append(f"  Primary files kept: {ds.get('duplicate_files_primary', 0)}")
        lines.append(f"  Duplicates skipped: {ds.get('duplicate_files_skipped', 0)}")
        lines.append(f"  Duplicates moved to duplicates/: {ds.get('duplicate_files_moved', 0)}")
        lines.append(f"  Duplicates kept alongside: {ds.get('duplicate_files_kept', 0)}")

    if result.duplicate_groups_detail:
        lines.append("-" * 60)
        lines.append("DUPLICATE GROUPS DETAIL:")
        lines.append("-" * 60)
        for file_hash, group in result.duplicate_groups_detail.items():
            lines.append(f"Group (hash: {file_hash[:12]}...):")
            lines.append(f"  Strategy: {group.get('strategy', 'unknown')}")
            lines.append(f"  Primary: {os.path.basename(group.get('primary', 'N/A'))}")
            duplicates = group.get('duplicates', [])
            if duplicates:
                lines.append(f"  Duplicates ({len(duplicates)}):")
                for dup in duplicates:
                    dup_path = dup.get('file_path', 'N/A')
                    if dup.get('skipped_entirely'):
                        status = "[SKIPPED]"
                    elif dup.get('target_folder') == 'duplicates':
                        status = "[MOVED]"
                    else:
                        status = "[KEPT]"
                    lines.append(f"    {status} {os.path.basename(dup_path)}")

    lines.append("=" * 60)

    if silent and log_file:
        with open(log_file, 'a') as f:
            for line in lines:
                f.write(line + '\n')
    elif not silent:
        for line in lines:
            print(line)
