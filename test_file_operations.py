import os
import errno
import tempfile
import shutil
import unittest
from unittest.mock import patch

from data_processing_common import (
    resolve_destination_conflict,
    link_file_with_fallback,
    execute_operations,
    process_files_by_date,
    process_files_by_type,
    compute_operations,
    build_summary,
    write_summary_to_log,
    Strategy,
    FileOperationResult,
)


class TestResolveDestinationConflict(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_no_conflict_returns_original(self):
        dest = os.path.join(self.temp_dir, "photo.jpg")
        result = resolve_destination_conflict(dest)
        self.assertEqual(result, dest)

    def test_single_conflict_adds_1(self):
        dest = os.path.join(self.temp_dir, "photo.jpg")
        with open(dest, "w") as f:
            f.write("existing")
        result = resolve_destination_conflict(dest)
        self.assertEqual(result, os.path.join(self.temp_dir, "photo_1.jpg"))

    def test_multiple_conflicts_increments(self):
        dest = os.path.join(self.temp_dir, "photo.jpg")
        for i in ["", "_1", "_2"]:
            with open(os.path.join(self.temp_dir, f"photo{i}.jpg"), "w") as f:
                f.write("existing")
        result = resolve_destination_conflict(dest)
        self.assertEqual(result, os.path.join(self.temp_dir, "photo_3.jpg"))

    def test_conflict_without_extension(self):
        dest = os.path.join(self.temp_dir, "readme")
        with open(dest, "w") as f:
            f.write("existing")
        result = resolve_destination_conflict(dest)
        self.assertEqual(result, os.path.join(self.temp_dir, "readme_1"))


class TestLinkFileWithFallback(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.source = os.path.join(self.temp_dir, "source.txt")
        with open(self.source, "w") as f:
            f.write("test content")

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_hardlink_success(self):
        dest = os.path.join(self.temp_dir, "dest.txt")
        strategy, error, attempts = link_file_with_fallback(self.source, dest)
        self.assertEqual(strategy, Strategy.HARDLINK)
        self.assertIsNone(error)
        self.assertEqual(attempts, [])
        self.assertTrue(os.path.exists(dest))

    def test_hardlink_cross_device_falls_back_to_copy(self):
        dest = os.path.join(self.temp_dir, "dest.txt")
        original_link = os.link

        def failing_link(*args, **kwargs):
            raise OSError(errno.EXDEV, "Cross-device link")

        with patch("os.link", side_effect=failing_link):
            strategy, error, attempts = link_file_with_fallback(self.source, dest)

        self.assertEqual(strategy, Strategy.COPY)
        self.assertIsNone(error)
        self.assertEqual(len(attempts), 1)
        self.assertEqual(attempts[0][0], "hardlink")
        self.assertEqual(attempts[0][1], "cross-device")
        self.assertTrue(os.path.exists(dest))

    def test_hardlink_permission_denied_falls_back_to_copy(self):
        dest = os.path.join(self.temp_dir, "dest.txt")

        def failing_link(*args, **kwargs):
            raise OSError(errno.EPERM, "Operation not permitted")

        with patch("os.link", side_effect=failing_link):
            strategy, error, attempts = link_file_with_fallback(self.source, dest)

        self.assertEqual(strategy, Strategy.COPY)
        self.assertIsNone(error)
        self.assertEqual(len(attempts), 1)
        self.assertEqual(attempts[0][0], "hardlink")
        self.assertEqual(attempts[0][1], "permission")
        self.assertTrue(os.path.exists(dest))

    def test_hardlink_eacces_falls_back_to_copy(self):
        dest = os.path.join(self.temp_dir, "dest.txt")

        def failing_link(*args, **kwargs):
            raise OSError(errno.EACCES, "Permission denied")

        with patch("os.link", side_effect=failing_link):
            strategy, error, attempts = link_file_with_fallback(self.source, dest)

        self.assertEqual(strategy, Strategy.COPY)
        self.assertIsNone(error)
        self.assertEqual(attempts[0][1], "permission")

    def test_both_strategies_fail_returns_none(self):
        dest = os.path.join(self.temp_dir, "dest.txt")

        def fail_all(*args, **kwargs):
            raise OSError(errno.EIO, "Disk error")

        with patch("os.link", side_effect=fail_all), \
             patch("shutil.copy2", side_effect=fail_all):
            strategy, error, attempts = link_file_with_fallback(self.source, dest)

        self.assertIsNone(strategy)
        self.assertIsNotNone(error)
        self.assertEqual(len(attempts), 2)


class TestExecuteOperations(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.input_dir = os.path.join(self.temp_dir, "input")
        self.output_dir = os.path.join(self.temp_dir, "output")
        os.makedirs(self.input_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _make_file(self, name, content="test"):
        path = os.path.join(self.input_dir, name)
        with open(path, "w") as f:
            f.write(content)
        return path

    def test_hardlink_success_result(self):
        src = self._make_file("file.txt")
        operations = [{
            "source": src,
            "destination": os.path.join(self.output_dir, "file.txt"),
        }]

        results = execute_operations(operations, dry_run=False, silent=True)

        self.assertEqual(len(results), 1)
        r = results[0]
        self.assertTrue(r.success)
        self.assertEqual(r.strategy, Strategy.HARDLINK)
        self.assertEqual(r.source, src)
        self.assertEqual(r.final_destination, os.path.join(self.output_dir, "file.txt"))
        self.assertEqual(r.attempts, [])

    def test_cross_device_fallback_to_copy_result(self):
        src = self._make_file("file.txt")
        operations = [{
            "source": src,
            "destination": os.path.join(self.output_dir, "file.txt"),
        }]

        def failing_link(*args, **kwargs):
            raise OSError(errno.EXDEV, "Cross-device link")

        with patch("os.link", side_effect=failing_link):
            results = execute_operations(operations, dry_run=False, silent=True)

        self.assertEqual(len(results), 1)
        r = results[0]
        self.assertTrue(r.success)
        self.assertEqual(r.strategy, Strategy.COPY)
        self.assertEqual(len(r.attempts), 1)
        self.assertEqual(r.attempts[0][1], "cross-device")

    def test_destination_conflict_in_result(self):
        src1 = self._make_file("photo.jpg", "first")
        src2 = self._make_file("other.jpg", "second")
        existing_dest = os.path.join(self.output_dir, "photo.jpg")
        with open(existing_dest, "w") as f:
            f.write("existing")

        operations = [
            {"source": src1, "destination": existing_dest},
        ]

        results = execute_operations(operations, dry_run=False, silent=True)

        self.assertEqual(len(results), 1)
        r = results[0]
        self.assertTrue(r.success)
        self.assertNotEqual(r.final_destination, r.original_destination)
        self.assertTrue(r.final_destination.endswith("photo_1.jpg"))
        self.assertTrue(os.path.exists(r.final_destination))

    def test_dry_run_produces_skipped_results(self):
        src = self._make_file("file.txt")
        operations = [{
            "source": src,
            "destination": os.path.join(self.output_dir, "file.txt"),
        }]

        results = execute_operations(operations, dry_run=True, silent=True)

        self.assertEqual(len(results), 1)
        r = results[0]
        self.assertFalse(r.success)
        self.assertEqual(r.strategy, Strategy.SKIPPED)
        self.assertEqual(r.error_message, "dry run")


class TestAllModesResultConsistency(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.input_dir = os.path.join(self.temp_dir, "input")
        self.output_dir = os.path.join(self.temp_dir, "output")
        os.makedirs(self.input_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _make_file(self, name, ext=None):
        if ext:
            name = f"{name}.{ext}"
        path = os.path.join(self.input_dir, name)
        with open(path, "w") as f:
            f.write("content")
        return path

    def test_date_mode_produces_valid_results(self):
        src = self._make_file("report", "txt")
        file_paths = [src]
        operations = process_files_by_date(file_paths, self.output_dir)

        self.assertGreater(len(operations), 0)
        op = operations[0]
        self.assertIn("source", op)
        self.assertIn("destination", op)
        self.assertNotIn("link_type", op)

        results = execute_operations(operations, dry_run=False, silent=True)
        self.assertEqual(len(results), 1)
        r = results[0]
        self.assertTrue(r.success)
        self.assertIsInstance(r.strategy, Strategy)
        self.assertTrue(os.path.exists(r.final_destination))
        self.assertIn(r.final_destination, [r.final_destination])

    def test_type_mode_produces_valid_results(self):
        src = self._make_file("photo", "jpg")
        file_paths = [src]
        operations = process_files_by_type(file_paths, self.output_dir)

        self.assertGreater(len(operations), 0)
        op = operations[0]
        self.assertIn("source", op)
        self.assertIn("destination", op)
        self.assertNotIn("link_type", op)

        results = execute_operations(operations, dry_run=False, silent=True)
        self.assertEqual(len(results), 1)
        r = results[0]
        self.assertTrue(r.success)
        self.assertIsInstance(r.strategy, Strategy)
        self.assertTrue(os.path.exists(r.final_destination))

    def test_content_mode_operation_structure(self):
        src = self._make_file("doc", "txt")
        mock_data = [{
            "file_path": src,
            "foldername": "documents",
            "filename": "notes",
        }]
        renamed = set()
        processed = set()
        operations = compute_operations(mock_data, self.output_dir, renamed, processed)

        self.assertEqual(len(operations), 1)
        op = operations[0]
        self.assertIn("source", op)
        self.assertIn("destination", op)
        self.assertIn("folder_name", op)
        self.assertIn("new_file_name", op)
        self.assertNotIn("link_type", op)

        results = execute_operations(operations, dry_run=False, silent=True)
        self.assertEqual(len(results), 1)
        r = results[0]
        self.assertTrue(r.success)
        self.assertIsInstance(r.strategy, Strategy)
        self.assertTrue(os.path.exists(r.final_destination))

    def test_all_three_modes_fallback_on_cross_device(self):
        src_date = self._make_file("date_file", "txt")
        src_type = self._make_file("type_file", "jpg")
        src_content = self._make_file("content_file", "txt")

        def failing_link(*args, **kwargs):
            raise OSError(errno.EXDEV, "Cross-device link")

        with patch("os.link", side_effect=failing_link):
            ops_date = process_files_by_date([src_date], self.output_dir)
            results_date = execute_operations(ops_date, dry_run=False, silent=True)

            ops_type = process_files_by_type([src_type], self.output_dir)
            results_type = execute_operations(ops_type, dry_run=False, silent=True)

            mock_data = [{
                "file_path": src_content,
                "foldername": "docs",
                "filename": "content",
            }]
            ops_content = compute_operations(mock_data, self.output_dir, set(), set())
            results_content = execute_operations(ops_content, dry_run=False, silent=True)

        for name, results in [("date", results_date), ("type", results_type), ("content", results_content)]:
            r = results[0]
            self.assertTrue(r.success, f"{name} mode should succeed")
            self.assertEqual(r.strategy, Strategy.COPY, f"{name} mode should fallback to copy")
            self.assertEqual(len(r.attempts), 1, f"{name} mode should have 1 failed attempt")
            self.assertEqual(r.attempts[0][1], "cross-device", f"{name} mode reason should be cross-device")
            self.assertTrue(os.path.exists(r.final_destination), f"{name} mode final destination should exist")


class TestResultModelContract(unittest.TestCase):
    def test_file_operation_result_fields(self):
        r = FileOperationResult(
            source="/src/file.txt",
            original_destination="/dest/file.txt",
            final_destination="/dest/file_1.txt",
            strategy=Strategy.COPY,
            success=True,
            error_message=None,
            attempts=[("hardlink", "cross-device")],
        )
        self.assertEqual(r.source, "/src/file.txt")
        self.assertEqual(r.original_destination, "/dest/file.txt")
        self.assertEqual(r.final_destination, "/dest/file_1.txt")
        self.assertEqual(r.strategy, Strategy.COPY)
        self.assertTrue(r.success)
        self.assertEqual(r.attempts, [("hardlink", "cross-device")])

    def test_strategy_enum_values(self):
        self.assertEqual(Strategy.HARDLINK.value, "hardlink")
        self.assertEqual(Strategy.COPY.value, "copy")
        self.assertEqual(Strategy.SKIPPED.value, "skipped")


class TestBuildSummaryLogContent(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.input_dir = os.path.join(self.temp_dir, "input")
        self.output_dir = os.path.join(self.temp_dir, "output")
        os.makedirs(self.input_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _make_file(self, name, ext=None):
        if ext:
            name = f"{name}.{ext}"
        path = os.path.join(self.input_dir, name)
        with open(path, "w") as f:
            f.write("content")
        return path

    def test_build_summary_hardlink_success_contains_strategy_and_path(self):
        src = self._make_file("photo", "jpg")
        ops = process_files_by_type([src], self.output_dir)
        results = execute_operations(ops, dry_run=False, silent=True)
        summary = build_summary(results, "type")

        r = results[0]
        self.assertIn("[OK]", summary)
        self.assertIn("hardlink", summary)
        self.assertIn(r.final_destination, summary)
        self.assertIn("Type Mode", summary)
        self.assertIn("photo.jpg", summary)

    def test_build_summary_copy_fallback_contains_strategy_and_path(self):
        src = self._make_file("report", "txt")
        ops = process_files_by_date([src], self.output_dir)

        def failing_link(*args, **kwargs):
            raise OSError(errno.EXDEV, "Cross-device link")

        with patch("os.link", side_effect=failing_link):
            results = execute_operations(ops, dry_run=False, silent=True)

        summary = build_summary(results, "date")

        r = results[0]
        self.assertIn("[OK]", summary)
        self.assertIn("copy", summary)
        self.assertIn(r.final_destination, summary)
        self.assertIn("Date Mode", summary)

    def test_build_summary_permission_fallback_contains_strategy_and_path(self):
        src = self._make_file("memo", "txt")
        mock_data = [{
            "file_path": src,
            "foldername": "notes",
            "filename": "memo",
        }]
        ops = compute_operations(mock_data, self.output_dir, set(), set())

        def failing_link(*args, **kwargs):
            raise OSError(errno.EPERM, "Operation not permitted")

        with patch("os.link", side_effect=failing_link):
            results = execute_operations(ops, dry_run=False, silent=True)

        summary = build_summary(results, "content")

        r = results[0]
        self.assertIn("[OK]", summary)
        self.assertIn("copy", summary)
        self.assertIn(r.final_destination, summary)
        self.assertIn("Content Mode", summary)

    def test_build_summary_skip_contains_error_message(self):
        src = self._make_file("secret", "dat")
        ops = [{
            "source": src,
            "destination": os.path.join(self.output_dir, "secret.dat"),
        }]

        def fail_all(*args, **kwargs):
            raise OSError(errno.EIO, "Disk error")

        with patch("os.link", side_effect=fail_all), \
             patch("shutil.copy2", side_effect=fail_all):
            results = execute_operations(ops, dry_run=False, silent=True)

        summary = build_summary(results, "type")

        self.assertIn("[SKIP]", summary)
        self.assertIn("secret.dat", summary)
        self.assertIn("Disk error", summary)

    def test_build_summary_conflict_shows_final_not_original_destination(self):
        src = self._make_file("photo", "jpg")
        existing_dest = os.path.join(self.output_dir, "photo.jpg")
        with open(existing_dest, "w") as f:
            f.write("existing")

        ops = [{"source": src, "destination": existing_dest}]
        results = execute_operations(ops, dry_run=False, silent=True)
        summary = build_summary(results, "type")

        r = results[0]
        self.assertNotEqual(r.final_destination, r.original_destination)
        self.assertIn(r.final_destination, summary)
        self.assertIn("photo_1.jpg", summary)

    def test_all_three_modes_summary_end_to_end(self):
        src_date = self._make_file("jan_report", "txt")
        src_type = self._make_file("landscape", "jpg")
        src_content = self._make_file("essay", "txt")

        def failing_link(*args, **kwargs):
            raise OSError(errno.EXDEV, "Cross-device link")

        with patch("os.link", side_effect=failing_link):
            ops_date = process_files_by_date([src_date], self.output_dir)
            results_date = execute_operations(ops_date, dry_run=False, silent=True)
            summary_date = build_summary(results_date, "date")

            ops_type = process_files_by_type([src_type], self.output_dir)
            results_type = execute_operations(ops_type, dry_run=False, silent=True)
            summary_type = build_summary(results_type, "type")

            mock_data = [{
                "file_path": src_content,
                "foldername": "essays",
                "filename": "essay",
            }]
            ops_content = compute_operations(mock_data, self.output_dir, set(), set())
            results_content = execute_operations(ops_content, dry_run=False, silent=True)
            summary_content = build_summary(results_content, "content")

        for mode, summary, results in [
            ("date", summary_date, results_date),
            ("type", summary_type, results_type),
            ("content", summary_content, results_content),
        ]:
            r = results[0]
            self.assertIn("[OK]", summary, f"{mode}: summary should contain [OK]")
            self.assertIn("copy", summary, f"{mode}: summary should show copy strategy")
            self.assertIn(r.final_destination, summary, f"{mode}: summary must contain final_destination")

    def test_write_summary_to_log_writes_to_file(self):
        log_path = os.path.join(self.temp_dir, "test_log.txt")
        summary_text = "=== Test ===\n[OK] hardlink: file.txt -> /out/file.txt"

        write_summary_to_log(summary_text, log_file=log_path)

        with open(log_path, "r") as f:
            content = f.read()
        self.assertIn("=== Test ===", content)
        self.assertIn("[OK] hardlink", content)
        self.assertIn("/out/file.txt", content)

    def test_write_summary_to_log_appends(self):
        log_path = os.path.join(self.temp_dir, "test_log.txt")
        with open(log_path, "w") as f:
            f.write("previous line\n")

        write_summary_to_log("new summary", log_file=log_path)

        with open(log_path, "r") as f:
            content = f.read()
        self.assertIn("previous line", content)
        self.assertIn("new summary", content)

    def test_full_pipeline_date_mode_log_file_contains_strategy_and_final_path(self):
        log_path = os.path.join(self.temp_dir, "pipeline.log")
        src = self._make_file("invoice", "pdf")

        ops = process_files_by_date([src], self.output_dir)

        def failing_link(*args, **kwargs):
            raise OSError(errno.EXDEV, "Cross-device link")

        with patch("os.link", side_effect=failing_link):
            results = execute_operations(ops, dry_run=False, silent=True, log_file=log_path)

        summary = build_summary(results, "date")
        write_summary_to_log(summary, log_file=log_path)

        with open(log_path, "r") as f:
            log_content = f.read()

        r = results[0]
        self.assertIn("copy", log_content)
        self.assertIn(r.final_destination, log_content)
        self.assertIn("Date Mode", log_content)
        self.assertIn("[OK]", log_content)

    def test_full_pipeline_type_mode_log_file_with_conflict(self):
        log_path = os.path.join(self.temp_dir, "pipeline.log")
        src = self._make_file("image", "png")
        conflict_dir = os.path.join(self.output_dir, "image_files")
        os.makedirs(conflict_dir, exist_ok=True)
        existing = os.path.join(conflict_dir, "image.png")
        with open(existing, "w") as f:
            f.write("old")

        ops = process_files_by_type([src], self.output_dir)
        results = execute_operations(ops, dry_run=False, silent=True, log_file=log_path)
        summary = build_summary(results, "type")
        write_summary_to_log(summary, log_file=log_path)

        with open(log_path, "r") as f:
            log_content = f.read()

        r = results[0]
        self.assertIn(r.final_destination, log_content)
        self.assertIn("image_1.png", log_content)
        self.assertIn("Type Mode", log_content)

    def test_full_pipeline_content_mode_log_file_permission_failure(self):
        log_path = os.path.join(self.temp_dir, "pipeline.log")
        src = self._make_file("readme", "md")
        mock_data = [{
            "file_path": src,
            "foldername": "docs",
            "filename": "readme",
        }]
        ops = compute_operations(mock_data, self.output_dir, set(), set())

        def failing_link(*args, **kwargs):
            raise OSError(errno.EPERM, "Operation not permitted")

        with patch("os.link", side_effect=failing_link):
            results = execute_operations(ops, dry_run=False, silent=True, log_file=log_path)

        summary = build_summary(results, "content")
        write_summary_to_log(summary, log_file=log_path)

        with open(log_path, "r") as f:
            log_content = f.read()

        r = results[0]
        self.assertIn("copy", log_content)
        self.assertIn(r.final_destination, log_content)
        self.assertIn("Content Mode", log_content)
        self.assertIn("[OK]", log_content)


if __name__ == "__main__":
    unittest.main(verbosity=2)
