"""Tests for file type mapping and categorization logic."""
import os
import sys

import pytest

from file_utils import (
    FILE_CATEGORIES,
    get_image_extensions,
    get_text_extensions,
    get_all_supported_extensions,
    get_category_for_extension,
    get_subfolder_for_extension,
    get_reader_for_extension,
    separate_files_by_type,
)

from data_processing_common import (
    process_files_by_type,
    sanitize_filename,
)


class TestFileCategoriesStructure:
    """Test FILE_CATEGORIES dictionary structure."""

    def test_required_categories_exist(self):
        required_categories = ['images', 'plain_text', 'documents', 'pdfs', 'spreadsheets', 'presentations']
        for cat in required_categories:
            assert cat in FILE_CATEGORIES, f"Missing required category: {cat}"

    def test_category_fields(self):
        for cat_name, cat_data in FILE_CATEGORIES.items():
            assert 'display_name' in cat_data, f"{cat_name} missing 'display_name'"
            assert 'extensions' in cat_data, f"{cat_name} missing 'extensions'"
            assert isinstance(cat_data['extensions'], tuple), f"{cat_name} 'extensions' should be tuple"

    def test_no_duplicate_extensions(self):
        all_exts = []
        for cat_data in FILE_CATEGORIES.values():
            all_exts.extend(cat_data['extensions'])
        assert len(all_exts) == len(set(all_exts)), "Duplicate extensions found across categories"


class TestExtensionListFunctions:
    """Test extension list helper functions."""

    @pytest.mark.parametrize("ext", ['.csv', '.ppt', '.pptx'])
    def test_critical_exts_in_text_extensions(self, ext):
        text_exts = get_text_extensions()
        assert ext in text_exts, f"{ext} should be in text_extensions"

    @pytest.mark.parametrize("ext", ['.csv', '.ppt', '.pptx'])
    def test_critical_exts_in_all_extensions(self, ext):
        all_exts = get_all_supported_extensions()
        assert ext in all_exts, f"{ext} should be in all_supported_extensions"

    def test_image_extensions(self):
        img_exts = get_image_extensions()
        assert '.png' in img_exts
        assert '.tiff' in img_exts
        assert '.csv' not in img_exts

    def test_text_extensions_exclude_images(self):
        text_exts = get_text_extensions()
        img_exts = get_image_extensions()
        for ext in img_exts:
            assert ext not in text_exts, f"Image extension {ext} should not be in text_extensions"


class TestExtensionLookupFunctions:
    """Test category and subfolder lookup by extension."""

    @pytest.mark.parametrize("ext, expected", [
        ('.csv', 'spreadsheets'),
        ('.ppt', 'presentations'),
        ('.pptx', 'presentations'),
        ('.xls', 'spreadsheets'),
        ('.xlsx', 'spreadsheets'),
        ('.doc', 'documents'),
        ('.docx', 'documents'),
        ('.pdf', 'pdfs'),
        ('.txt', 'plain_text'),
        ('.md', 'plain_text'),
        ('.png', 'images'),
        ('.jpg', 'images'),
        ('.tiff', 'images'),
    ])
    def test_get_category_for_extension(self, ext, expected):
        assert get_category_for_extension(ext) == expected

    @pytest.mark.parametrize("ext, expected", [
        ('.csv', 'xls_files'),
        ('.ppt', 'ppt_files'),
        ('.pptx', 'ppt_files'),
        ('.xls', 'xls_files'),
        ('.xlsx', 'xls_files'),
        ('.doc', 'doc_files'),
        ('.docx', 'doc_files'),
        ('.pdf', 'pdf_files'),
        ('.txt', 'plain_text_files'),
        ('.md', 'plain_text_files'),
        ('.png', None),
    ])
    def test_get_subfolder_for_extension(self, ext, expected):
        assert get_subfolder_for_extension(ext) == expected

    @pytest.mark.parametrize("ext, has_reader", [
        ('.csv', True),
        ('.ppt', True),
        ('.pptx', True),
        ('.xls', True),
        ('.xlsx', True),
        ('.doc', True),
        ('.docx', True),
        ('.pdf', True),
        ('.txt', True),
        ('.md', True),
        ('.png', False),
        ('.unknown', False),
    ])
    def test_get_reader_for_extension(self, ext, has_reader):
        reader = get_reader_for_extension(ext)
        assert (reader is not None) == has_reader


