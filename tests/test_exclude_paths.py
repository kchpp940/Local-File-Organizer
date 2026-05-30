import io
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from file_utils import build_exclude_paths, collect_file_paths, display_directory_tree


@pytest.fixture
def sandbox(tmp_path):
    input_dir = tmp_path / "input"
    input_dir.mkdir()
    (input_dir / "file1.txt").write_text("hello")
    (input_dir / "subdir").mkdir()
    (input_dir / "subdir" / "file2.jpg").write_text("img")
    return tmp_path


def _populate_organized_folder(input_dir):
    organized = input_dir / "organized_folder"
    organized.mkdir(parents=True, exist_ok=True)
    (organized / "photos").mkdir(exist_ok=True)
    (organized / "photos" / "file1.txt").write_text("organized")
    (organized / "file3.txt").write_text("organized2")


def _relpaths(paths, base):
    return sorted(os.path.relpath(p, base) for p in paths)


class TestBuildExcludePaths:

    def test_output_inside_input(self, sandbox):
        input_path = str(sandbox / "input")
        output_path = str(sandbox / "input" / "organized_folder")
        result = build_exclude_paths(input_path, output_path)
        assert len(result) == 1
        assert os.path.normpath(os.path.abspath(output_path)) in result

    def test_output_inside_input_with_log_inside(self, sandbox):
        input_path = str(sandbox / "input")
        output_path = str(sandbox / "input" / "organized_folder")
        log_path = str(sandbox / "input" / "operation_log.txt")
        result = build_exclude_paths(input_path, output_path, log_file=log_path)
        assert len(result) == 2
        assert os.path.normpath(os.path.abspath(output_path)) in result
        assert os.path.normpath(os.path.abspath(log_path)) in result

    def test_output_outside_input(self, sandbox):
        input_path = str(sandbox / "input")
        output_path = str(sandbox / "external_output")
        result = build_exclude_paths(input_path, output_path)
        assert result == []

    def test_log_outside_input(self, sandbox):
        input_path = str(sandbox / "input")
        output_path = str(sandbox / "input" / "organized_folder")
        log_path = str(sandbox / "external_output" / "log.txt")
        result = build_exclude_paths(input_path, output_path, log_file=log_path)
        assert len(result) == 1
        assert os.path.normpath(os.path.abspath(output_path)) in result

    def test_log_none(self, sandbox):
        input_path = str(sandbox / "input")
        output_path = str(sandbox / "input" / "organized_folder")
        result = build_exclude_paths(input_path, output_path, log_file=None)
        assert len(result) == 1

    def test_log_empty_string(self, sandbox):
        input_path = str(sandbox / "input")
        output_path = str(sandbox / "input" / "organized_folder")
        result = build_exclude_paths(input_path, output_path, log_file="")
        assert len(result) == 1

    def test_output_equals_input_is_not_excluded(self, sandbox):
        input_path = str(sandbox / "input")
        result = build_exclude_paths(input_path, input_path)
        assert result == []

    def test_output_deeply_nested_inside_input(self, sandbox):
        input_path = str(sandbox / "input")
        deep = sandbox / "input" / "a" / "b" / "c"
        deep.mkdir(parents=True)
        output_path = str(deep)
        result = build_exclude_paths(input_path, output_path)
        assert len(result) == 1
        assert os.path.normpath(os.path.abspath(output_path)) in result

    def test_same_name_sibling_not_excluded(self, sandbox):
        sibling = sandbox / "input_sibling"
        sibling.mkdir()
        input_path = str(sandbox / "input")
        output_path = str(sibling)
        result = build_exclude_paths(input_path, output_path)
        assert result == []

    def test_input_is_single_file_output_sibling_dir(self, sandbox):
        file_path = str(sandbox / "input" / "file1.txt")
        output_path = str(sandbox / "input" / "organized_folder")
        result = build_exclude_paths(file_path, output_path)
        assert os.path.normpath(os.path.abspath(output_path)) in result

    def test_input_is_single_file_log_sibling(self, sandbox):
        file_path = str(sandbox / "input" / "file1.txt")
        output_path = str(sandbox / "input" / "organized_folder")
        log_path = str(sandbox / "input" / "operation_log.txt")
        result = build_exclude_paths(file_path, output_path, log_file=log_path)
        assert len(result) == 2

    def test_input_is_single_file_output_outside(self, sandbox):
        file_path = str(sandbox / "input" / "file1.txt")
        output_path = str(sandbox / "external_output")
        result = build_exclude_paths(file_path, output_path)
        assert result == []

    def test_output_path_with_trailing_slash(self, sandbox):
        input_path = str(sandbox / "input")
        output_path = str(sandbox / "input" / "organized_folder") + os.sep
        result = build_exclude_paths(input_path, output_path)
        assert len(result) == 1

    def test_symlinked_input_path(self, sandbox):
        input_path = str(sandbox / "input")
        link_path = str(sandbox / "input_link")
        os.symlink(input_path, link_path)
        output_path = str(sandbox / "input_link" / "organized_folder")
        result = build_exclude_paths(link_path, output_path)
        assert len(result) == 1


