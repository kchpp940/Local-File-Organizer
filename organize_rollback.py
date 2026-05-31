import os
import json
import datetime
import shutil
from typing import Optional, List
from rich.progress import Progress, TextColumn, BarColumn, TimeElapsedColumn

from operation_model import Operation, OperationStatus
from organize_manifest import get_organize_dir


def rollback_operations(
    operations: List[Operation],
    silent: bool = False,
    log_file: Optional[str] = None
) -> List[Operation]:
    success_count = 0
    failed_count = 0

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TimeElapsedColumn(),
        transient=True
    ) as progress:
        task = progress.add_task("Rolling back...", total=len(operations))
        for operation in reversed(operations):
            if operation.status != OperationStatus.SUCCESS:
                operation.status = OperationStatus.SKIPPED
                message = f"Skipped rollback: {operation.destination_path} (status: {operation.status.value})"
            else:
                try:
                    if os.path.exists(operation.destination_path):
                        if os.path.islink(operation.destination_path) or os.path.isfile(operation.destination_path):
                            os.remove(operation.destination_path)
                        elif os.path.isdir(operation.destination_path):
                            shutil.rmtree(operation.destination_path)
                    operation.status = OperationStatus.ROLLED_BACK
                    success_count += 1
                    message = f"Rolled back: removed '{operation.destination_path}'"
                except Exception as e:
                    operation.failure_reason = str(e)
                    failed_count += 1
                    message = f"Failed to rollback '{operation.destination_path}': {e}"

            progress.advance(task)

            if silent:
                if log_file:
                    with open(log_file, 'a') as f:
                        f.write(message + '\n')
            else:
                print(message)

    return operations


def save_rollback_history(
    operations: List[Operation],
    output_path: str,
    original_manifest_path: Optional[str] = None
) -> str:
    organize_dir = get_organize_dir(output_path)
    rollback_dir = os.path.join(organize_dir, 'rollback_history')
    os.makedirs(rollback_dir, exist_ok=True)

    timestamp_safe = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    rollback_data = {
        'timestamp': datetime.datetime.now().isoformat(),
        'original_manifest': original_manifest_path,
        'operations': [op.to_dict() for op in operations],
    }

    rollback_filename = f'rolled_back_{timestamp_safe}.json'
    rollback_path = os.path.join(rollback_dir, rollback_filename)
    with open(rollback_path, 'w', encoding='utf-8') as f:
        json.dump(rollback_data, f, indent=2, ensure_ascii=False)

    return rollback_path
