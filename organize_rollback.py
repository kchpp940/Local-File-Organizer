import os
import json
import datetime

from path_manager import RunPaths
from organize_manifest import load_manifest


def rollback_operations(manifest_file, run_paths: RunPaths, dry_run=False):
    manifest = load_manifest(manifest_file)
    operations = manifest["operations"]

    rollback_results = []
    for op in reversed(operations):
        dest = op['destination']
        source = op['source']

        result = {
            "original_source": source,
            "destination": dest,
            "success": False,
            "error": None
        }

        if os.path.exists(dest):
            try:
                if not dry_run:
                    if os.path.islink(dest):
                        os.remove(dest)
                    else:
                        os.remove(dest)
                result["success"] = True
            except Exception as e:
                result["error"] = str(e)
        else:
            result["error"] = "Destination file does not exist"

        rollback_results.append(result)

    rollback_record = {
        "manifest_file": manifest_file,
        "timestamp": datetime.datetime.now().isoformat(),
        "dry_run": dry_run,
        "results": rollback_results
    }

    rollback_file = run_paths.rollback_file()
    with open(rollback_file, 'w') as f:
        json.dump(rollback_record, f, indent=2, default=str)

    return rollback_results, rollback_file


def list_rollback_records(run_paths: RunPaths):
    if not os.path.exists(run_paths.rollback_history):
        return []
    return sorted([f for f in os.listdir(run_paths.rollback_history) if f.endswith('.json')])


def load_rollback_record(rollback_file):
    with open(rollback_file, 'r') as f:
        return json.load(f)
