#!/usr/bin/env python3
"""Local File Organizer - Entry point.

No arguments: interactive mode (prompts for all settings).
With arguments: CLI mode (delegates to cli.py).
"""

import sys

from config import Config, ResolvedConfig
from cli.organize import organize_files
from cli.interactive import gather_interactive_overrides, get_yes_no, get_input_path_prompt


def ensure_nltk_data():
    import nltk
    nltk.download('stopwords', quiet=True)
    nltk.download('punkt', quiet=True)
    nltk.download('wordnet', quiet=True)


def run_interactive():
    """Interactive mode: gather overrides from user, build config, organize."""
    config = Config()
    ensure_nltk_data()

    while True:
        input_path = get_input_path_prompt()

        profile_name, overrides = gather_interactive_overrides(config, input_path)

        runtime_config = config.build_runtime_config(
            input_path=input_path,
            overrides=overrides,
            profile_name=profile_name
        )

        if not runtime_config.silent_mode:
            print(f"\nUsing profile: {runtime_config.profile_name}")
            print(f"Duplicate strategy: {runtime_config.duplicate_strategy}")

        data = runtime_config.to_dict()
        data['dry_run'] = False
        execute_config = ResolvedConfig(data)

        organize_files(execute_config, input_path)

        if not get_yes_no("Would you like to organize another directory? (yes/no): "):
            break


def main():
    """Dispatch: no args -> interactive, with args -> CLI."""
    if len(sys.argv) > 1:
        from cli import main_cli
        sys.exit(main_cli())
    else:
        run_interactive()


if __name__ == '__main__':
    main()
