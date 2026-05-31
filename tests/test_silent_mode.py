import os
import sys
import io
import pytest
from output_filter import OutputManager
from data_processing_common import (
    execute_operations,
    process_files_by_type,
    process_files_by_date,
)
from file_utils import (
    collect_file_paths,
    display_directory_tree,
    separate_files_by_type,
)


class TestFullPipelineSilent:
    """Test a realistic type-mode pipeline: directory tree, file operations, Rich progress — all silent."""

    def _simulate_tree(self, operations, base_path):
        tree = {}
        for op in operations:
            rel_path = os.path.relpath(op['destination'], base_path)
            parts = rel_path.split(os.sep)
            current_level = tree
            for part in parts:
                if part not in current_level:
                    current_level[part] = {}
                current_level = current_level[part]
        return tree

    def _print_tree(self, tree, om, prefix=''):
        pointers = ['├── '] * (len(tree) - 1) + ['└── '] if tree else []
        for pointer, key in zip(pointers, tree):
            om.log(prefix + pointer + key)
            if tree[key]:
                extension = '│   ' if pointer == '├── ' else '    '
                self._print_tree(tree[key], om, prefix + extension)

    def test_type_sorting_pipeline_completely_silent(self, sample_test_files, tmpdir):
        input_dir, files = sample_test_files
        output_dir = os.path.join(tmpdir, 'output')
        log_file = os.path.join(tmpdir, 'pipeline_log.txt')

        old_stdout = sys.stdout
        old_stderr = sys.stderr
        cap_stdout = io.StringIO()
        cap_stderr = io.StringIO()
        sys.stdout = cap_stdout
        sys.stderr = cap_stderr

        try:
            om = OutputManager(silent=True, log_file=log_file)

            om.separator()
            om.log(f"Input path: {input_dir}")
            om.log(f"Output path: {output_dir}")

            file_paths = collect_file_paths(input_dir)
            om.log(f"Found {len(file_paths)} files")

            om.log("Directory tree:")
            display_directory_tree(input_dir, output_mgr=om)

            om.log("Processing by type...")
            operations = process_files_by_type(
                file_paths, output_dir, dry_run=False, output_mgr=om
            )
            om.log(f"Generated {len(operations)} operations")

            om.log("Proposed directory structure:")
            simulated_tree = self._simulate_tree(operations, output_dir)
            om.log(os.path.abspath(output_dir))
            self._print_tree(simulated_tree, om)

            om.log("Performing file operations...")
            execute_operations(operations, dry_run=False, output_mgr=om)

            om.log("Files organized successfully")
            om.separator()
        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr

        stdout_output = cap_stdout.getvalue()
        stderr_output = cap_stderr.getvalue()
        log_content = open(log_file).read()

        assert stdout_output.strip() == "", f"stdout leaked: {repr(stdout_output[:300])}"
        assert stderr_output.strip() == "", f"stderr leaked: {repr(stderr_output[:300])}"

        expected_in_log = [
            "Input path:",
            "Output path:",
            "Found 5 files",
            "Directory tree:",
            "document.txt",
            "data.csv",
            "notes.md",
            "Processing by type...",
            "Generated 5 operations",
            "Performing file operations...",
            "Files organized successfully",
            "text_files",
            "Created hardlink",
        ]
        for expected in expected_in_log:
            assert expected in log_content, f"Missing in log: {repr(expected)}"

    def test_date_sorting_pipeline_completely_silent(self, sample_test_files, tmpdir):
        input_dir, files = sample_test_files
        output_dir = os.path.join(tmpdir, 'output_date')
        log_file = os.path.join(tmpdir, 'pipeline_date_log.txt')

        old_stdout = sys.stdout
        old_stderr = sys.stderr
        cap_stdout = io.StringIO()
        cap_stderr = io.StringIO()
        sys.stdout = cap_stdout
        sys.stderr = cap_stderr

        try:
            om = OutputManager(silent=True, log_file=log_file)

            file_paths = collect_file_paths(input_dir)
            om.log(f"Found {len(file_paths)} files")

            om.log("Processing by date...")
            operations = process_files_by_date(
                file_paths, output_dir, dry_run=False, output_mgr=om
            )
            om.log(f"Generated {len(operations)} operations")

            execute_operations(operations, dry_run=False, output_mgr=om)
            om.log("Files organized by date")
        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr

        stdout_output = cap_stdout.getvalue()
        stderr_output = cap_stderr.getvalue()
        log_content = open(log_file).read()

        assert stdout_output.strip() == "", f"stdout leaked: {repr(stdout_output[:300])}"
        assert stderr_output.strip() == "", f"stderr leaked: {repr(stderr_output[:300])}"

        assert "Found 5 files" in log_content
        assert "Processing by date..." in log_content
        assert "Generated 5 operations" in log_content
        assert "Files organized by date" in log_content


