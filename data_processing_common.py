import os
import re
import shutil
import errno
import datetime
from dataclasses import dataclass, field
from typing import Optional
from enum import Enum
from rich.progress import Progress, TextColumn, BarColumn, TimeElapsedColumn


class Strategy(str, Enum):
    HARDLINK = 'hardlink'
    COPY = 'copy'
    SKIPPED = 'skipped'


@dataclass
class FileOperationResult:
    source: str
    original_destination: str
    final_destination: str
    strategy: Strategy
    success: bool
    error_message: Optional[str] = None
    attempts: list[tuple[str, str]] = field(default_factory=list)


def resolve_destination_conflict(destination: str) -> str:
    base, ext = os.path.splitext(destination)
    counter = 1
    new_dest = destination
    while os.path.exists(new_dest):
        new_dest = f"{base}_{counter}{ext}"
        counter += 1
    return new_dest


def link_file_with_fallback(source: str, destination: str):
    strategies = [
        (Strategy.HARDLINK, lambda s, d: os.link(s, d)),
        (Strategy.COPY,     lambda s, d: shutil.copy2(s, d)),
    ]
    attempts = []
    last_error = None
    for strategy, fn in strategies:
        try:
            fn(source, destination)
            return strategy, None, attempts
        except OSError as e:
            last_error = e
            err_reason = f"OSError {e.errno}"
            if e.errno == errno.EXDEV:
                err_reason = "cross-device"
            elif e.errno == errno.EPERM or e.errno == errno.EACCES:
                err_reason = "permission"
            elif e.errno == errno.EEXIST:
                err_reason = "exists"
            attempts.append((strategy.value, err_reason))
            continue
        except Exception as e:
            last_error = e
            attempts.append((strategy.value, str(e)))
            continue
    return None, last_error, attempts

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

def process_files_by_date(file_paths, output_path, dry_run=False, silent=False, log_file=None):
    """Process files to organize them by date."""
    operations = []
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
        operation = {
            'source': file_path,
            'destination': new_file_path,
        }
        operations.append(operation)
    return operations

def process_files_by_type(file_paths, output_path, dry_run=False, silent=False, log_file=None):
    """Process files to organize them by type, first separating into text-based and image-based files."""
    operations = []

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
            elif ext == '.pdf':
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
        operation = {
            'source': file_path,
            'destination': new_file_path,
        }
        operations.append(operation)

    return operations

def compute_operations(data_list, new_path, renamed_files, processed_files):
    """Compute the file operations based on generated metadata."""
    operations = []
    for data in data_list:
        file_path = data['file_path']
        if file_path in processed_files:
            continue
        processed_files.add(file_path)

        # Prepare folder name and file name
        folder_name = data['foldername']
        new_file_name = data['filename'] + os.path.splitext(file_path)[1]

        # Prepare new file path
        dir_path = os.path.join(new_path, folder_name)
        new_file_path = os.path.join(dir_path, new_file_name)

        # Handle duplicates
        counter = 1
        original_new_file_name = new_file_name
        while new_file_path in renamed_files:
            new_file_name = f"{data['filename']}_{counter}" + os.path.splitext(file_path)[1]
            new_file_path = os.path.join(dir_path, new_file_name)
            counter += 1

        operation = {
            'source': file_path,
            'destination': new_file_path,
            'folder_name': folder_name,
            'new_file_name': new_file_name
        }
        operations.append(operation)
        renamed_files.add(new_file_path)

    return operations  # Return the list of operations for display or further processing

def execute_operations(operations, dry_run=False, silent=False, log_file=None) -> list[FileOperationResult]:
    total_operations = len(operations)
    results: list[FileOperationResult] = []

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TimeElapsedColumn(),
        transient=True
    ) as progress:
        task = progress.add_task("Organizing Files...", total=total_operations)
        for operation in operations:
            source = operation['source']
            original_dest = operation['destination']
            dir_path = os.path.dirname(original_dest)

            if dry_run:
                result = FileOperationResult(
                    source=source,
                    original_destination=original_dest,
                    final_destination=original_dest,
                    strategy=Strategy.SKIPPED,
                    success=False,
                    error_message="dry run"
                )
                message = f"Dry run: would organize '{source}' -> '{original_dest}'"
            else:
                os.makedirs(dir_path, exist_ok=True)

                final_dest = original_dest
                if os.path.exists(final_dest):
                    final_dest = resolve_destination_conflict(final_dest)

                strategy, error, attempts = link_file_with_fallback(source, final_dest)

                if strategy and error is None:
                    result = FileOperationResult(
                        source=source,
                        original_destination=original_dest,
                        final_destination=final_dest,
                        strategy=strategy,
                        success=True,
                        attempts=attempts
                    )
                    if strategy == Strategy.HARDLINK:
                        message = f"Hardlinked '{source}' -> '{final_dest}'"
                    else:
                        fallback_note = " (hardlink unavailable)" if attempts else ""
                        message = f"Copied '{source}' -> '{final_dest}'{fallback_note}"
                else:
                    result = FileOperationResult(
                        source=source,
                        original_destination=original_dest,
                        final_destination=final_dest,
                        strategy=Strategy.SKIPPED,
                        success=False,
                        error_message=str(error) if error else "unknown error",
                        attempts=attempts
                    )
                    message = f"Skipped '{source}': all strategies failed ({error})"

            results.append(result)
            progress.advance(task)

            if silent:
                if log_file:
                    with open(log_file, 'a') as f:
                        f.write(message + '\n')
            else:
                print(message)

    if not dry_run:
        hardlink_count = sum(1 for r in results if r.success and r.strategy == Strategy.HARDLINK)
        copy_count = sum(1 for r in results if r.success and r.strategy == Strategy.COPY)
        skipped_count = sum(1 for r in results if not r.success)
        summary = (
            f"Results: {hardlink_count} hardlinked, "
            f"{copy_count} copied, "
            f"{skipped_count} skipped"
        )
        if silent:
            if log_file:
                with open(log_file, 'a') as f:
                    f.write(summary + '\n')
        else:
            print(summary)

    return results


MODE_LABELS = {
    'content': 'Content Mode',
    'date': 'Date Mode',
    'type': 'Type Mode',
}


def build_summary(results: list[FileOperationResult], mode: str) -> str:
    mode_label = MODE_LABELS.get(mode, mode)
    lines = [f"=== {mode_label} Summary ==="]
    for r in results:
        if r.success:
            lines.append(
                f"[OK] {r.strategy.value}: {os.path.basename(r.source)} -> {r.final_destination}"
            )
        else:
            lines.append(
                f"[SKIP] {os.path.basename(r.source)}: {r.error_message}"
            )
    return '\n'.join(lines)


def write_summary_to_log(summary_text: str, log_file=None):
    if log_file:
        with open(log_file, 'a') as f:
            f.write('\n' + summary_text + '\n')
    else:
        print()
        print(summary_text)