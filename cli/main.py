#!/usr/bin/env python3
"""
CLI 入口 - 薄入口层，只做参数解析和命令分发
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cli.args import parse_args, is_interactive_mode
from cli.commands.organize import run_batch_mode
from cli.commands.rollback import run_rollback_command, run_history_command


def main():
    """主入口函数"""
    args = parse_args()

    if is_interactive_mode(args):
        from cli.interactive import run
        return run()

    if args.command == 'rollback':
        return run_rollback_command(args)
    elif args.command == 'history':
        return run_history_command(args)
    elif args.batch:
        return run_batch_mode(args)
    else:
        from cli.interactive import run
        return run()


if __name__ == '__main__':
    sys.exit(main())