class TestSeparateFilesByType:
    """Test file separation into image and text files."""

    def test_critical_exts_in_text_files(self):
        test_files = [
            '/path/to/data.csv',
            '/path/to/presentation.ppt',
            '/path/to/slides.pptx',
        ]
        image_files, text_files = separate_files_by_type(test_files)
        for f in test_files:
            assert f in text_files, f"{os.path.basename(f)} should be in text_files"
            assert f not in image_files, f"{os.path.basename(f)} should not be in image_files"

    def test_image_files_separated(self):
        test_files = [
            '/path/to/photo.png',
            '/path/to/image.jpg',
            '/path/to/doc.pdf',
        ]
        image_files, text_files = separate_files_by_type(test_files)
        assert '/path/to/photo.png' in image_files
        assert '/path/to/image.jpg' in image_files
        assert '/path/to/doc.pdf' in text_files

    def test_unknown_extensions_excluded(self):
        test_files = [
            '/path/to/data.csv',
            '/path/to/unknown.xyz',
        ]
        image_files, text_files = separate_files_by_type(test_files)
        assert '/path/to/data.csv' in text_files
        assert '/path/to/unknown.xyz' not in text_files
        assert '/path/to/unknown.xyz' not in image_files


class TestProcessFilesByType:
    """Test file categorization for 'by type' organization."""

    @pytest.mark.parametrize("filename, expected_rel_path", [
        ('data.csv', 'text_files/xls_files/data.csv'),
        ('presentation.ppt', 'text_files/ppt_files/presentation.ppt'),
        ('slides.pptx', 'text_files/ppt_files/slides.pptx'),
        ('report.pdf', 'text_files/pdf_files/report.pdf'),
        ('document.docx', 'text_files/doc_files/document.docx'),
        ('spreadsheet.xlsx', 'text_files/xls_files/spreadsheet.xlsx'),
        ('notes.md', 'text_files/plain_text_files/notes.md'),
        ('image.png', 'image_files/image.png'),
        ('unknown.xyz', 'others/unknown.xyz'),
    ])
    def test_file_categorization_paths(self, filename, expected_rel_path):
        test_files = [f'/fake/path/{filename}']
        ops = process_files_by_type(test_files, '/output')
        assert len(ops) == 1
        actual_rel = os.path.relpath(ops[0]['destination'], '/output')
        assert actual_rel == expected_rel_path, f"{filename} -> {actual_rel}, expected {expected_rel_path}"


class TestSanitizeFilename:
    """Test filename sanitization uses unified extensions."""

    @pytest.mark.parametrize("ext", ['.csv', '.ppt', '.pptx', '.xls', '.xlsx', '.doc', '.docx', '.pdf', '.txt', '.md', '.png', '.jpg'])
    def test_extension_names_stripped_from_text(self, ext):
        """Test that extension names from FILE_CATEGORIES are stripped from filenames."""
        ext_name = ext.lstrip('.')
        input_name = f'my {ext_name} file here'
        result = sanitize_filename(input_name, max_words=10)
        assert ext_name not in result, f"'{ext_name}' should be stripped from '{input_name}'"

    @pytest.mark.parametrize("filename", ['document.csv', 'slides.pptx', 'report.pdf', 'mountain.jpg'])
    def test_actual_extension_stripped(self, filename):
        """Test that actual file extensions are stripped first by splitext."""
        result = sanitize_filename(filename, max_words=10)
        expected_base = os.path.splitext(filename)[0]
        assert expected_base in result
