import os
import re
import datetime
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from rich.progress import Progress, TextColumn, BarColumn, TimeElapsedColumn
from nltk.tokenize import word_tokenize
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer

_UNWANTED_WORDS_COMMON = set([
    'the', 'and', 'based', 'generated', 'this', 'is', 'filename', 'file', 'document', 'text', 'image',
    'picture', 'photo', 'folder', 'category', 'output', 'only', 'below', 'summary', 'key', 'details',
    'information', 'note', 'notes', 'main', 'ideas', 'concepts', 'in', 'on', 'of', 'with', 'by', 'for',
    'to', 'from', 'a', 'an', 'as', 'at', 'i', 'we', 'you', 'they', 'he', 'she', 'it', 'that', 'which',
    'are', 'were', 'was', 'be', 'have', 'has', 'had', 'do', 'does', 'did', 'but', 'if', 'or', 'because',
    'about', 'into', 'through', 'during', 'before', 'after', 'above', 'below', 'any', 'each', 'few',
    'more', 'most', 'other', 'some', 'such', 'no', 'nor', 'not', 'only', 'own', 'same', 'so', 'than',
    'too', 'very', 's', 't', 'can', 'will', 'just', 'don', 'should', 'now', 'new', 'depicts', 'show',
    'shows', 'display', 'illustrates', 'presents', 'features', 'provides', 'covers', 'includes',
    'discusses', 'demonstrates', 'describes', 'jpg', 'png', 'jpeg', 'gif', 'bmp', 'svg', 'pdf',
    'docx', 'txt', 'md', 'red', 'blue', 'green', 'color', 'colors', 'colored', 'graphic', 'graphics',
    'subject', 'important', 'description',
])

@dataclass(frozen=True)
class SemanticMetadata:
    file_path: str
    file_type: str
    description: str
    summary: Optional[str] = None

@dataclass(frozen=True)
class NamingCandidates:
    name_candidate: str
    category_candidate: str

@dataclass(frozen=True)
class ResolvedPath:
    source: str
    file_type: str
    folder_name: str
    filename_stem: str
    destination_dir: str
    destination_path: str

@dataclass(frozen=True)
class FileOperation:
    source: str
    destination: str
    link_type: str
    folder_name: str
    new_file_name: str

def clean_ai_output(text, max_words, unwanted_extra=None):
    unwanted = _UNWANTED_WORDS_COMMON
    if unwanted_extra:
        unwanted = unwanted.union(unwanted_extra)
    stop_words = set(stopwords.words('english'))
    all_unwanted = unwanted.union(stop_words)
    lemmatizer = WordNetLemmatizer()
    text = re.sub(r'\.\w{1,4}$', '', text)
    text = re.sub(r'[^\w\s]', ' ', text)
    text = re.sub(r'\d+', '', text)
    text = text.strip()
    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)
    words = word_tokenize(text)
    words = [word.lower() for word in words if word.isalpha()]
    words = [lemmatizer.lemmatize(word) for word in words]
    filtered_words = []
    seen = set()
    for word in words:
        if word not in all_unwanted and word not in seen:
            filtered_words.append(word)
            seen.add(word)
    filtered_words = filtered_words[:max_words]
    return '_'.join(filtered_words)

def generate_filename_stem(sem: SemanticMetadata, candidates: Optional[NamingCandidates]) -> str:
    file_type = sem.file_type
    file_path = sem.file_path
    description = sem.description

    if candidates and candidates.name_candidate:
        cleaned = clean_ai_output(candidates.name_candidate, max_words=3)
        if cleaned and cleaned.lower() not in ('untitled', ''):
            return sanitize_filename(cleaned, max_words=3)

    cleaned = clean_ai_output(description, max_words=3)
    if cleaned and cleaned.lower() not in ('untitled', ''):
        return sanitize_filename(cleaned, max_words=3)

    fallback_prefix = 'image' if file_type == 'image' else 'document'
    fallback = fallback_prefix + '_' + os.path.splitext(os.path.basename(file_path))[0]
    return sanitize_filename(fallback, max_words=3)

