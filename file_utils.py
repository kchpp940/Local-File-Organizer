import os
import re
import shutil
from PIL import Image
import pytesseract
import fitz  # PyMuPDF
import docx
import pandas as pd  # Import pandas to read Excel and CSV files
from pptx import Presentation  # Import Presentation for PPT files

def read_text_file(file_path):
    """Read text content from a text file."""
    max_chars = 3000  # Limit processing time
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as file:
            text = file.read(max_chars)
        return text
    except Exception as e:
        print(f"Error reading text file {file_path}: {e}")
        return None

def read_docx_file(file_path):
    """Read text content from a .docx or .doc file."""
    try:
        doc = docx.Document(file_path)
        full_text = [para.text for para in doc.paragraphs]
        return '\n'.join(full_text)
    except Exception as e:
        print(f"Error reading DOCX file {file_path}: {e}")
        return None

def read_pdf_file(file_path):
    """Read text content from a PDF file."""
    try:
        doc = fitz.open(file_path)
        # Read only the first few pages to speed up processing
        num_pages_to_read = 3  # Adjust as needed
        full_text = []
        for page_num in range(min(num_pages_to_read, len(doc))):
            page = doc.load_page(page_num)
            full_text.append(page.get_text())
        pdf_content = '\n'.join(full_text)
        return pdf_content
    except Exception as e:
        print(f"Error reading PDF file {file_path}: {e}")
        return None

def read_spreadsheet_file(file_path):
    """Read text content from an Excel or CSV file."""
    try:
        if file_path.lower().endswith('.csv'):
            df = pd.read_csv(file_path)
        else:
            df = pd.read_excel(file_path)
        text = df.to_string()
        return text
    except Exception as e:
        print(f"Error reading spreadsheet file {file_path}: {e}")
        return None

def read_ppt_file(file_path):
    """Read text content from a PowerPoint file."""
    try:
        prs = Presentation(file_path)
        full_text = []
        for slide in prs.slides:
            for shape in slide.shapes:
                if hasattr(shape, "text"):
                    full_text.append(shape.text)
        return '\n'.join(full_text)
    except Exception as e:
        print(f"Error reading PowerPoint file {file_path}: {e}")
        return None

FILE_CATEGORIES = {
    'images': {
        'display_name': 'Images',
        'extensions': ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tiff'),
        'subfolder': None,
    },
    'plain_text': {
        'display_name': 'Plain Text',
        'extensions': ('.txt', '.md'),
        'subfolder': 'plain_text_files',
        'reader': read_text_file,
    },
    'documents': {
        'display_name': 'Documents',
        'extensions': ('.docx', '.doc'),
        'subfolder': 'doc_files',
        'reader': read_docx_file,
    },
    'pdfs': {
        'display_name': 'PDFs',
        'extensions': ('.pdf',),
        'subfolder': 'pdf_files',
        'reader': read_pdf_file,
    },
    'spreadsheets': {
        'display_name': 'Spreadsheets',
        'extensions': ('.xls', '.xlsx', '.csv'),
        'subfolder': 'xls_files',
        'reader': read_spreadsheet_file,
    },
    'presentations': {
        'display_name': 'Presentations',
        'extensions': ('.ppt', '.pptx'),
        'subfolder': 'ppt_files',
        'reader': read_ppt_file,
    },
}

def get_image_extensions():
    """Get all image file extensions."""
    return FILE_CATEGORIES['images']['extensions']

def get_text_extensions():
    """Get all text-based file extensions (all categories with readers)."""
    extensions = []
    for cat_name, cat_data in FILE_CATEGORIES.items():
        if 'reader' in cat_data:
            extensions.extend(cat_data['extensions'])
    return tuple(extensions)

def get_all_supported_extensions():
    """Get all supported file extensions."""
    extensions = []
    for cat_data in FILE_CATEGORIES.values():
        extensions.extend(cat_data['extensions'])
    return tuple(extensions)

def get_category_for_extension(ext):
    """Get the category name for a given extension."""
    ext = ext.lower()
    for cat_name, cat_data in FILE_CATEGORIES.items():
        if ext in cat_data['extensions']:
            return cat_name
    return None

def get_subfolder_for_extension(ext):
    """Get the subfolder name for a given extension."""
    ext = ext.lower()
    for cat_data in FILE_CATEGORIES.values():
        if ext in cat_data['extensions']:
            return cat_data.get('subfolder')
    return None

def get_reader_for_extension(ext):
    """Get the reader function for a given extension."""
    ext = ext.lower()
    for cat_data in FILE_CATEGORIES.values():
        if ext in cat_data['extensions']:
            return cat_data.get('reader')
    return None

def read_file_data(file_path):
    """Read content from a file based on its extension."""
    ext = os.path.splitext(file_path.lower())[1]
    reader = get_reader_for_extension(ext)
    if reader:
        return reader(file_path)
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
    image_extensions = get_image_extensions()
    text_extensions = get_text_extensions()
    image_files = [fp for fp in file_paths if os.path.splitext(fp.lower())[1] in image_extensions]
    text_files = [fp for fp in file_paths if os.path.splitext(fp.lower())[1] in text_extensions]

    return image_files, text_files

# TODO:ebook: '.mobi', '.azw', '.azw3', '.epub',
