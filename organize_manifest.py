import json
import os
import shutil
from datetime import datetime
from typing import List, Dict, Optional


MANIFEST_DIR = ".organize"
MANIFEST_PREFIX = "manifest_"
LATEST_MANIFEST = "manifest_latest.json"
ROLLBACK_HISTORY_DIR = "rollback_history"


def _manifest_dir(output_path: str) -> str:
    return os.path.join(os.path.abspath(output_path), MANIFEST_DIR)


def _rollback_dir(output_path: str) -> str:
    return os.path.join(_manifest_dir(output_path), ROLLBACK_HISTORY_DIR)


def _ensure_dirs(output_path: str):
    os.makedirs(_manifest_dir(output_path), exist_ok=True)
    os.makedirs(_rollback_dir(output_path), exist_ok=True)


def _generate_filename() -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{MANIFEST_PREFIX}{timestamp}.json"


def save_manifest(
    output_path: str,
    input_path: str,
    operations: List[Dict],
    mode: str,
    profile: Optional[str] = None
) -> str:
    """保存操作记录到 manifest 文件

    Args:
        output_path: 输出目录路径
        input_path: 输入目录路径
        operations: 操作列表（复用现有 operation 格式）
        mode: 整理模式
        profile: 配置文件名

    Returns:
        保存的 manifest 文件路径
    """
    _ensure_dirs(output_path)

    abs_output = os.path.abspath(output_path)

    manifest = {
        "timestamp": datetime.now().isoformat(),
        "input_path": os.path.abspath(input_path),
        "output_path": abs_output,
        "mode": mode,
        "profile": profile,
        "operations": [
            {
                "source": os.path.abspath(op["source"]),
                "destination": os.path.abspath(op["destination"]),
                "link_type": op.get("link_type", "hardlink"),
                "status": op.get("status", "success")
            }
            for op in operations
        ]
    }

    filename = _generate_filename()
    manifest_path = os.path.join(_manifest_dir(output_path), filename)

    with open(manifest_path, 'w', encoding='utf-8') as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    latest_path = os.path.join(_manifest_dir(output_path), LATEST_MANIFEST)
    shutil.copy2(manifest_path, latest_path)

    return manifest_path


def load_manifest(manifest_path: str) -> Dict:
    """加载 manifest 文件"""
    with open(manifest_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def get_latest_manifest(output_path: str) -> Optional[Dict]:
    """获取最近一次的 manifest 数据"""
    latest_path = os.path.join(_manifest_dir(output_path), LATEST_MANIFEST)
    if os.path.exists(latest_path):
        return load_manifest(latest_path)
    return None


def get_latest_manifest_path(output_path: str) -> Optional[str]:
    """获取最近一次的 manifest 文件路径"""
    latest_path = os.path.join(_manifest_dir(output_path), LATEST_MANIFEST)
    if os.path.exists(latest_path):
        return latest_path
    return None


def list_manifests(output_path: str, limit: Optional[int] = None) -> List[str]:
    """列出所有 manifest 文件，按时间倒序排列"""
    mdir = _manifest_dir(output_path)
    if not os.path.exists(mdir):
        return []

    manifests = [
        os.path.join(mdir, f)
        for f in os.listdir(mdir)
        if f.startswith(MANIFEST_PREFIX) and f != LATEST_MANIFEST and f.endswith('.json')
    ]
    manifests.sort(reverse=True)

    if limit:
        manifests = manifests[:limit]

    return manifests


def mark_rolled_back(output_path: str, manifest_path: str):
    """将 manifest 标记为已回滚"""
    if not os.path.exists(manifest_path):
        return

    filename = os.path.basename(manifest_path)
    rolled_back_path = os.path.join(_rollback_dir(output_path), f"rolled_back_{filename}")

    shutil.move(manifest_path, rolled_back_path)

    latest_path = os.path.join(_manifest_dir(output_path), LATEST_MANIFEST)
    if os.path.exists(latest_path):
        try:
            latest_data = load_manifest(latest_path)
            orig_data = load_manifest(rolled_back_path)
            if latest_data.get("timestamp") == orig_data.get("timestamp"):
                manifests = list_manifests(output_path, limit=1)
                if manifests:
                    shutil.copy2(manifests[0], latest_path)
                else:
                    os.remove(latest_path)
        except (json.JSONDecodeError, IOError):
            pass
