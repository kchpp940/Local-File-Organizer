import os
import re
import shutil
from dependency_checker import deps

def read_text_file(file_path, silent=True):
    """Read text content from a text file."""
    max_chars = 3000
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as file:
            text = file.read(max_chars)
        return text
    except Exception as e:
        if not silent:
            print(f"Error reading text file {file_path}: {e}")
        return None


def read_docx_file(file_path, silent=True):
    """Read text content from a .docx or .doc file."""
    if not deps.python_docx_available:
        if not silent:
            print(f"python-docx is not installed. Cannot read {file_path}")
        return None
    try:
        import docx
        doc = docx.Document(file_path)
        full_text = [para.text for para in doc.paragraphs]
        return '\n'.join(full_text)
    except Exception as e:
        if not silent:
            print(f"Error reading DOCX file {file_path}: {e}")
        return None


def read_pdf_file(file_path, silent=True):
    """Read text content from a PDF file."""
    if not deps.pymupdf_available:
        if not silent:
            print(f"PyMuPDF is not installed. Cannot read {file_path}")
        return None
    try:
        import fitz
        doc = fitz.open(file_path)
        num_pages_to_read = 3
        full_text = []
        for page_num in range(min(num_pages_to_read, len(doc))):
            page = doc.load_page(page_num)
            full_text.append(page.get_text())
        pdf_content = '\n'.join(full_text)
        return pdf_content
    except Exception as e:
        if not silent:
            print(f"Error reading PDF file {file_path}: {e}")
        return None


def read_spreadsheet_file(file_path, silent=True):
    """Read text content from an Excel or CSV file."""
    if not deps.pandas_available:
        if not silent:
            print(f"pandas is not installed. Cannot read {file_path}")
        return None
    try:
        import pandas as pd
        if file_path.lower().endswith('.csv'):
            df = pd.read_csv(file_path)
        else:
            df = pd.read_excel(file_path)
        text = df.to_string()
        return text
    except Exception as e:
        if not silent:
            print(f"Error reading spreadsheet file {file_path}: {e}")
        return None


def read_ppt_file(file_path, silent=True):
    """Read text content from a PowerPoint file."""
    if not deps.python_pptx_available:
        if not silent:
            print(f"python-pptx is not installed. Cannot read {file_path}")
        return None
    try:
        from pptx import Presentation
        prs = Presentation(file_path)
        full_text = []
        for slide in prs.slides:
            for shape in slide.shapes:
                if hasattr(shape, "text"):
                    full_text.append(shape.text)
        return '\n'.join(full_text)
    except Exception as e:
        if not silent:
            print(f"Error reading PowerPoint file {file_path}: {e}")
        return None


def read_file_data(file_path, silent=True):
    """Read content from a file based on its extension."""
    ext = os.path.splitext(file_path.lower())[1]
    if ext in ['.txt', '.md']:
        return read_text_file(file_path, silent=silent)
    elif ext in ['.docx', '.doc']:
        return read_docx_file(file_path, silent=silent)
    elif ext == '.pdf':
        return read_pdf_file(file_path, silent=silent)
    elif ext in ['.xls', '.xlsx', '.csv']:
        return read_spreadsheet_file(file_path, silent=silent)
    elif ext in ['.ppt', '.pptx']:
        return read_ppt_file(file_path, silent=silent)
    else:
        return None

def display_directory_tree(path):
    """Display the directory tree in a format similar to the 'tree' command, including the full path."""
    def tree(dir_path, prefix=''):
        contents = sorted([c for c in os.listdir(dir_path) if not c.startswith('.')])
        pointers = ['├── '] * (len(contents) - 1) + ['└── '] if contents else []
        for pointer, name in zip(pointers, contents):
            full_path = os.path.join(dir_path, name)
            print(prefix + pointer + name)
            if os.path.isdir(full_path):
                extension = '│   ' if pointer == '├── ' else '    '
                tree(full_path, prefix + extension)
    if os.path.isdir(path):
        print(os.path.abspath(path))
        tree(path)
    else:
        print(os.path.abspath(path))

def collect_file_paths(base_path):
    """Collect all file paths from the base directory or single file, excluding hidden files."""
    if os.path.isfile(base_path):
        return [base_path]
    else:
        file_paths = []
        for root, _, files in os.walk(base_path):
            for file in files:
                if not file.startswith('.'):  # Exclude hidden files
                    file_paths.append(os.path.join(root, file))
        return file_paths

def separate_files_by_type(file_paths):
    """Separate files into images and text files based on their extensions."""
    image_extensions = ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tiff')
    text_extensions = ('.txt', '.docx', '.doc', '.pdf', '.md', '.xls', '.xlsx', '.ppt', '.pptx', '.csv')
    image_files = [fp for fp in file_paths if os.path.splitext(fp.lower())[1] in image_extensions]
    text_files = [fp for fp in file_paths if os.path.splitext(fp.lower())[1] in text_extensions]

    return image_files, text_files  # Return only two values

# TODO:ebook: '.mobi', '.azw', '.azw3', '.epub',
