from typing import Dict, List


def print_operations_summary(operations, output_path, simulated_tree=None):
    """打印操作预览摘要"""
    print("-" * 50)
    print("建议的目录结构:")
    print(output_path)
    if simulated_tree:
        _print_tree(simulated_tree)
    print("-" * 50)


def print_manifest_info(manifest: Dict):
    """打印 manifest 信息摘要"""
    operations = manifest.get('operations', [])
    print("=" * 60)
    print("即将回滚以下操作:")
    print("-" * 60)
    print(f"时间: {manifest.get('timestamp', 'N/A')}")
    print(f"输入目录: {manifest.get('input_path', 'N/A')}")
    print(f"输出目录: {manifest.get('output_path', 'N/A')}")
    print(f"整理模式: {manifest.get('mode', 'N/A')}")
    print(f"文件数量: {len(operations)}")
    print("=" * 60)


def print_history_table(records: List[Dict]):
    """打印历史记录表格"""
    if not records:
        return

    print("\n" + "=" * 80)
    print(f"整理历史记录 (最近 {len(records)} 条)".center(80))
    print("=" * 80)
    print(f"{'序号':<4} {'时间':<25} {'模式':<10} {'文件数':<8} {'输入目录'}")
    print("-" * 80)

    for i, rec in enumerate(records, 1):
        timestamp = rec.get('timestamp', 'N/A')[:19]
        mode = rec.get('mode', 'N/A')
        file_count = rec.get('file_count', 0)
        input_path = rec.get('input_path', 'N/A')
        if len(input_path) > 40:
            input_path = '...' + input_path[-37:]
        print(f"{i:<4} {timestamp:<25} {mode:<10} {file_count:<8} {input_path}")

    print("=" * 80)


def _print_tree(tree, prefix=''):
    pointers = ['├── '] * (len(tree) - 1) + ['└── '] if tree else []
    for pointer, key in zip(pointers, tree):
        print(prefix + pointer + key)
        if tree[key]:
            extension = '│   ' if pointer == '├── ' else '    '
            _print_tree(tree[key], prefix + extension)
