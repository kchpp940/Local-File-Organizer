import os
import json
import datetime
from typing import Dict, List, Any, Optional


def get_organize_dir(output_path: str) -> str:
    return os.path.join(output_path, '.organize')


def get_rollback_dir(output_path: str) -> str:
    return os.path.join(get_organize_dir(output_path), 'rollback_history')


def ensure_organize_dirs(output_path: str) -> None:
    os.makedirs(get_organize_dir(output_path), exist_ok=True)
    os.makedirs(get_rollback_dir(output_path), exist_ok=True)


def generate_manifest(
    input_path: str,
    output_path: str,
    mode: str,
    operations: List[Dict[str, Any]],
    profile: Optional[str] = None,
) -> Dict[str, Any]:
    timestamp = datetime.datetime.now().isoformat()
    return {
        'timestamp': timestamp,
        'input_path': input_path,
        'output_path': output_path,
        'mode': mode,
        'profile': profile,
        'operations': operations,
    }


def save_manifest(manifest: Dict[str, Any]) -> str:
    output_path = manifest['output_path']
    ensure_organize_dirs(output_path)

    timestamp = datetime.datetime.now()
    timestamp_str = timestamp.strftime('%Y%m%d_%H%M%S')
    manifest_filename = f'manifest_{timestamp_str}.json'
    manifest_path = os.path.join(get_organize_dir(output_path), manifest_filename)

    with open(manifest_path, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    latest_path = os.path.join(get_organize_dir(output_path), 'manifest_latest.json')
    with open(latest_path, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    return manifest_path


def load_latest_manifest(output_path: str) -> Optional[Dict[str, Any]]:
    latest_path = os.path.join(get_organize_dir(output_path), 'manifest_latest.json')
    if os.path.exists(latest_path):
        with open(latest_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None


def rollback_manifest(output_path: str, manifest: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    if manifest is None:
        manifest = load_latest_manifest(output_path)
    if manifest is None:
        return []

    rollback_results = []
    for op in manifest.get('operations', []):
        if op.get('status') not in ('success', None):
            continue

        dest = op['destination']
        result = {
            'source': dest,
            'original_source': op['source'],
            'status': 'pending',
            'error': None,
        }

        try:
            if os.path.exists(dest):
                os.remove(dest)
                result['status'] = 'rolled_back'
            else:
                result['status'] = 'already_removed'
        except Exception as e:
            result['status'] = 'failed'
            result['error'] = str(e)

        rollback_results.append(result)

    ensure_organize_dirs(output_path)
    timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    rollback_filename = f'rolled_back_{timestamp}.json'
    rollback_path = os.path.join(get_rollback_dir(output_path), rollback_filename)

    rollback_data = {
        'timestamp': datetime.datetime.now().isoformat(),
        'original_manifest_timestamp': manifest.get('timestamp'),
        'rollback_operations': rollback_results,
    }

    with open(rollback_path, 'w', encoding='utf-8') as f:
        json.dump(rollback_data, f, indent=2, ensure_ascii=False)

    return rollback_results