def generate_folder_name(sem: SemanticMetadata, candidates: Optional[NamingCandidates]) -> str:
    file_type = sem.file_type
    description = sem.description

    if candidates and candidates.category_candidate:
        cleaned = clean_ai_output(candidates.category_candidate, max_words=2)
        if cleaned and cleaned.lower() not in ('untitled', ''):
            return sanitize_filename(cleaned, max_words=2)

    cleaned = clean_ai_output(description, max_words=2)
    if cleaned and cleaned.lower() not in ('untitled', ''):
        return sanitize_filename(cleaned, max_words=2)

    fallback = 'images' if file_type == 'image' else 'documents'
    return sanitize_filename(fallback, max_words=2)

def resolve_paths(
    semantic_list: List[SemanticMetadata],
    naming_map: Dict[str, NamingCandidates],
    output_path: str,
) -> Dict[str, ResolvedPath]:
    processed_files = set()
    resolved: Dict[str, ResolvedPath] = {}
    for sem in semantic_list:
        file_path = sem.file_path
        if file_path in processed_files:
            continue
        processed_files.add(file_path)

        candidates = naming_map.get(file_path)
        filename_stem = generate_filename_stem(sem, candidates)
        folder_name = generate_folder_name(sem, candidates)

        ext = os.path.splitext(file_path)[1]
        destination_dir = os.path.join(output_path, folder_name)
        destination_path = os.path.join(destination_dir, filename_stem + ext)

        resolved[file_path] = ResolvedPath(
            source=file_path,
            file_type=sem.file_type,
            folder_name=folder_name,
            filename_stem=filename_stem,
            destination_dir=destination_dir,
            destination_path=destination_path,
        )
    return resolved

def sanitize_filename(name, max_length=50, max_words=5):
    """Sanitize the filename by removing unwanted words and characters."""
    # Remove file extension if present
    name = os.path.splitext(name)[0]
    # Remove unwanted words and data type words
    name = re.sub(
        r'\b(jpg|jpeg|png|gif|bmp|txt|md|pdf|docx|xls|xlsx|csv|ppt|pptx|image|picture|photo|this|that|these|those|here|there|'
        r'please|note|additional|notes|folder|name|sure|heres|a|an|the|and|of|in|'
        r'to|for|on|with|your|answer|should|be|only|summary|summarize|text|category)\b',
        '',
        name,
        flags=re.IGNORECASE
    )
    # Remove non-word characters except underscores
    sanitized = re.sub(r'[^\w\s]', '', name).strip()
    # Replace multiple underscores or spaces with a single underscore
    sanitized = re.sub(r'[\s_]+', '_', sanitized)
    # Convert to lowercase
    sanitized = sanitized.lower()
    # Remove leading/trailing underscores
    sanitized = sanitized.strip('_')
    # Split into words and limit the number of words
    words = sanitized.split('_')
    limited_words = [word for word in words if word]  # Remove empty strings
    limited_words = limited_words[:max_words]
    limited_name = '_'.join(limited_words)
    # Limit length
    return limited_name[:max_length] if limited_name else 'untitled'

def process_files_by_date(file_paths, output_path, dry_run=False, silent=False, log_file=None) -> List[FileOperation]:
    """Process files to organize them by date."""
    operations: List[FileOperation] = []
    for file_path in file_paths:
        # Get the modification time
        mod_time = os.path.getmtime(file_path)
        # Convert to datetime
        mod_datetime = datetime.datetime.fromtimestamp(mod_time)
        year = mod_datetime.strftime('%Y')
        month = mod_datetime.strftime('%B')  # e.g., 'January', or use '%m' for month number
        # Create directory path
        dir_path = os.path.join(output_path, year, month)
        # Prepare new file path
        new_file_name = os.path.basename(file_path)
        new_file_path = os.path.join(dir_path, new_file_name)
        # Decide whether to use hardlink or symlink
        link_type = 'hardlink'  # Assume hardlink for now
        # Record the operation
        operation = FileOperation(
            source=file_path,
            destination=new_file_path,
            link_type=link_type,
            folder_name=os.path.join(year, month),
            new_file_name=new_file_name,
        )
        operations.append(operation)
    return operations

