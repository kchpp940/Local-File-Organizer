#!/usr/bin/env python3
"""
智能文件整理工具 - 主入口

分发逻辑：
- 无参数 → 进入交互模式 (cli.interactive.run())
- 有参数 → 进入 CLI 模式 (cli.main.main())
"""

import sys


def main():
    if len(sys.argv) == 1:
        from cli.interactive import run
        sys.exit(run())
    else:
        from cli.main import main as cli_main
        sys.exit(cli_main())


if __name__ == '__main__':
    main()
