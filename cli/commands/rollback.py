import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from organize_manifest import (
    get_latest_manifest,
    get_latest_manifest_path,
    load_manifest,
    list_manifests,
    mark_rolled_back
)
from organize_summary import print_manifest_info, print_history_table


def get_yes_no(prompt: str) -> bool:
    while True:
        response = input(prompt).strip().lower()
        if response in ('yes', 'y'):
            return True
        elif response in ('no', 'n'):
            return False
        elif response == '/exit':
            print("退出程序")
            sys.exit(0)
        else:
            print("请输入 'yes' 或 'no'。退出请输入 '/exit'。")


def _remove_file(file_path: str) -> bool:
    try:
        if os.path.islink(file_path):
            os.unlink(file_path)
        elif os.path.isfile(file_path):
            os.remove(file_path)
        else:
            return False
        return True
    except Exception as e:
        print(f"删除文件失败 {file_path}: {e}")
        return False


def _cleanup_empty_dirs(base_path: str):
    for root, dirs, files in os.walk(base_path, topdown=False):
        for dir_name in dirs:
            dir_path = os.path.join(root, dir_name)
            try:
                if not os.listdir(dir_path):
                    os.rmdir(dir_path)
            except Exception:
                pass


def _rollback_operations(operations, target_path):
    success_count = 0
    failed_count = 0

    for op in operations:
        dest = op.get('destination')
        if dest and os.path.exists(dest):
            if _remove_file(dest):
                success_count += 1
            else:
                failed_count += 1

    _cleanup_empty_dirs(target_path)
    return success_count, failed_count


def run_rollback_latest(args) -> int:
    target_path = os.path.abspath(args.target_path or '.')

    latest_manifest = get_latest_manifest(target_path)
    if not latest_manifest:
        print("没有找到可回滚的操作记录")
        return 1

    if not args.yes:
        print_manifest_info(latest_manifest)
        if not get_yes_no("是否确认回滚? (yes/no): "):
            print("用户取消回滚")
            return 0

    operations = latest_manifest.get('operations', [])
    success_count, failed_count = _rollback_operations(operations, target_path)

    latest_path = get_latest_manifest_path(target_path)
    if latest_path:
        mark_rolled_back(target_path, latest_path)

    print("-" * 50)
    print(f"回滚完成: 成功 {success_count}, 失败 {failed_count}")
    print("-" * 50)
    return 0 if failed_count == 0 else 1


def run_rollback_manifest(args) -> int:
    if not args.manifest:
        print("错误: 请指定 manifest 文件路径 (--manifest)")
        return 1

    manifest_path = os.path.abspath(args.manifest)
    target_path = os.path.dirname(os.path.dirname(manifest_path))

    manifest = load_manifest(manifest_path)

    if not args.yes:
        print_manifest_info(manifest)
        if not get_yes_no("是否确认回滚? (yes/no): "):
            print("用户取消回滚")
            return 0

    operations = manifest.get('operations', [])
    success_count, failed_count = _rollback_operations(operations, target_path)

    mark_rolled_back(target_path, manifest_path)

    print("-" * 50)
    print(f"回滚完成: 成功 {success_count}, 失败 {failed_count}")
    print("-" * 50)
    return 0 if failed_count == 0 else 1


def run_rollback_all(args) -> int:
    target_path = os.path.abspath(args.target_path or '.')

    manifests = list_manifests(target_path)
    if not manifests:
        print("没有找到可回滚的操作记录")
        return 1

    if not args.yes:
        print(f"即将回滚 {len(manifests)} 次操作")
        if not get_yes_no("是否确认回滚所有操作? (yes/no): "):
            print("用户取消回滚")
            return 0

    total_success = 0
    total_failed = 0

    for manifest_path in manifests:
        manifest = load_manifest(manifest_path)
        operations = manifest.get('operations', [])
        success_count, failed_count = _rollback_operations(operations, target_path)
        total_success += success_count
        total_failed += failed_count
        mark_rolled_back(target_path, manifest_path)

    print("-" * 50)
    print(f"全部回滚完成: 成功 {total_success}, 失败 {total_failed}")
    print("-" * 50)
    return 0 if total_failed == 0 else 1


def run_rollback_command(args) -> int:
    if args.manifest:
        return run_rollback_manifest(args)
    elif args.all:
        return run_rollback_all(args)
    else:
        return run_rollback_latest(args)


def run_history_command(args) -> int:
    target_path = os.path.abspath(args.target_path)
    manifest_paths = list_manifests(target_path, limit=args.count)

    if not manifest_paths:
        print(f"在 {target_path} 中没有找到整理历史记录")
        return 0

    records = []
    for path in manifest_paths:
        manifest = load_manifest(path)
        records.append({
            'timestamp': manifest.get('timestamp', 'N/A'),
            'mode': manifest.get('mode', 'N/A'),
            'file_count': len(manifest.get('operations', [])),
            'input_path': manifest.get('input_path', 'N/A'),
        })

    print_history_table(records)
    return 0
