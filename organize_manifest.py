import os
import json
import datetime

from path_manager import RunPaths


def save_manifest(run_paths: RunPaths, operations, input_path, output_path, mode):
    manifest = {
        "run_id": run_paths.run_id,
        "timestamp": datetime.datetime.now().isoformat(),
        "input_path": input_path,
        "output_path": output_path,
        "mode": mode,
        "operations_count": len(operations),
        "operations": operations
    }

    manifest_file = run_paths.manifest_file()
    with open(manifest_file, 'w') as f:
        json.dump(manifest, f, indent=2, default=str)

    return manifest_file


def load_manifest(manifest_file):
    with open(manifest_file, 'r') as f:
        return json.load(f)


def save_dry_run_preview(run_paths: RunPaths, input_path, output_path, mode, operations, timestamp):
    preview = {
        "input_path": input_path,
        "output_path": output_path,
        "mode": mode,
        "operations_count": len(operations),
        "operations": operations,
        "timestamp": timestamp
    }

    preview_file = run_paths.dry_run_file()
    with open(preview_file, 'w') as f:
        json.dump(preview, f, indent=2, default=str)

    return preview_file


def list_manifests(run_paths: RunPaths):
    if not os.path.exists(run_paths.manifests):
        return []
    return sorted([f for f in os.listdir(run_paths.manifests) if f.endswith('.json')])
