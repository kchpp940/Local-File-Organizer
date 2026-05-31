import os
import json
import shutil
from datetime import datetime
from typing import List, Dict, Optional, Tuple


MANIFEST_DIR_NAME = ".file_organizer_manifests"

ROLLBACK_STATE_PENDING = "pending"
ROLLBACK_STATE_ROLLING_BACK = "rolling_back"
ROLLBACK_STATE_ROLLED_BACK = "rolled_back"
ROLLBACK_STATE_ROLLBACK_FAILED = "rollback_failed"

ROLLBACK_STATUS_PENDING = "pending"
ROLLBACK_STATUS_SUCCEEDED = "succeeded"
ROLLBACK_STATUS_FAILED = "failed"
ROLLBACK_STATUS_SKIPPED = "skipped"
ROLLBACK_STATUS_NOT_APPLICABLE = "n/a"


def get_manifest_storage_path() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), MANIFEST_DIR_NAME)


def ensure_manifest_dir() -> str:
    manifest_dir = get_manifest_storage_path()
    os.makedirs(manifest_dir, exist_ok=True)
    return manifest_dir


def generate_manifest_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")


def _migrate_manifest(manifest: Dict) -> None:
    """Migrate old manifest formats to the latest version with all required fields."""
    if "manifest_id" not in manifest:
        manifest["manifest_id"] = "unknown"
    if "timestamp" not in manifest:
        manifest["timestamp"] = ""
    if "mode" not in manifest:
        manifest["mode"] = "unknown"
    if "input_path" not in manifest:
        manifest["input_path"] = ""
    if "output_path" not in manifest:
        manifest["output_path"] = ""
    if "rollback_state" not in manifest:
        manifest["rollback_state"] = ROLLBACK_STATE_PENDING
    if "rollback_started_at" not in manifest:
        manifest["rollback_started_at"] = None
    if "rollback_completed_at" not in manifest:
        manifest["rollback_completed_at"] = None
    if "rollback_manifest_id" not in manifest:
        manifest["rollback_manifest_id"] = None
    if "is_rollback" not in manifest:
        manifest["is_rollback"] = False

    if "summary" not in manifest:
        total_ops = len(manifest.get("operations", []))
        manifest["summary"] = {
            "total": total_ops,
            "success": total_ops,
            "failed": 0,
            "skipped": 0,
        }

    if "failed_operations" not in manifest:
        manifest["failed_operations"] = []

    if "operations" not in manifest:
        manifest["operations"] = []

    for op in manifest["operations"]:
        if "rollback_status" not in op:
            op["rollback_status"] = ROLLBACK_STATUS_PENDING
        if "rollback_error" not in op:
            op["rollback_error"] = None
        if "source" not in op:
            op["source"] = ""
        if "destination" not in op:
            op["destination"] = ""
        if "link_type" not in op:
            op["link_type"] = "hardlink"

    if "created_directories" not in manifest:
        manifest["created_directories"] = []
    else:
        normalized_dirs = []
        for d in manifest["created_directories"]:
            if isinstance(d, str):
                normalized_dirs.append({
                    "path": os.path.abspath(d) if not os.path.isabs(d) else d,
                    "created_by_run": True,
                    "rollback_status": ROLLBACK_STATUS_PENDING,
                    "rollback_error": None,
                })
            elif isinstance(d, dict):
                if "path" not in d:
                    continue
                if "created_by_run" not in d:
                    d["created_by_run"] = True
                if "rollback_status" not in d:
                    d["rollback_status"] = ROLLBACK_STATUS_PENDING
                if "rollback_error" not in d:
                    d["rollback_error"] = None
                normalized_dirs.append(d)
        manifest["created_directories"] = normalized_dirs

    if "link_type_counts" not in manifest:
        manifest["link_type_counts"] = {"hardlink": 0, "symlink": 0}


