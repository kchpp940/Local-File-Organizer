import os
import sys
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.organizer import organize_files, OrganizeResult


def get_yes_no(prompt: str) -> bool:
    """提示用户输入 yes/no"""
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


def get_mode_selection() -> str:
    """提示用户选择整理模式"""
    while True:
        print("\n请选择文件整理模式:")
        print("1. 按内容 (AI 智能分类)")
        print("2. 按日期")
        print("3. 按类型")
        response = input("请输入 1, 2, 或 3 (退出请输入 '/exit'): ").strip()
        if response == '/exit':
            print("退出程序")
            sys.exit(0)
        elif response == '1':
            return 'content'
        elif response == '2':
            return 'date'
        elif response == '3':
            return 'type'
        else:
            print("无效选择。请输入 1, 2, 或 3。退出请输入 '/exit'。")


def get_input_path() -> str:
    """获取输入目录路径"""
    while True:
        input_path = input("\n请输入要整理的目录路径: ").strip()
        if os.path.exists(input_path):
            return input_path
        print(f"路径不存在: {input_path}，请重新输入。")


def get_output_path(input_path: str) -> Optional[str]:
    """获取输出目录路径，返回 None 表示使用默认值"""
    default_output = os.path.join(os.path.dirname(input_path), 'organized_folder')
    output_path = input(
        f"请输入输出目录路径 (直接回车使用默认: {default_output}): "
    ).strip()
    if not output_path:
        return None
    return output_path


def run() -> int:
    """运行交互模式（原 main.py 的完整交互流程）

    只负责用户交互，实际整理逻辑调用 app/organizer.organize_files()
    """
    print("=" * 60)
    print("           智能文件整理工具 - 交互模式")
    print("=" * 60)

    print("-" * 50)
    print("** 注意: 静默模式会将所有输出写入日志文件，不在终端显示 **")
    silent = get_yes_no("是否启用静默模式? (yes/no): ")
    log_file = 'operation_log.txt' if silent else None

    while True:
        if not silent:
            print("-" * 50)

        input_path = get_input_path()
        output_path = get_output_path(input_path)
        mode = get_mode_selection()

        while True:
            def confirm_callback(operations, simulated_tree):
                return get_yes_no("是否确认执行这些操作? (yes/no): ")

            result = organize_files(
                input_path=input_path,
                output_path=output_path,
                mode=mode,
                silent=silent,
                log_file=log_file,
                confirm_callback=confirm_callback
            )

            if result.success:
                print(f"\n✓ 整理完成！共处理 {result.file_count} 个文件")
                print(f"✓ 操作记录已保存: {result.manifest_path}")
                break
            elif result.errors:
                print(f"\n✗ 整理失败: {result.errors[0]}")
                if not get_yes_no("是否要尝试其他整理模式? (yes/no): "):
                    break
            else:
                if not get_yes_no("是否要选择其他整理模式? (yes/no): "):
                    break

        if not get_yes_no("\n是否要整理另一个目录? (yes/no): "):
            break

    print("\n感谢使用智能文件整理工具！")
    return 0
