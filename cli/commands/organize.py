import os
import sys
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.organizer import organize_files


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


def run_batch_mode(args) -> int:
    """批处理模式 - 复用 app/organizer.organize_files()"""
    if not args.input_path:
        print("错误: 批处理模式需要指定输入路径")
        return 1

    if not args.mode:
        print("错误: 批处理模式需要指定整理模式 (-m/--mode)")
        return 1

    input_path = os.path.abspath(args.input_path)
    output_path = args.output_path
    silent = args.silent
    log_file = args.log_file if silent else None
    profile = getattr(args, 'profile', None)

    print("=" * 60)
    print("           智能文件整理工具 - 批处理模式")
    print("=" * 60)
    print(f"输入目录: {input_path}")
    print(f"输出目录: {output_path or '(默认)'}")
    print(f"整理模式: {args.mode}")
    print("=" * 60)

    def confirm_callback(operations, simulated_tree):
        if args.yes:
            return True
        return get_yes_no("是否确认执行这些操作? (yes/no): ")

    result = organize_files(
        input_path=input_path,
        output_path=output_path,
        mode=args.mode,
        silent=silent,
        log_file=log_file,
        profile=profile,
        confirm_callback=confirm_callback
    )

    if result.success:
        print(f"\n✓ 整理完成！共处理 {result.file_count} 个文件")
        print(f"✓ 操作记录已保存: {result.manifest_path}")
        return 0
    else:
        print(f"\n✗ 整理失败")
        for error in result.errors:
            print(f"  错误: {error}")
        return 1