def create_manifest(
    execution_results: List[Dict],
    input_path: str,
    output_path: str,
    mode: str,
    link_type_counts: Optional[Dict[str, int]] = None,
    dirs_created_by_run: Optional[List[str]] = None,
) -> Tuple[str, Dict]:
    manifest_id = generate_manifest_id()
    timestamp = datetime.now().isoformat()

    success_ops = [r for r in execution_results if r.get('status') == 'success']
    created_dirs_set = set(dirs_created_by_run) if dirs_created_by_run else set()

    manifest = {
        "manifest_id": manifest_id,
        "timestamp": timestamp,
        "input_path": os.path.abspath(input_path),
        "output_path": os.path.abspath(output_path),
        "mode": mode,
        "link_type_counts": link_type_counts or {"hardlink": 0, "symlink": 0},
        "rollback_state": ROLLBACK_STATE_PENDING,
        "rollback_started_at": None,
        "rollback_completed_at": None,
        "created_directories": [
            {
                "path": os.path.abspath(d),
                "created_by_run": True,
                "rollback_status": ROLLBACK_STATUS_PENDING,
                "rollback_error": None,
            }
            for d in sorted(created_dirs_set)
        ],
        "operations": [
            {
                "source": os.path.abspath(r['source']),
                "destination": os.path.abspath(r['destination']),
                "link_type": r['link_type'],
                "folder_name": r.get('folder_name'),
                "new_file_name": r.get('new_file_name'),
                "rollback_status": ROLLBACK_STATUS_PENDING,
                "rollback_error": None,
            }
            for r in success_ops
        ],
        "summary": {
            "total": len(execution_results),
            "success": len(success_ops),
            "failed": len([r for r in execution_results if r.get('status') == 'failed']),
            "skipped": len([r for r in execution_results if r.get('status') == 'skipped']),
        },
        "failed_operations": [
            {
                "source": os.path.abspath(r['source']),
                "destination": os.path.abspath(r['destination']),
                "link_type": r['link_type'],
                "error": r.get('error'),
            }
            for r in execution_results if r.get('status') == 'failed'
        ],
        "is_rollback": False,
    }

    return manifest_id, manifest


