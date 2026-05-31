import os
import pytest
from data_processing_common import sanitize_filename, compute_operations
from file_utils import separate_files_by_type


class TestSanitizeFilename:
    """Regression tests for filename sanitization."""

    def test_sanitize_basic(self):
        assert sanitize_filename("Hello World") == "hello_world"

    def test_sanitize_removes_stopwords(self):
        result = sanitize_filename("this is a test of the system")
        assert "this" not in result
        assert "the" not in result

    def test_sanitize_limits_words(self):
        result = sanitize_filename("one two three four five six seven")
        words = result.split('_')
        assert len(words) <= 5

    def test_sanitize_removes_punctuation(self):
        assert sanitize_filename("Hello, World!") == "hello_world"

    def test_sanitize_removes_extension(self):
        result = sanitize_filename("document.pdf")
        assert "pdf" not in result
        result2 = sanitize_filename("image.png")
        assert "png" not in result2

    def test_sanitize_empty_becomes_untitled(self):
        assert sanitize_filename("") == "untitled"
        assert sanitize_filename("!!!") == "untitled"


class TestFileSeparation:
    """Regression tests for file type separation."""

    @pytest.fixture
    def all_file_types(self, tmpdir):
        files = [
            'photo.jpg', 'image.png', 'pic.gif', 'img.bmp', 'img.tiff',
            'doc.txt', 'notes.md', 'paper.pdf', 'report.docx', 'sheet.xlsx',
            'data.csv', 'slides.pptx',
        ]
        paths = [os.path.join(tmpdir, f) for f in files]
        for p in paths:
            with open(p, 'w') as f:
                f.write('content')
        return paths

    def test_image_extensions_detected(self, all_file_types):
        image_files, text_files = separate_files_by_type(all_file_types)

        image_names = [os.path.basename(f) for f in image_files]
        assert 'photo.jpg' in image_names
        assert 'image.png' in image_names
        assert 'pic.gif' in image_names
        assert 'img.bmp' in image_names
        assert 'img.tiff' in image_names

    def test_text_extensions_detected(self, all_file_types):
        image_files, text_files = separate_files_by_type(all_file_types)

        text_names = [os.path.basename(f) for f in text_files]
        assert 'doc.txt' in text_names
        assert 'notes.md' in text_names
        assert 'paper.pdf' in text_names
        assert 'report.docx' in text_names
        assert 'sheet.xlsx' in text_names
        assert 'data.csv' in text_names
        assert 'slides.pptx' in text_names

    def test_counts_correct(self, all_file_types):
        image_files, text_files = separate_files_by_type(all_file_types)
        assert len(image_files) == 5
        assert len(text_files) == 7


class TestTypeSortingCategories:
    """Regression tests for type sorting folder categories."""

    def test_plain_text_folder(self, tmpdir, output_manager_silent):
        txt_file = os.path.join(tmpdir, 'test.txt')
        md_file = os.path.join(tmpdir, 'test.md')
        output_dir = os.path.join(tmpdir, 'output')

        with open(txt_file, 'w') as f:
            f.write('text content')
        with open(md_file, 'w') as f:
            f.write('md content')

        from data_processing_common import process_files_by_type, execute_operations

        operations = process_files_by_type(
            [txt_file, md_file], output_dir, dry_run=False, output_mgr=output_manager_silent
        )
        execute_operations(operations, dry_run=False, output_mgr=output_manager_silent)

        plain_text_dir = os.path.join(output_dir, 'text_files', 'plain_text_files')
        assert os.path.exists(plain_text_dir)
        assert 'test.txt' in os.listdir(plain_text_dir)
        assert 'test.md' in os.listdir(plain_text_dir)

    def test_pdf_folder(self, tmpdir, output_manager_silent):
        pdf_file = os.path.join(tmpdir, 'test.pdf')
        output_dir = os.path.join(tmpdir, 'output')

        with open(pdf_file, 'wb') as f:
            f.write(b'%PDF-1.4 fake')

        from data_processing_common import process_files_by_type, execute_operations

        operations = process_files_by_type(
            [pdf_file], output_dir, dry_run=False, output_mgr=output_manager_silent
        )
        execute_operations(operations, dry_run=False, output_mgr=output_manager_silent)

        pdf_dir = os.path.join(output_dir, 'text_files', 'pdf_files')
        assert os.path.exists(pdf_dir)
        assert 'test.pdf' in os.listdir(pdf_dir)

    def test_xls_folder(self, tmpdir, output_manager_silent):
        xls_file = os.path.join(tmpdir, 'test.xlsx')
        output_dir = os.path.join(tmpdir, 'output')

        with open(xls_file, 'w') as f:
            f.write('fake excel')

        from data_processing_common import process_files_by_type, execute_operations

        operations = process_files_by_type(
            [xls_file], output_dir, dry_run=False, output_mgr=output_manager_silent
        )
        execute_operations(operations, dry_run=False, output_mgr=output_manager_silent)

        xls_dir = os.path.join(output_dir, 'text_files', 'xls_files')
        assert os.path.exists(xls_dir)
        assert 'test.xlsx' in os.listdir(xls_dir)

    def test_doc_folder(self, tmpdir, output_manager_silent):
        doc_file = os.path.join(tmpdir, 'test.docx')
        output_dir = os.path.join(tmpdir, 'output')

        with open(doc_file, 'w') as f:
            f.write('fake docx')

        from data_processing_common import process_files_by_type, execute_operations

        operations = process_files_by_type(
            [doc_file], output_dir, dry_run=False, output_mgr=output_manager_silent
        )
        execute_operations(operations, dry_run=False, output_mgr=output_manager_silent)

        doc_dir = os.path.join(output_dir, 'text_files', 'doc_files')
        assert os.path.exists(doc_dir)
        assert 'test.docx' in os.listdir(doc_dir)

    def test_images_go_to_image_files_folder(self, tmpdir, output_manager_silent):
        img_file = os.path.join(tmpdir, 'test.png')
        output_dir = os.path.join(tmpdir, 'output')

        with open(img_file, 'wb') as f:
            f.write(b'\x89PNG\r\n\x1a\n')

        from data_processing_common import process_files_by_type, execute_operations

        operations = process_files_by_type(
            [img_file], output_dir, dry_run=False, output_mgr=output_manager_silent
        )
        execute_operations(operations, dry_run=False, output_mgr=output_manager_silent)

        images_dir = os.path.join(output_dir, 'image_files')
        assert os.path.exists(images_dir)
        assert 'test.png' in os.listdir(images_dir)


