import os
import json
import datetime
from typing import Optional, List, Dict, Any, Tuple

from operation_model import Operation, OrganizeMode


def get_organize_dir(output_path: str) -> str:
    return os.path.join(output_path, '.organize')


def save_manifest(
    operations: List[Operation],
    input_path: str,
    output_path: str,
    mode: OrganizeMode,
    profile: Optional[str] = None
) -> str:
    organize_dir = get_organize_dir(output_path)
    os.makedirs(organize_dir, exist_ok=True)

    timestamp = datetime.datetime.now().isoformat()
    timestamp_safe = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')

    manifest_data = {
        'timestamp': timestamp,
        'input_path': input_path,
        'output_path': output_path,
        'mode': mode.value,
        'profile': profile,
        'operations': [op.to_dict() for op in operations],
    }

    manifest_filename = f'manifest_{timestamp_safe}.json'
    manifest_path = os.path.join(organize_dir, manifest_filename)
    with open(manifest_path, 'w', encoding='utf-8') as f:
        json.dump(manifest_data, f, indent=2, ensure_ascii=False)

    latest_path = os.path.join(organize_dir, 'manifest_latest.json')
    with open(latest_path, 'w', encoding='utf-8') as f:
        json.dump(manifest_data, f, indent=2, ensure_ascii=False)

    return manifest_path


def load_manifest(manifest_path: str) -> Tuple[List[Operation], Dict[str, Any]]:
    with open(manifest_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    operations = [Operation.from_dict(op_data) for op_data in data.get('operations', [])]
    metadata = {
        'timestamp': data.get('timestamp'),
        'input_path': data.get('input_path'),
        'output_path': data.get('output_path'),
        'mode': data.get('mode'),
        'profile': data.get('profile'),
    }
    return operations, metadata


def load_latest_manifest(output_path: str) -> Optional[Tuple[List[Operation], Dict[str, Any]]]:
    latest_path = os.path.join(get_organize_dir(output_path), 'manifest_latest.json')
    if not os.path.exists(latest_path):
        return None
    return load_manifest(latest_path)
