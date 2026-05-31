import os
import re
import shutil
from PIL import Image
import pytesseract
import fitz
import docx
import pandas as pd
from pptx import Presentation
from output_filter import OutputManager


def _default_om():
    return OutputManager(silent=False, log_file=None)


def read_text_file(file_path, output_mgr=None):
    om = output_mgr if output_mgr is not None else _default_om()
    max_chars = 3000
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as file:
            text = file.read(max_chars)
        return text
    except Exception as e:
        om.error(f"Error reading text file {file_path}: {e}")
        return None


def read_docx_file(file_path, output_mgr=None):
    om = output_mgr if output_mgr is not None else _default_om()
    try:
        doc = docx.Document(file_path)
        full_text = [para.text for para in doc.paragraphs]
        return '\n'.join(full_text)
    except Exception as e:
        om.error(f"Error reading DOCX file {file_path}: {e}")
        return None


def read_pdf_file(file_path, output_mgr=None):
    om = output_mgr if output_mgr is not None else _default_om()
    try:
        doc = fitz.open(file_path)
        num_pages_to_read = 3
        full_text = []
        for page_num in range(min(num_pages_to_read, len(doc))):
            page = doc.load_page(page_num)
            full_text.append(page.get_text())
        pdf_content = '\n'.join(full_text)
        return pdf_content
    except Exception as e:
        om.error(f"Error reading PDF file {file_path}: {e}")
        return None


def read_spreadsheet_file(file_path, output_mgr=None):
    om = output_mgr if output_mgr is not None else _default_om()
    try:
        if file_path.lower().endswith('.csv'):
            df = pd.read_csv(file_path)
        else:
            df = pd.read_excel(file_path)
        text = df.to_string()
        return text
    except Exception as e:
        om.error(f"Error reading spreadsheet file {file_path}: {e}")
        return None


def read_ppt_file(file_path, output_mgr=None):
    om = output_mgr if output_mgr is not None else _default_om()
    try:
        prs = Presentation(file_path)
        full_text = []
        for slide in prs.slides:
            for shape in slide.shapes:
                if hasattr(shape, "text"):
                    full_text.append(shape.text)
        return '\n'.join(full_text)
    except Exception as e:
        om.error(f"Error reading PowerPoint file {file_path}: {e}")
        return None


def read_file_data(file_path, output_mgr=None):
    om = output_mgr if output_mgr is not None else _default_om()
    ext = os.path.splitext(file_path.lower())[1]
    if ext in ['.txt', '.md']:
        return read_text_file(file_path, output_mgr=om)
    elif ext in ['.docx', '.doc']:
        return read_docx_file(file_path, output_mgr=om)
    elif ext == '.pdf':
        return read_pdf_file(file_path, output_mgr=om)
    elif ext in ['.xls', '.xlsx', '.csv']:
        return read_spreadsheet_file(file_path, output_mgr=om)
    elif ext in ['.ppt', '.pptx']:
        return read_ppt_file(file_path, output_mgr=om)
    else:
        return None


def display_directory_tree(path, output_mgr=None):
    om = output_mgr if output_mgr is not None else _default_om()

    def tree(dir_path, prefix=''):
        contents = sorted([c for c in os.listdir(dir_path) if not c.startswith('.')])
        pointers = ['├── '] * (len(contents) - 1) + ['└── '] if contents else []
        for pointer, name in zip(pointers, contents):
            full_path = os.path.join(dir_path, name)
            om.log(prefix + pointer + name)
            if os.path.isdir(full_path):
                extension = '│   ' if pointer == '├── ' else '    '
                tree(full_path, prefix + extension)

    if os.path.isdir(path):
        om.log(os.path.abspath(path))
        tree(path)
    else:
        om.log(os.path.abspath(path))


def collect_file_paths(base_path):
    if os.path.isfile(base_path):
        return [base_path]
    else:
        file_paths = []
        for root, _, files in os.walk(base_path):
            for file in files:
                if not file.startswith('.'):
                    file_paths.append(os.path.join(root, file))
        return file_paths


def separate_files_by_type(file_paths):
    image_extensions = ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tiff')
    text_extensions = ('.txt', '.docx', '.doc', '.pdf', '.md', '.xls', '.xlsx', '.ppt', '.pptx', '.csv')
    image_files = [fp for fp in file_paths if os.path.splitext(fp.lower())[1] in image_extensions]
    text_files = [fp for fp in file_paths if os.path.splitext(fp.lower())[1] in text_extensions]

    return image_files, text_files
