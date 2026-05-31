import os
import sys
import tempfile
import shutil
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def tmpdir():
    """Create a temporary directory and clean it up after the test."""
    path = tempfile.mkdtemp(prefix='lfo_test_')
    yield path
    shutil.rmtree(path, ignore_errors=True)


@pytest.fixture
def sample_test_files(tmpdir):
    """Create a set of sample test files in the temporary directory."""
    input_dir = os.path.join(tmpdir, 'input')
    os.makedirs(input_dir)

    files = {
        'document.txt': 'This is a test document about machine learning and AI.',
        'data.csv': 'name,age,score\nAlice,30,95\nBob,25,87',
        'notes.md': '# Project Notes\n\n## Alpha Release\n\nDiscussed timeline and milestones.',
        'report.pdf': b'%PDF-1.4 fake pdf content',
        'image.png': b'\x89PNG\r\n\x1a\nfake png content',
    }

    for fname, content in files.items():
        fpath = os.path.join(input_dir, fname)
        mode = 'wb' if isinstance(content, bytes) else 'w'
        with open(fpath, mode) as f:
            f.write(content)

    return input_dir, files


@pytest.fixture
def output_manager_silent(tmpdir):
    """Create a silent OutputManager with a log file."""
    from output_filter import OutputManager
    log_file = os.path.join(tmpdir, 'test_log.txt')
    return OutputManager(silent=True, log_file=log_file)


@pytest.fixture
def output_manager_verbose():
    """Create a non-silent OutputManager."""
    from output_filter import OutputManager
    return OutputManager(silent=False, log_file=None)
