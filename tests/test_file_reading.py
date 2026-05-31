"""Tests for actual file reading functionality."""
import os
import csv
import tempfile

import pytest
import pandas as pd
from pptx import Presentation

from file_utils import read_file_data


class TestCsvReading:
    """Test .csv file reading."""

    def test_read_csv_basic(self):
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.csv', delete=False, newline=''
        ) as f:
            writer = csv.writer(f)
            writer.writerow(['name', 'age', 'city'])
            writer.writerow(['Alice', '30', 'New York'])
            writer.writerow(['Bob', '25', 'San Francisco'])
            csv_path = f.name

        try:
            content = read_file_data(csv_path)
            assert content is not None, "read_file_data should not return None for .csv"
            assert 'Alice' in content
            assert 'Bob' in content
            assert 'New York' in content
            assert 'San Francisco' in content
        finally:
            os.unlink(csv_path)


class TestPptxReading:
    """Test .pptx file reading."""

    def test_read_pptx_basic(self):
        with tempfile.NamedTemporaryFile(suffix='.pptx', delete=False) as f:
            pptx_path = f.name

        try:
            prs = Presentation()
            slide = prs.slides.add_slide(prs.slide_layouts[1])
            slide.shapes.title.text = "Test Presentation"
            slide.placeholders[1].text = "This is a test PowerPoint file."
            slide2 = prs.slides.add_slide(prs.slide_layouts[1])
            slide2.shapes.title.text = "Second Slide"
            slide2.placeholders[1].text = "Content for the second slide goes here."
            prs.save(pptx_path)

            content = read_file_data(pptx_path)
            assert content is not None, "read_file_data should not return None for .pptx"
            assert 'Test Presentation' in content
            assert 'Second Slide' in content
            assert 'test PowerPoint' in content
        finally:
            os.unlink(pptx_path)


class TestXlsxReading:
    """Test .xlsx file reading."""

    def test_read_xlsx_basic(self):
        with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as f:
            xlsx_path = f.name

        try:
            df = pd.DataFrame({
                'Product': ['Widget A', 'Widget B', 'Widget C'],
                'Price': [9.99, 19.99, 29.99],
                'Stock': [100, 50, 25]
            })
            df.to_excel(xlsx_path, index=False, engine='openpyxl')

            content = read_file_data(xlsx_path)
            assert content is not None, "read_file_data should not return None for .xlsx"
            assert 'Widget A' in content
            assert 'Widget B' in content
            assert 'Price' in content
        finally:
            os.unlink(xlsx_path)


class TestTxtReading:
    """Test .txt file reading."""

    def test_read_txt_basic(self):
        with tempfile.NamedTemporaryFile(
            mode='w', suffix='.txt', delete=False, encoding='utf-8'
        ) as f:
            f.write("Hello World\n")
            f.write("This is a test text file.\n")
            f.write("It contains multiple lines.\n")
            txt_path = f.name

        try:
            content = read_file_data(txt_path)
            assert content is not None, "read_file_data should not return None for .txt"
            assert 'Hello World' in content
            assert 'test text file' in content
        finally:
            os.unlink(txt_path)


class TestUnsupportedFiles:
    """Test unsupported file types return None."""

    def test_unsupported_extension_returns_none(self):
        with tempfile.NamedTemporaryFile(suffix='.xyz', delete=False) as f:
            f.write(b"Some content")
            xyz_path = f.name

        try:
            content = read_file_data(xyz_path)
            assert content is None, "read_file_data should return None for unsupported .xyz"
        finally:
            os.unlink(xyz_path)