def process_files_by_type(file_paths, output_path, dry_run=False, silent=False, log_file=None) -> List[FileOperation]:
    """Process files to organize them by type, first separating into text-based and image-based files."""
    operations: List[FileOperation] = []

    # Define extensions
    image_extensions = ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tiff')
    text_extensions = ('.txt', '.md', '.docx', '.doc', '.pdf', '.xls', '.xlsx', '.epub', '.mobi', '.azw', '.azw3')

    for file_path in file_paths:
        # Exclude hidden files (additional safety)
        if os.path.basename(file_path).startswith('.'):
            continue

        # Get the file extension
        ext = os.path.splitext(file_path)[1].lower()

        # Check if it's an image file
        if ext in image_extensions:
            # Image-based files
            top_folder = 'image_files'
            # You can add subcategories here if needed
            folder_name = top_folder

        elif ext in text_extensions:
            # Text-based files
            top_folder = 'text_files'
            # Map extensions to subfolders
            if ext in ('.txt', '.md'):
                sub_folder = 'plain_text_files'
            elif ext in ('.doc', '.docx'):
                sub_folder = 'doc_files'
            elif ext == 'pdf':
                sub_folder = 'pdf_files'
            elif ext in ('.xls', '.xlsx'):
                sub_folder = 'xls_files'
            elif ext in ('.epub', '.mobi', '.azw', '.azw3'):
                sub_folder = 'ebooks'
            else:
                sub_folder = 'others'
            folder_name = os.path.join(top_folder, sub_folder)

        else:
            # Other types
            folder_name = 'others'

        # Create directory path
        dir_path = os.path.join(output_path, folder_name)
        # Prepare new file path
        new_file_name = os.path.basename(file_path)
        new_file_path = os.path.join(dir_path, new_file_name)
        # Decide whether to use hardlink or symlink
        link_type = 'hardlink'  # Assume hardlink for now
        # Record the operation
        operation = FileOperation(
            source=file_path,
            destination=new_file_path,
            link_type=link_type,
            folder_name=folder_name,
            new_file_name=new_file_name,
        )
        operations.append(operation)
    return operations

def compute_operations(resolved_map: Dict[str, ResolvedPath]) -> List[FileOperation]:
    renamed_files = set()
    operations: List[FileOperation] = []
    for source, resolved in resolved_map.items():
        folder_name = resolved.folder_name
        filename_stem = resolved.filename_stem
        ext = os.path.splitext(source)[1]
        dir_path = resolved.destination_dir

        new_file_name = filename_stem + ext
        new_file_path = os.path.join(dir_path, new_file_name)

        counter = 1
        while new_file_path in renamed_files:
            new_file_name = f"{filename_stem}_{counter}" + ext
            new_file_path = os.path.join(dir_path, new_file_name)
            counter += 1

        link_type = 'hardlink'

        operation = FileOperation(
            source=source,
            destination=new_file_path,
            link_type=link_type,
            folder_name=folder_name,
            new_file_name=new_file_name,
        )
        operations.append(operation)
        renamed_files.add(new_file_path)

    return operations

def execute_operations(operations: List[FileOperation], dry_run=False, silent=False, log_file=None):
    """Execute the file operations."""
    total_operations = len(operations)

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TimeElapsedColumn(),
        transient=True
    ) as progress:
        task = progress.add_task("Organizing Files...", total=total_operations)
        for operation in operations:
            source = operation.source
            destination = operation.destination
            link_type = operation.link_type
            dir_path = os.path.dirname(destination)

            if dry_run:
                message = f"Dry run: would create {link_type} from '{source}' to '{destination}'"
            else:
                # Ensure the directory exists before performing the operation
                os.makedirs(dir_path, exist_ok=True)

                try:
                    if link_type == 'hardlink':
                        os.link(source, destination)
                    else:
                        os.symlink(source, destination)
                    message = f"Created {link_type} from '{source}' to '{destination}'"
                except Exception as e:
                    message = f"Error creating {link_type} from '{source}' to '{destination}': {e}"

            progress.advance(task)

            # Silent mode handling
            if silent:
                if log_file:
                    with open(log_file, 'a') as f:
                        f.write(message + '\n')
            else:
                print(message)