class TestCollectFilePaths:

    def test_no_exclusion(self, sandbox):
        input_path = str(sandbox / "input")
        files = collect_file_paths(input_path)
        rels = _relpaths(files, input_path)
        assert "file1.txt" in rels
        assert os.path.join("subdir", "file2.jpg") in rels

    def test_exclude_organized_folder(self, sandbox):
        input_dir = sandbox / "input"
        _populate_organized_folder(input_dir)
        input_path = str(input_dir)
        output_path = str(input_dir / "organized_folder")
        excl = build_exclude_paths(input_path, output_path)
        files = collect_file_paths(input_path, exclude_paths=excl)
        rels = _relpaths(files, input_path)
        for r in rels:
            assert not r.startswith("organized_folder"), f"organized_folder leaked: {r}"

    def test_exclude_organized_folder_and_log(self, sandbox):
        input_dir = sandbox / "input"
        _populate_organized_folder(input_dir)
        (input_dir / "operation_log.txt").write_text("log")
        input_path = str(input_dir)
        output_path = str(input_dir / "organized_folder")
        log_path = str(input_dir / "operation_log.txt")
        excl = build_exclude_paths(input_path, output_path, log_file=log_path)
        files = collect_file_paths(input_path, exclude_paths=excl)
        rels = _relpaths(files, input_path)
        for r in rels:
            assert not r.startswith("organized_folder")
            assert "operation_log.txt" not in r

    def test_output_outside_no_false_exclusion(self, sandbox):
        input_dir = sandbox / "input"
        _populate_organized_folder(input_dir)
        input_path = str(input_dir)
        output_path = str(sandbox / "external_output")
        excl = build_exclude_paths(input_path, output_path)
        files = collect_file_paths(input_path, exclude_paths=excl)
        rels = _relpaths(files, input_path)
        assert len(rels) == 4

    def test_single_file_input_returns_file_only(self, sandbox):
        file_path = str(sandbox / "input" / "file1.txt")
        result = collect_file_paths(file_path)
        assert result == [file_path]

    def test_single_file_input_exclusion_ignored(self, sandbox):
        file_path = str(sandbox / "input" / "file1.txt")
        output_path = str(sandbox / "input" / "organized_folder")
        excl = build_exclude_paths(file_path, output_path)
        result = collect_file_paths(file_path, exclude_paths=excl)
        assert result == [file_path]

    def test_re_organize_same_directory(self, sandbox):
        input_dir = sandbox / "input"
        _populate_organized_folder(input_dir)
        input_path = str(input_dir)
        output_path = str(input_dir / "organized_folder")
        excl = build_exclude_paths(input_path, output_path)
        files = collect_file_paths(input_path, exclude_paths=excl)
        rels = _relpaths(files, input_path)
        for r in rels:
            assert not r.startswith("organized_folder")
        assert "file1.txt" in rels
        assert os.path.join("subdir", "file2.jpg") in rels

    def test_exclude_deeply_nested_output(self, sandbox):
        input_dir = sandbox / "input"
        deep = input_dir / "a" / "b" / "c"
        deep.mkdir(parents=True)
        (deep / "deep_file.txt").write_text("deep")
        input_path = str(input_dir)
        output_path = str(deep)
        excl = build_exclude_paths(input_path, output_path)
        files = collect_file_paths(input_path, exclude_paths=excl)
        rels = _relpaths(files, input_path)
        for r in rels:
            assert not r.startswith(os.path.join("a", "b", "c"))

    def test_hidden_files_always_excluded(self, sandbox):
        input_dir = sandbox / "input"
        (input_dir / ".hidden").write_text("secret")
        input_path = str(input_dir)
        files = collect_file_paths(input_path)
        rels = _relpaths(files, input_path)
        assert ".hidden" not in rels

    def test_output_equals_input_all_files_still_collected(self, sandbox):
        input_dir = sandbox / "input"
        input_path = str(input_dir)
        excl = build_exclude_paths(input_path, input_path)
        files = collect_file_paths(input_path, exclude_paths=excl)
        rels = _relpaths(files, input_path)
        assert len(rels) >= 2

    def test_exclude_multiple_subdirs(self, sandbox):
        input_dir = sandbox / "input"
        (input_dir / "organized_folder").mkdir()
        (input_dir / "organized_folder" / "a.txt").write_text("a")
        (input_dir / "logs").mkdir()
        (input_dir / "logs" / "b.txt").write_text("b")
        input_path = str(input_dir)
        excl = [os.path.abspath(str(input_dir / "organized_folder")),
                os.path.abspath(str(input_dir / "logs"))]
        files = collect_file_paths(input_path, exclude_paths=excl)
        rels = _relpaths(files, input_path)
        for r in rels:
            assert not r.startswith("organized_folder")
            assert not r.startswith("logs")

    def test_exclude_paths_empty_list_same_as_none(self, sandbox):
        input_path = str(sandbox / "input")
        files_none = collect_file_paths(input_path, exclude_paths=None)
        files_empty = collect_file_paths(input_path, exclude_paths=[])
        assert sorted(files_none) == sorted(files_empty)

    def test_nonexistent_exclude_path_does_not_error(self, sandbox):
        input_path = str(sandbox / "input")
        excl = [os.path.abspath(str(sandbox / "input" / "does_not_exist"))]
        files = collect_file_paths(input_path, exclude_paths=excl)
        assert len(files) >= 2