class TestComputeOperations:
    """Regression tests for compute_operations."""

    def test_compute_operations_basic(self, tmpdir):
        data_list = [
            {'file_path': '/fake/file1.txt', 'foldername': 'docs', 'filename': 'doc1'},
            {'file_path': '/fake/file2.txt', 'foldername': 'notes', 'filename': 'note1'},
        ]
        new_path = os.path.join(tmpdir, 'output')
        renamed_files = set()
        processed_files = set()

        ops = compute_operations(data_list, new_path, renamed_files, processed_files)

        assert len(ops) == 2
        assert ops[0]['folder_name'] == 'docs'
        assert ops[0]['new_file_name'] == 'doc1.txt'
        assert ops[1]['folder_name'] == 'notes'
        assert ops[1]['new_file_name'] == 'note1.txt'

    def test_compute_operations_handles_duplicates(self, tmpdir):
        data_list = [
            {'file_path': '/fake/file1.txt', 'foldername': 'docs', 'filename': 'same'},
            {'file_path': '/fake/file2.txt', 'foldername': 'docs', 'filename': 'same'},
        ]
        new_path = os.path.join(tmpdir, 'output')
        renamed_files = set()
        processed_files = set()

        ops = compute_operations(data_list, new_path, renamed_files, processed_files)

        assert len(ops) == 2
        filenames = [op['new_file_name'] for op in ops]
        assert 'same.txt' in filenames
        assert 'same_1.txt' in filenames

    def test_compute_operations_skips_already_processed(self, tmpdir):
        data_list = [
            {'file_path': '/fake/file1.txt', 'foldername': 'docs', 'filename': 'doc1'},
            {'file_path': '/fake/file2.txt', 'foldername': 'notes', 'filename': 'note1'},
        ]
        new_path = os.path.join(tmpdir, 'output')
        renamed_files = set()
        processed_files = {'/fake/file1.txt'}

        ops = compute_operations(data_list, new_path, renamed_files, processed_files)

        assert len(ops) == 1
        assert ops[0]['source'] == '/fake/file2.txt'


class TestFileUtils:
    """Regression tests for file_utils functions."""

    def test_collect_file_paths_single_file(self, tmpdir):
        from file_utils import collect_file_paths

        test_file = os.path.join(tmpdir, 'test.txt')
        with open(test_file, 'w') as f:
            f.write('content')

        paths = collect_file_paths(test_file)
        assert len(paths) == 1
        assert test_file in paths

    def test_collect_file_paths_directory(self, tmpdir):
        from file_utils import collect_file_paths

        os.makedirs(os.path.join(tmpdir, 'sub'))
        files = ['a.txt', 'b.txt', 'sub/c.txt', 'sub/d.txt']
        for f in files:
            fpath = os.path.join(tmpdir, f)
            with open(fpath, 'w') as fobj:
                fobj.write('content')

        paths = collect_file_paths(tmpdir)
        assert len(paths) == 4

    def test_collect_file_paths_skips_hidden(self, tmpdir):
        from file_utils import collect_file_paths

        files = ['visible.txt', '.hidden.txt']
        for f in files:
            fpath = os.path.join(tmpdir, f)
            with open(fpath, 'w') as fobj:
                fobj.write('content')

        paths = collect_file_paths(tmpdir)
        basenames = [os.path.basename(p) for p in paths]
        assert 'visible.txt' in basenames
        assert '.hidden.txt' not in basenames
