"""Tests for README consistency with FILE_CATEGORIES.

This test will FAIL if README 'Supported File Types' section does not match
the FILE_CATEGORIES mapping in file_utils.py. This ensures documentation
cannot drift from the implementation.

If this test fails, run:
    python scripts/sync_readme.py --update
"""
import os
import re
import sys

import pytest

from file_utils import FILE_CATEGORIES


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
README_PATH = os.path.join(PROJECT_ROOT, 'README.md')


def _get_supported_formats_for_readme():
    lines = []
    for cat_name, cat_data in FILE_CATEGORIES.items():
        if cat_name == 'images':
            continue
        ext_str = ', '.join(f'`{ext}`' for ext in cat_data['extensions'])
        lines.append(f"- **{cat_data['display_name']}:** {ext_str}")
    return '\n'.join(lines)


def _get_image_formats_for_readme():
    ext_str = ', '.join(f'`{ext}`' for ext in FILE_CATEGORIES['images']['extensions'])
    return f"- **{FILE_CATEGORIES['images']['display_name']}:** {ext_str}"


def _get_complete_readme_section():
    lines = ['## Supported File Types 📁', '']
    lines.append(_get_image_formats_for_readme())
    lines.append(_get_supported_formats_for_readme())
    return '\n'.join(lines)


def _read_readme_section():
    """Extract the 'Supported File Types' section from README."""
    with open(README_PATH, 'r', encoding='utf-8') as f:
        readme_content = f.read()

    pattern = r'## Supported File Types.*?(?=\n## |\Z)'
    match = re.search(pattern, readme_content, re.DOTALL)
    if not match:
        return None
    return match.group(0).strip()


class TestReadmeSync:
    """Test README consistency with FILE_CATEGORIES."""

    def test_readme_exists(self):
        assert os.path.exists(README_PATH), "README.md not found"

    def test_readme_has_supported_file_types_section(self):
        section = _read_readme_section()
        assert section is not None, (
            "README.md does not contain '## Supported File Types' section. "
            "Run: python scripts/sync_readme.py --update"
        )

    def test_readme_matches_file_categories(self):
        """ASSERT that README matches FILE_CATEGORIES.

        This test is designed to FAIL when documentation drifts from code.
        """
        actual = _read_readme_section()
        expected = _get_complete_readme_section().strip()

        assert actual is not None, "README section not found"

        if actual != expected:
            pytest.fail(
                "README 'Supported File Types' section does not match FILE_CATEGORIES.\n\n"
                "Expected (from FILE_CATEGORIES):\n"
                f"{'-' * 60}\n"
                f"{expected}\n"
                f"{'-' * 60}\n\n"
                "Actual (in README):\n"
                f"{'-' * 60}\n"
                f"{actual}\n"
                f"{'-' * 60}\n\n"
                "To fix, run: python scripts/sync_readme.py --update"
            )

    def test_critical_formats_in_readme(self):
        """Verify .csv, .ppt, .pptx appear in README."""
        section = _read_readme_section()
        assert section is not None

        critical_exts = ['.csv', '.ppt', '.pptx']
        for ext in critical_exts:
            assert f'`{ext}`' in section, (
                f"'{ext}' missing from README Supported File Types. "
                "Run: python scripts/sync_readme.py --update"
            )

    def test_all_extensions_in_readme(self):
        """Verify every extension in FILE_CATEGORIES appears in README."""
        section = _read_readme_section()
        assert section is not None

        for cat_data in FILE_CATEGORIES.values():
            for ext in cat_data['extensions']:
                assert f'`{ext}`' in section, (
                    f"'{ext}' (from {cat_data['display_name']}) missing from README. "
                    "Run: python scripts/sync_readme.py --update"
                )

    def test_sync_readme_script_available(self):
        """Verify the sync script exists."""
        sync_script = os.path.join(PROJECT_ROOT, 'scripts', 'sync_readme.py')
        assert os.path.exists(sync_script), "scripts/sync_readme.py not found"