class TestDisplayDirectoryTree:

    def _capture_tree(self, path, exclude_paths=None):
        buf = io.StringIO()
        old_stdout = sys.stdout
        sys.stdout = buf
        try:
            display_directory_tree(path, exclude_paths=exclude_paths)
        finally:
            sys.stdout = old_stdout
        return buf.getvalue()

    def test_no_exclusion_shows_all(self, sandbox):
        input_path = str(sandbox / "input")
        output = self._capture_tree(input_path)
        assert "file1.txt" in output
        assert "subdir" in output

    def test_exclusion_hides_organized_folder(self, sandbox):
        input_dir = sandbox / "input"
        _populate_organized_folder(input_dir)
        input_path = str(input_dir)
        output_path = str(input_dir / "organized_folder")
        excl = build_exclude_paths(input_path, output_path)
        output = self._capture_tree(input_path, exclude_paths=excl)
        assert "organized_folder" not in output

    def test_exclusion_hides_log_file(self, sandbox):
        input_dir = sandbox / "input"
        (input_dir / "operation_log.txt").write_text("log")
        input_path = str(input_dir)
        output_path = str(input_dir / "organized_folder")
        log_path = str(input_dir / "operation_log.txt")
        excl = build_exclude_paths(input_path, output_path, log_file=log_path)
        output = self._capture_tree(input_path, exclude_paths=excl)
        assert "operation_log.txt" not in output

    def test_single_file_input(self, sandbox):
        file_path = str(sandbox / "input" / "file1.txt")
        output = self._capture_tree(file_path)
        assert "file1.txt" in output

    def test_exclude_deeply_nested_dir(self, sandbox):
        input_dir = sandbox / "input"
        deep = input_dir / "a" / "b" / "c"
        deep.mkdir(parents=True)
        (deep / "deep_file.txt").write_text("deep")
        input_path = str(input_dir)
        output_path = str(deep)
        excl = build_exclude_paths(input_path, output_path)
        output = self._capture_tree(input_path, exclude_paths=excl)
        assert "deep_file.txt" not in output

    def test_output_outside_no_false_removal(self, sandbox):
        input_dir = sandbox / "input"
        _populate_organized_folder(input_dir)
        input_path = str(input_dir)
        output_path = str(sandbox / "external_output")
        excl = build_exclude_paths(input_path, output_path)
        output = self._capture_tree(input_path, exclude_paths=excl)
        assert "organized_folder" in output

    def test_output_equals_input_shows_all(self, sandbox):
        input_dir = sandbox / "input"
        input_path = str(input_dir)
        excl = build_exclude_paths(input_path, input_path)
        output = self._capture_tree(input_path, exclude_paths=excl)
        assert "file1.txt" in output

    def test_exclude_paths_empty_list_same_as_none(self, sandbox):
        input_path = str(sandbox / "input")
        out_none = self._capture_tree(input_path, exclude_paths=None)
        out_empty = self._capture_tree(input_path, exclude_paths=[])
        assert out_none == out_empty
