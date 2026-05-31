import argparse
import os


def create_parser():
    """创建命令行参数解析器

    无参数时默认进入交互模式，与原有行为一致
    """
    parser = argparse.ArgumentParser(
        prog='file-organizer',
        description='智能文件整理工具 - 按内容、日期或类型自动整理文件',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python main.py                    # 进入原交互模式（无参数默认行为）
  python main.py -m type -b -y ./data  # 批处理模式按类型整理
  python main.py rollback            # 回滚最近一次操作
  python main.py history             # 查看历史记录
        """
    )

    parser.add_argument(
        'input_path',
        nargs='?',
        help='要整理的目录路径（可选，批处理模式需要）'
    )

    parser.add_argument(
        '-o', '--output',
        dest='output_path',
        help='输出目录路径 (默认: 输入目录下的 organized_folder)'
    )

    parser.add_argument(
        '-m', '--mode',
        choices=['content', 'date', 'type'],
        help='整理模式: content(按内容AI分类), date(按日期), type(按类型)'
    )

    parser.add_argument(
        '-s', '--silent',
        action='store_true',
        help='静默模式，输出到日志文件'
    )

    parser.add_argument(
        '--log-file',
        default='operation_log.txt',
        help='静默模式下的日志文件路径 (默认: operation_log.txt)'
    )

    parser.add_argument(
        '-y', '--yes',
        action='store_true',
        help='自动确认操作，无需交互'
    )

    parser.add_argument(
        '-b', '--batch',
        action='store_true',
        help='批处理模式，直接执行无需交互'
    )

    parser.add_argument(
        '-p', '--profile',
        help='使用配置文件中的预设配置'
    )

    subparsers = parser.add_subparsers(dest='command', help='其他命令')

    _add_rollback_subcommand(subparsers)
    _add_history_subcommand(subparsers)

    return parser


def _add_rollback_subcommand(subparsers):
    """添加 rollback 子命令"""
    rollback_parser = subparsers.add_parser(
        'rollback',
        help='回滚文件整理操作',
        description='回滚指定的文件整理操作，删除创建的文件链接'
    )

    rollback_parser.add_argument(
        'target_path',
        nargs='?',
        default='.',
        help='整理目标目录路径 (默认: 当前目录)'
    )

    rollback_group = rollback_parser.add_mutually_exclusive_group()

    rollback_group.add_argument(
        '-l', '--latest',
        action='store_true',
        default=True,
        help='回滚最近一次操作 (默认)'
    )

    rollback_group.add_argument(
        '--manifest',
        help='指定要回滚的 manifest 文件路径'
    )

    rollback_group.add_argument(
        '--all',
        action='store_true',
        help='回滚指定目录下的所有整理操作'
    )

    rollback_parser.add_argument(
        '-y', '--yes',
        action='store_true',
        help='自动确认回滚，无需交互'
    )

    rollback_parser.add_argument(
        '-s', '--silent',
        action='store_true',
        help='静默模式'
    )

    rollback_parser.add_argument(
        '--log-file',
        default='operation_log.txt',
        help='静默模式下的日志文件路径'
    )


def _add_history_subcommand(subparsers):
    """添加 history 子命令"""
    history_parser = subparsers.add_parser(
        'history',
        help='查看整理历史记录',
        description='显示指定目录下的文件整理历史记录'
    )

    history_parser.add_argument(
        'target_path',
        nargs='?',
        default='.',
        help='目标目录路径 (默认: 当前目录)'
    )

    history_parser.add_argument(
        '-n', '--count',
        type=int,
        default=5,
        help='显示最近 N 条记录 (默认: 5)'
    )


def parse_args(args=None):
    """解析命令行参数"""
    parser = create_parser()
    return parser.parse_args(args)


def is_interactive_mode(args) -> bool:
    """判断是否为交互模式

    无参数或只有 --silent/--log-file 等非必需参数时，进入交互模式
    """
    if args.command:
        return False

    if args.batch:
        return False

    if args.mode or args.input_path:
        return False

    return True
