#!/usr/bin/env python3
"""README supported file types synchronization script.

This script validates and updates the README 'Supported File Types' section
to match the FILE_CATEGORIES mapping in file_utils.py.

Usage:
    python scripts/sync_readme.py           # Validate and report
    python scripts/sync_readme.py --check   # Validate only, exit 1 if mismatch
    python scripts/sync_readme.py --update  # Update README to match FILE_CATEGORIES
"""
import os
import sys
import re
import argparse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, PROJECT_ROOT)

from file_utils import FILE_CATEGORIES


def get_supported_formats_for_readme():
    """Get formatted supported file types for README."""
    lines = []
    for cat_name, cat_data in FILE_CATEGORIES.items():
        if cat_name == 'images':
            continue
        ext_str = ', '.join(f'`{ext}`' for ext in cat_data['extensions'])
        lines.append(f"- **{cat_data['display_name']}:** {ext_str}")
    return '\n'.join(lines)


def get_image_formats_for_readme():
    """Get formatted image file types for README."""
    ext_str = ', '.join(f'`{ext}`' for ext in FILE_CATEGORIES['images']['extensions'])
    return f"- **{FILE_CATEGORIES['images']['display_name']}:** {ext_str}"


def get_complete_readme_section():
    """Get the complete 'Supported File Types' section for README."""
    lines = ['## Supported File Types 📁', '']
    lines.append(get_image_formats_for_readme())
    lines.append(get_supported_formats_for_readme())
    return '\n'.join(lines)


def validate_readme(readme_path=None):
    """Validate that README supported formats match FILE_CATEGORIES.

    Returns (is_valid, actual_section, expected_section)
    """
    if readme_path is None:
        readme_path = os.path.join(PROJECT_ROOT, 'README.md')

    with open(readme_path, 'r', encoding='utf-8') as f:
        readme_content = f.read()

    expected_section = get_complete_readme_section()

    pattern = r'## Supported File Types.*?(?=\n## |\Z)'
    match = re.search(pattern, readme_content, re.DOTALL)
    if not match:
        return False, None, expected_section

    actual_section = match.group(0).strip()
    expected_section = expected_section.strip()

    is_valid = actual_section == expected_section
    return is_valid, actual_section, expected_section


def update_readme(readme_path=None):
    """Update README 'Supported File Types' section to match FILE_CATEGORIES."""
    if readme_path is None:
        readme_path = os.path.join(PROJECT_ROOT, 'README.md')

    with open(readme_path, 'r', encoding='utf-8') as f:
        readme_content = f.read()

    new_section = get_complete_readme_section()
    pattern = r'## Supported File Types.*?(?=\n## |\Z)'
    new_content = re.sub(pattern, new_section, readme_content, count=1, flags=re.DOTALL)

    with open(readme_path, 'w', encoding='utf-8') as f:
        f.write(new_content)

    return True


def main():
    parser = argparse.ArgumentParser(
        description='Synchronize README supported file types with FILE_CATEGORIES'
    )
    parser.add_argument(
        '--check',
        action='store_true',
        help='Only check if README is in sync, exit with code 1 if not'
    )
    parser.add_argument(
        '--update',
        action='store_true',
        help='Update README to match FILE_CATEGORIES'
    )
    args = parser.parse_args()

    print("=" * 60)
    print("README <-> FILE_CATEGORIES Synchronization")
    print("=" * 60)
    print()

    print("FILE_CATEGORIES entries:")
    for cat, data in FILE_CATEGORIES.items():
        print(f"  {cat}: {data['extensions']}")
    print()

    is_valid, actual, expected = validate_readme()

    if args.check:
        if is_valid:
            print("✓ README is in sync with FILE_CATEGORIES.")
            return 0
        else:
            print("✗ README is OUT OF SYNC with FILE_CATEGORIES!")
            print()
            print("Expected (from FILE_CATEGORIES):")
            print(expected)
            print()
            print("Actual (in README):")
            print(actual)
            print()
            print("Run: python scripts/sync_readme.py --update")
            return 1
    elif args.update:
        if is_valid:
            print("✓ README is already in sync. No changes needed.")
            return 0
        update_readme()
        is_valid, _, _ = validate_readme()
        if is_valid:
            print("✓ README updated successfully to match FILE_CATEGORIES.")
            return 0
        else:
            print("✗ Failed to update README.")
            return 1
    else:
        if is_valid:
            print("✓ README is in sync with FILE_CATEGORIES.")
        else:
            print("✗ README is OUT OF SYNC with FILE_CATEGORIES!")
            print()
            print("Expected (from FILE_CATEGORIES):")
            print("-" * 40)
            print(expected)
            print("-" * 40)
            print()
            print("Actual (in README):")
            print("-" * 40)
            print(actual)
            print("-" * 40)
            print()
            print("To fix, run: python scripts/sync_readme.py --update")
        return 0


if __name__ == '__main__':
    sys.exit(main())
