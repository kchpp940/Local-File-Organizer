import os
import sys
import io
import pytest
from output_filter import OutputManager, SilentProgress


class TestOutputManagerIsolation:
    """Test that OutputManager instances are fully isolated (no shared global state)."""

    def test_multiple_instances_have_separate_logs(self, tmpdir):
        log_file1 = os.path.join(tmpdir, 'log1.txt')
        log_file2 = os.path.join(tmpdir, 'log2.txt')

        om1 = OutputManager(silent=True, log_file=log_file1)
        om2 = OutputManager(silent=True, log_file=log_file2)

        om1.log("Message for om1 only")
        om2.log("Message for om2 only")

        log1 = open(log_file1).read()
        log2 = open(log_file2).read()

        assert "Message for om1 only" in log1
        assert "Message for om2 only" in log2
        assert "Message for om1 only" not in log2
        assert "Message for om2 only" not in log1

    def test_file_utils_default_instance_is_safe(self, tmpdir):
        """Test that file_utils functions work safely without explicit output_mgr."""
        from file_utils import read_file_data

        test_file = os.path.join(tmpdir, 'test.txt')
        with open(test_file, 'w') as f:
            f.write("Hello world")

        nonexistent = os.path.join(tmpdir, 'nonexistent.txt')

        old_stdout = sys.stdout
        old_stderr = sys.stderr
        cap_stdout = io.StringIO()
        cap_stderr = io.StringIO()
        sys.stdout = cap_stdout
        sys.stderr = cap_stderr

        try:
            content = read_file_data(test_file)
            assert content == "Hello world"

            result = read_file_data(nonexistent)
            assert result is None
        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr

        stdout_output = cap_stdout.getvalue()
        stderr_output = cap_stderr.getvalue()

        assert "Error reading text file" not in stdout_output
        assert "Error reading text file" in stderr_output


class TestSilentProgress:
    """Test that SilentProgress produces no terminal output."""

    def test_silent_progress_no_stdout_stderr(self, tmpdir):
        log_file = os.path.join(tmpdir, 'progress_log.txt')

        old_stdout = sys.stdout
        old_stderr = sys.stderr
        cap_stdout = io.StringIO()
        cap_stderr = io.StringIO()
        sys.stdout = cap_stdout
        sys.stderr = cap_stderr

        try:
            om = OutputManager(silent=True, log_file=log_file)
            progress = om.create_progress(transient=False)
            assert isinstance(progress, SilentProgress)

            with progress as p:
                task = p.add_task("Processing files...", total=5)
                for i in range(5):
                    p.advance(task)
                    om.log(f"Processed file {i+1}")

            om.separator()
            om.log("Progress complete")
        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr

        stdout_output = cap_stdout.getvalue()
        stderr_output = cap_stderr.getvalue()
        log_content = open(log_file).read()

        assert stdout_output.strip() == ""
        assert stderr_output.strip() == ""
        assert "Processed file 1" in log_content
        assert "Progress complete" in log_content


class TestSeparateChannels:
    """Test that log/user_prompt/error are truly separate channels."""

    def test_channels_are_separated_in_silent_mode(self, tmpdir):
        log_file = os.path.join(tmpdir, 'channels_log.txt')

        old_stdout = sys.stdout
        old_stderr = sys.stderr
        cap_stdout = io.StringIO()
        cap_stderr = io.StringIO()
        sys.stdout = cap_stdout
        sys.stderr = cap_stderr

        try:
            om = OutputManager(silent=True, log_file=log_file)
            om.log("This is a regular log message")
            om.user_prompt("This is a user prompt")
            om.error("This is an error message")
        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr

        stdout_output = cap_stdout.getvalue()
        stderr_output = cap_stderr.getvalue()
        log_content = open(log_file).read()

        assert "This is a regular log message" not in stdout_output
        assert "This is an error message" not in stdout_output
        assert "This is a user prompt" in stdout_output

        assert "This is a regular log message" in log_content
        assert "This is an error message" in log_content

        assert "This is an error message" not in stderr_output

    def test_error_appears_on_stderr_in_verbose_mode(self):
        old_stdout = sys.stdout
        old_stderr = sys.stderr
        cap_stdout = io.StringIO()
        cap_stderr = io.StringIO()
        sys.stdout = cap_stdout
        sys.stderr = cap_stderr

        try:
            om = OutputManager(silent=False, log_file=None)
            om.error("This is an error message")
        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr

        stderr_output = cap_stderr.getvalue()
        assert "This is an error message" in stderr_output


class TestSuppressOutput:
    """Test that suppress_output captures both stdout and stderr."""

    def test_suppress_captures_both_stdout_and_stderr(self, tmpdir):
        log_file = os.path.join(tmpdir, 'suppress_log.txt')

        old_stdout = sys.stdout
        old_stderr = sys.stderr
        cap_stdout = io.StringIO()
        cap_stderr = io.StringIO()
        sys.stdout = cap_stdout
        sys.stderr = cap_stderr

        try:
            om = OutputManager(silent=True, log_file=log_file)

            with om.suppress_output():
                print("Raw stdout output (simulating model init)")
                print("Raw stderr output (simulating model init)", file=sys.stderr)
                sys.stdout.write("Direct stdout write\n")
                sys.stderr.write("Direct stderr write\n")

            om.log("Log message after suppress")
        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr

        stdout_output = cap_stdout.getvalue()
        stderr_output = cap_stderr.getvalue()
        log_content = open(log_file).read()

        assert stdout_output.strip() == ""
        assert stderr_output.strip() == ""

        assert "Raw stdout output" in log_content
        assert "Raw stderr output" in log_content
        assert "Direct stdout write" in log_content
        assert "Direct stderr write" in log_content
        assert "Log message after suppress" in log_content

    def test_suppress_noop_in_verbose_mode(self, capsys):
        """In verbose mode, suppress_output should do nothing."""
        om = OutputManager(silent=False, log_file=None)

        with om.suppress_output():
            print("This should still appear")

        captured = capsys.readouterr()
        assert "This should still appear" in captured.out