def save_manifest(manifest: Dict) -> str:
    manifest_dir = ensure_manifest_dir()
    manifest_id = manifest["manifest_id"]
    manifest_path = os.path.join(manifest_dir, f"{manifest_id}.json")
    with open(manifest_path, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    return manifest_path


def load_manifest(manifest_id: str) -> Optional[Dict]:
    manifest_dir = get_manifest_storage_path()
    manifest_path = os.path.join(manifest_dir, f"{manifest_id}.json")
    if not os.path.exists(manifest_path):
        return None
    with open(manifest_path, 'r', encoding='utf-8') as f:
        manifest = json.load(f)
    _migrate_manifest(manifest)
    return manifest


def list_manifests(limit: Optional[int] = None) -> List[Dict]:
    manifest_dir = get_manifest_storage_path()
    if not os.path.exists(manifest_dir):
        return []

    manifests = []
    for filename in sorted(os.listdir(manifest_dir), reverse=True):
        if not filename.endswith('.json'):
            continue
        manifest_id = filename[:-5]
        try:
            manifest = load_manifest(manifest_id)
        except Exception:
            continue
        if not manifest:
            continue

        summary = manifest.get("summary", {})
        manifests.append({
            "manifest_id": manifest.get("manifest_id", manifest_id),
            "timestamp": manifest.get("timestamp", ""),
            "input_path": manifest.get("input_path", ""),
            "output_path": manifest.get("output_path", ""),
            "mode": manifest.get("mode", "unknown"),
            "operation_count": len(manifest.get("operations", [])),
            "summary": summary,
            "rollback_state": manifest.get("rollback_state", ROLLBACK_STATE_PENDING),
            "is_rollback": manifest.get("is_rollback", False),
        })
        if limit and len(manifests) >= limit:
            break

    return manifests


def get_latest_manifest() -> Optional[Dict]:
    manifests = list_manifests(limit=1)
    if not manifests:
        return None
    return load_manifest(manifests[0]["manifest_id"])


def _rollback_file_entry(manifest: Dict, op_idx: int, dry_run: bool) -> Tuple[str, Optional[str]]:
    ops = manifest.get("operations", [])
    if op_idx >= len(ops):
        return "Skipping invalid operation index", ROLLBACK_STATUS_SKIPPED

    op = ops[op_idx]
    destination = op.get("destination", "")
    link_type = op.get("link_type", "hardlink")

    current_status = op.get("rollback_status", ROLLBACK_STATUS_PENDING)
    if current_status == ROLLBACK_STATUS_SUCCEEDED:
        return f"Skipping already rolled back: '{destination}'", ROLLBACK_STATUS_SKIPPED

    if dry_run:
        message = f"Dry run: would remove {link_type} at '{destination}'"
        return message, ROLLBACK_STATUS_PENDING

    try:
        if os.path.exists(destination) or os.path.islink(destination):
            if os.path.islink(destination) or os.path.isfile(destination):
                os.unlink(destination)
            else:
                os.remove(destination)
            message = f"Removed {link_type} at '{destination}'"
            return message, ROLLBACK_STATUS_SUCCEEDED
        else:
            message = f"Skipping: '{destination}' does not exist"
            return message, ROLLBACK_STATUS_SKIPPED
    except Exception as e:
        error_msg = str(e)
        message = f"Error removing '{destination}': {error_msg}"
        return message, ROLLBACK_STATUS_FAILED, error_msg


def _rollback_dir_entry(manifest: Dict, dir_idx: int, dry_run: bool) -> Tuple[str, Optional[str]]:
    dirs = manifest.get("created_directories", [])
    if dir_idx >= len(dirs):
        return "Skipping invalid directory index", ROLLBACK_STATUS_SKIPPED

    dir_entry = dirs[dir_idx]
    dir_path = dir_entry.get("path", "")
    created_by_run = dir_entry.get("created_by_run", False)

    if not created_by_run:
        return f"Skipping user-owned directory: '{dir_path}'", ROLLBACK_STATUS_NOT_APPLICABLE

    current_status = dir_entry.get("rollback_status", ROLLBACK_STATUS_PENDING)
    if current_status == ROLLBACK_STATUS_SUCCEEDED or current_status == ROLLBACK_STATUS_SKIPPED:
        return f"Skipping already processed: '{dir_path}'", ROLLBACK_STATUS_SKIPPED

    if dry_run:
        message = f"Dry run: would remove empty directory '{dir_path}'"
        return message, ROLLBACK_STATUS_PENDING

    try:
        if os.path.isdir(dir_path) and not os.listdir(dir_path):
            os.rmdir(dir_path)
            message = f"Removed empty directory '{dir_path}'"
            return message, ROLLBACK_STATUS_SUCCEEDED
        elif not os.path.isdir(dir_path):
            message = f"Skipping: '{dir_path}' does not exist"
            return message, ROLLBACK_STATUS_SKIPPED
        else:
            message = f"Skipping: '{dir_path}' is not empty"
            return message, ROLLBACK_STATUS_SKIPPED
    except Exception as e:
        error_msg = str(e)
        message = f"Error removing directory '{dir_path}': {error_msg}"
        return message, ROLLBACK_STATUS_FAILED, error_msg


def _get_rollback_stats(manifest: Dict) -> Dict:
    file_stats = {
        ROLLBACK_STATUS_PENDING: 0,
        ROLLBACK_STATUS_SUCCEEDED: 0,
        ROLLBACK_STATUS_FAILED: 0,
        ROLLBACK_STATUS_SKIPPED: 0,
        ROLLBACK_STATUS_NOT_APPLICABLE: 0,
    }
    for op in manifest.get("operations", []):
        s = op.get("rollback_status", ROLLBACK_STATUS_PENDING)
        file_stats[s] = file_stats.get(s, 0) + 1

    dir_stats = {
        ROLLBACK_STATUS_PENDING: 0,
        ROLLBACK_STATUS_SUCCEEDED: 0,
        ROLLBACK_STATUS_FAILED: 0,
        ROLLBACK_STATUS_SKIPPED: 0,
        ROLLBACK_STATUS_NOT_APPLICABLE: 0,
    }
    for d in manifest.get("created_directories", []):
        s = d.get("rollback_status", ROLLBACK_STATUS_PENDING)
        dir_stats[s] = dir_stats.get(s, 0) + 1

    return {"files": file_stats, "dirs": dir_stats}


def execute_rollback(manifest_id: str, dry_run: bool = False, silent: bool = False, log_file: Optional[str] = None) -> Tuple[bool, str]:
    manifest = load_manifest(manifest_id)
    if not manifest:
        return False, f"Manifest {manifest_id} not found"

    if manifest.get("is_rollback", False):
        return False, f"Manifest {manifest_id} is a rollback record, not an organize operation"

    rb_state = manifest.get("rollback_state", ROLLBACK_STATE_PENDING)

    if rb_state == ROLLBACK_STATE_ROLLED_BACK:
        stats = _get_rollback_stats(manifest)
        return False, (
            f"Manifest {manifest_id} is already fully rolled back.\n"
            f"  Files: {stats['files'].get(ROLLBACK_STATUS_SUCCEEDED, 0)} removed, "
            f"{stats['files'].get(ROLLBACK_STATUS_SKIPPED, 0)} skipped, "
            f"{stats['files'].get(ROLLBACK_STATUS_FAILED, 0)} failed\n"
            f"  Dirs:  {stats['dirs'].get(ROLLBACK_STATUS_SUCCEEDED, 0)} removed, "
            f"{stats['dirs'].get(ROLLBACK_STATUS_SKIPPED, 0)} skipped, "
            f"{stats['dirs'].get(ROLLBACK_STATUS_FAILED, 0)} failed"
        )

    if rb_state == ROLLBACK_STATE_ROLLING_BACK:
        print(f"Resuming rollback of {manifest_id} (was interrupted)...")

    if not dry_run:
        manifest["rollback_state"] = ROLLBACK_STATE_ROLLING_BACK
        manifest["rollback_started_at"] = manifest.get("rollback_started_at") or datetime.now().isoformat()
        save_manifest(manifest)

    errors = []
    file_success = 0
    file_failed = 0

    operations = manifest.get("operations", [])
    for op_idx in range(len(operations)):
        result = _rollback_file_entry(manifest, op_idx, dry_run)
        if len(result) == 2:
            message, new_status = result
            error_msg = None
        else:
            message, new_status, error_msg = result

        if not dry_run:
            manifest["operations"][op_idx]["rollback_status"] = new_status
            manifest["operations"][op_idx]["rollback_error"] = error_msg
            save_manifest(manifest)

        if new_status == ROLLBACK_STATUS_SUCCEEDED:
            file_success += 1
        elif new_status == ROLLBACK_STATUS_FAILED:
            file_failed += 1
            errors.append(message)

        if not silent:
            print(message)
        if log_file:
            with open(log_file, 'a') as f:
                f.write(message + '\n')

    dir_success = 0
    dir_failed = 0

    created_dirs = manifest.get("created_directories", [])
    sorted_dir_indices = sorted(
        range(len(created_dirs)),
        key=lambda i: len(created_dirs[i].get("path", "")),
        reverse=True
    )

    for dir_idx in sorted_dir_indices:
        result = _rollback_dir_entry(manifest, dir_idx, dry_run)
        if len(result) == 2:
            message, new_status = result
            error_msg = None
        else:
            message, new_status, error_msg = result

        if not dry_run:
            manifest["created_directories"][dir_idx]["rollback_status"] = new_status
            manifest["created_directories"][dir_idx]["rollback_error"] = error_msg
            save_manifest(manifest)

        if new_status == ROLLBACK_STATUS_SUCCEEDED:
            dir_success += 1
        elif new_status == ROLLBACK_STATUS_FAILED:
            dir_failed += 1
            errors.append(message)

        if not silent:
            print(message)
        if log_file:
            with open(log_file, 'a') as f:
                f.write(message + '\n')

    rollback_manifest_id, rollback_manifest = create_manifest(
        execution_results=[],
        input_path=manifest.get("output_path", ""),
        output_path=manifest.get("input_path", ""),
        mode=f"rollback_{manifest.get('mode', 'unknown')}",
        link_type_counts={"hardlink": 0, "symlink": 0},
        dirs_created_by_run=[],
    )
    rollback_manifest["is_rollback"] = True
    rollback_manifest["rolled_back_manifest_id"] = manifest_id
    rollback_manifest["rollback_summary"] = {
        "files_succeeded": file_success,
        "files_failed": file_failed,
        "dirs_succeeded": dir_success,
        "dirs_failed": dir_failed,
        "errors": errors,
    }

    if not dry_run:
        if file_failed == 0 and dir_failed == 0:
            manifest["rollback_state"] = ROLLBACK_STATE_ROLLED_BACK
        else:
            manifest["rollback_state"] = ROLLBACK_STATE_ROLLBACK_FAILED
        manifest["rollback_completed_at"] = datetime.now().isoformat()
        manifest["rollback_manifest_id"] = rollback_manifest_id
        save_manifest(manifest)
        save_manifest(rollback_manifest)

    if errors:
        return False, (
            f"Rollback completed with errors:\n"
            f"  Files: {file_success} succeeded, {file_failed} failed\n"
            f"  Dirs:  {dir_success} succeeded, {dir_failed} failed\n"
            f"  Errors: {'; '.join(errors[:3])}"
            + (f" ... ({len(errors) - 3} more)" if len(errors) > 3 else "")
        )
    return True, (
        f"Rollback completed successfully:\n"
        f"  Files: {file_success} removed\n"
        f"  Dirs:  {dir_success} removed"
    )


def delete_manifest(manifest_id: str) -> Tuple[bool, str]:
    manifest_dir = get_manifest_storage_path()
    manifest_path = os.path.join(manifest_dir, f"{manifest_id}.json")
    if not os.path.exists(manifest_path):
        return False, f"Manifest {manifest_id} not found"
    try:
        os.remove(manifest_path)
        return True, f"Manifest {manifest_id} deleted successfully"
    except Exception as e:
        return False, f"Error deleting manifest {manifest_id}: {e}"


def clear_all_manifests() -> Tuple[bool, str]:
    manifest_dir = get_manifest_storage_path()
    if not os.path.exists(manifest_dir):
        return True, "No manifests to clear"
    try:
        count = 0
        for filename in os.listdir(manifest_dir):
            if filename.endswith('.json'):
                os.remove(os.path.join(manifest_dir, filename))
                count += 1
        return True, f"Cleared {count} manifests"
    except Exception as e:
        return False, f"Error clearing manifests: {e}"


def _rollback_state_label(state: str) -> str:
    labels = {
        ROLLBACK_STATE_PENDING: "Pending",
        ROLLBACK_STATE_ROLLING_BACK: "Rolling (interrupted)",
        ROLLBACK_STATE_ROLLED_BACK: "Fully Rolled Back",
        ROLLBACK_STATE_ROLLBACK_FAILED: "Rollback Failed",
    }
    return labels.get(state, state)


def print_manifest_info(manifest: Dict) -> None:
    print("=" * 60)
    print(f"Manifest ID: {manifest.get('manifest_id', 'unknown')}")
    print(f"Timestamp: {manifest.get('timestamp', 'unknown')}")
    print(f"Mode: {manifest.get('mode', 'unknown')}")
    print(f"Input path: {manifest.get('input_path', 'unknown')}")
    print(f"Output path: {manifest.get('output_path', 'unknown')}")

    summary = manifest.get('summary', {})
    if summary:
        print(f"Results: {summary.get('success', '?')} success / {summary.get('failed', '?')} failed / {summary.get('skipped', '?')} skipped / {summary.get('total', '?')} total")

    rb_state = manifest.get('rollback_state', ROLLBACK_STATE_PENDING)
    print(f"Rollback state: {_rollback_state_label(rb_state)}")

    if rb_state != ROLLBACK_STATE_PENDING:
        stats = _get_rollback_stats(manifest)
        fs = stats["files"]
        ds = stats["dirs"]
        print(f"  Files: {fs.get(ROLLBACK_STATUS_SUCCEEDED, 0)} removed / {fs.get(ROLLBACK_STATUS_SKIPPED, 0)} skipped / {fs.get(ROLLBACK_STATUS_FAILED, 0)} failed / {fs.get(ROLLBACK_STATUS_PENDING, 0)} pending")
        print(f"  Dirs:  {ds.get(ROLLBACK_STATUS_SUCCEEDED, 0)} removed / {ds.get(ROLLBACK_STATUS_SKIPPED, 0)} skipped / {ds.get(ROLLBACK_STATUS_FAILED, 0)} failed / {ds.get(ROLLBACK_STATUS_PENDING, 0)} pending")

    if manifest.get("rollback_started_at"):
        print(f"Rollback started: {manifest.get('rollback_started_at')}")
    if manifest.get("rollback_completed_at"):
        print(f"Rollback completed: {manifest.get('rollback_completed_at')}")

    print(f"Created directories: {len(manifest.get('created_directories', []))}")
    for d in manifest.get('created_directories', []):
        flags = []
        if d.get('created_by_run'):
            flags.append("new")
        rb_s = d.get('rollback_status', ROLLBACK_STATUS_PENDING)
        if rb_s != ROLLBACK_STATUS_PENDING:
            flags.append(f"rb:{rb_s}")
        flag_str = f" ({', '.join(flags)})" if flags else ""
        print(f"  - {d.get('path', 'unknown')}{flag_str}")

    print(f"Link type counts: {manifest.get('link_type_counts', {'hardlink': 0, 'symlink': 0})}")

    if manifest.get('is_rollback'):
        print(f"Type: ROLLBACK RECORD")
        print(f"Rollback of: {manifest.get('rolled_back_manifest_id', 'N/A')}")
        rb_summary = manifest.get('rollback_summary', {})
        print(f"Rollback result: Files {rb_summary.get('files_succeeded', 0)}/{rb_summary.get('files_failed', 0)}, Dirs {rb_summary.get('dirs_succeeded', 0)}/{rb_summary.get('dirs_failed', 0)}")

    print("=" * 60)
    if manifest.get('operations', []):
        print("Successful operations:")
        for i, op in enumerate(manifest.get('operations', []), 1):
            rb_s = op.get('rollback_status', ROLLBACK_STATUS_PENDING)
            rb_flag = f" [rb:{rb_s}]" if rb_s != ROLLBACK_STATUS_PENDING else ""
            print(f"  {i}. {op.get('link_type', 'unknown')}{rb_flag}:")
            print(f"     Source: {op.get('source', 'unknown')}")
            print(f"     Dest:   {op.get('destination', 'unknown')}")
            if op.get('folder_name'):
                print(f"     Folder: {op['folder_name']}")
            if op.get('new_file_name'):
                print(f"     Rename: {op['new_file_name']}")
            if op.get('rollback_error'):
                print(f"     RB Err: {op['rollback_error']}")

    failed_ops = manifest.get('failed_operations', [])
    if failed_ops:
        print("Failed operations (never created, nothing to roll back):")
        for i, op in enumerate(failed_ops, 1):
            print(f"  {i}. {op.get('link_type', 'unknown')}:")
            print(f"     Source: {op.get('source', 'unknown')}")
            print(f"     Dest:   {op.get('destination', 'unknown')}")
            print(f"     Error:  {op.get('error', 'N/A')}")
    print()