class TestVerboseMode:
    """Test that verbose mode still outputs to terminal (regression)."""

    def test_verbose_mode_outputs_to_terminal(self, sample_test_files, capsys):
        input_dir, files = sample_test_files

        om = OutputManager(silent=False, log_file=None)
        om.log("Test log message")
        om.user_prompt("Test user prompt")

        captured = capsys.readouterr()
        assert "Test log message" in captured.out
        assert "Test user prompt" in captured.out


class TestFileSeparation:
    """Test that separate_files_by_type still works correctly (regression)."""

    def test_separate_images_and_text(self, sample_test_files):
        input_dir, files = sample_test_files
        file_paths = collect_file_paths(input_dir)

        image_files, text_files = separate_files_by_type(file_paths)

        assert len(image_files) == 1, f"Expected 1 image file, got {len(image_files)}"
        assert len(text_files) == 4, f"Expected 4 text files, got {len(text_files)}"

        image_names = [os.path.basename(f) for f in image_files]
        text_names = [os.path.basename(f) for f in text_files]

        assert 'image.png' in image_names
        assert 'document.txt' in text_names
        assert 'data.csv' in text_names
        assert 'notes.md' in text_names
        assert 'report.pdf' in text_names


class TestTypeSortingRegression:
    """Regression tests for type sorting behavior."""

    def test_type_sorting_creates_correct_folders(self, sample_test_files, tmpdir):
        input_dir, files = sample_test_files
        output_dir = os.path.join(tmpdir, 'output')
        log_file = os.path.join(tmpdir, 'type_log.txt')

        om = OutputManager(silent=True, log_file=log_file)
        file_paths = collect_file_paths(input_dir)
        operations = process_files_by_type(
            file_paths, output_dir, dry_run=False, output_mgr=om
        )
        execute_operations(operations, dry_run=False, output_mgr=om)

        assert os.path.exists(os.path.join(output_dir, 'text_files', 'plain_text_files'))
        assert os.path.exists(os.path.join(output_dir, 'text_files', 'pdf_files'))
        assert os.path.exists(os.path.join(output_dir, 'others'))

        plain_text_dir = os.path.join(output_dir, 'text_files', 'plain_text_files')
        plain_text_files = os.listdir(plain_text_dir)
        assert 'document.txt' in plain_text_files
        assert 'notes.md' in plain_text_files

        others_dir = os.path.join(output_dir, 'others')
        others_files = os.listdir(others_dir)
        assert 'data.csv' in others_files

        pdf_dir = os.path.join(output_dir, 'text_files', 'pdf_files')
        pdf_files = os.listdir(pdf_dir)
        assert 'report.pdf' in pdf_files

        image_files_dir = os.path.join(output_dir, 'image_files')
        image_files_list = os.listdir(image_files_dir)
        assert 'image.png' in image_files_list


class TestDateSortingRegression:
    """Regression tests for date sorting behavior."""

    def test_date_sorting_creates_year_month_folders(self, sample_test_files, tmpdir):
        input_dir, files = sample_test_files
        output_dir = os.path.join(tmpdir, 'output')
        log_file = os.path.join(tmpdir, 'date_log.txt')

        om = OutputManager(silent=True, log_file=log_file)
        file_paths = collect_file_paths(input_dir)
        operations = process_files_by_date(
            file_paths, output_dir, dry_run=False, output_mgr=om
        )
        execute_operations(operations, dry_run=False, output_mgr=om)

        year_folders = [
            d for d in os.listdir(output_dir)
            if os.path.isdir(os.path.join(output_dir, d)) and d.isdigit()
        ]
        assert len(year_folders) >= 1, "Should have at least one year folder"

        for year_folder in year_folders:
            year_path = os.path.join(output_dir, year_folder)
            month_folders = os.listdir(year_path)
            assert len(month_folders) >= 1, f"Year {year_folder} should have month folders"
