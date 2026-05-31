import os
import re
import datetime
import shutil
from typing import List
from rich.progress import Progress, TextColumn, BarColumn, TimeElapsedColumn

from operation_model import (
    Operation,
    OrganizeMode,
    ExecutionStrategy,
    OperationStatus,
)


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

def process_files_by_date(file_paths, output_path, dry_run=False, silent=False, log_file=None) -> List[Operation]:
    """Process files to organize them by date."""
    operations: List[Operation] = []
    for file_path in file_paths:
        mod_time = os.path.getmtime(file_path)
        mod_datetime = datetime.datetime.fromtimestamp(mod_time)
        year = mod_datetime.strftime('%Y')
        month = mod_datetime.strftime('%B')
        dir_path = os.path.join(output_path, year, month)
        new_file_name = os.path.basename(file_path)
        new_file_path = os.path.join(dir_path, new_file_name)

        classification_reason = f"File modification date: {year} {month}"
        operation = Operation(
            source_path=file_path,
            destination_path=new_file_path,
            mode_source=OrganizeMode.DATE,
            classification_reason=classification_reason,
            execution_strategy=ExecutionStrategy.HARDLINK,
            metadata={
                'year': year,
                'month': month,
                'modification_time': mod_time,
            }
        )
        operations.append(operation)
    return operations

def process_files_by_type(file_paths, output_path, dry_run=False, silent=False, log_file=None) -> List[Operation]:
    """Process files to organize them by type, first separating into text-based and image-based files."""
    operations: List[Operation] = []

    image_extensions = ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tiff')
    text_extensions = ('.txt', '.md', '.docx', '.doc', '.pdf', '.xls', '.xlsx', '.epub', '.mobi', '.azw', '.azw3')

    for file_path in file_paths:
        if os.path.basename(file_path).startswith('.'):
            continue

        ext = os.path.splitext(file_path)[1].lower()

        if ext in image_extensions:
            top_folder = 'image_files'
            folder_name = top_folder
            classification_reason = f"Image file type: {ext}"

        elif ext in text_extensions:
            top_folder = 'text_files'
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
            classification_reason = f"Text file type: {ext}, category: {sub_folder}"

        else:
            folder_name = 'others'
            classification_reason = f"Unrecognized file type: {ext}"

        dir_path = os.path.join(output_path, folder_name)
        new_file_name = os.path.basename(file_path)
        new_file_path = os.path.join(dir_path, new_file_name)

        operation = Operation(
            source_path=file_path,
            destination_path=new_file_path,
            mode_source=OrganizeMode.TYPE,
            classification_reason=classification_reason,
            execution_strategy=ExecutionStrategy.HARDLINK,
            metadata={
                'extension': ext,
                'folder_name': folder_name,
            }
        )
        operations.append(operation)

    return operations

def compute_operations(data_list, new_path, renamed_files, processed_files) -> List[Operation]:
    """Compute the file operations based on generated metadata."""
    operations: List[Operation] = []
    for data in data_list:
        file_path = data['file_path']
        if file_path in processed_files:
            continue
        processed_files.add(file_path)

        folder_name = data['foldername']
        description = data.get('description', '')
        new_file_name = data['filename'] + os.path.splitext(file_path)[1]

        dir_path = os.path.join(new_path, folder_name)
        new_file_path = os.path.join(dir_path, new_file_name)

        counter = 1
        while new_file_path in renamed_files:
            new_file_name = f"{data['filename']}_{counter}" + os.path.splitext(file_path)[1]
            new_file_path = os.path.join(dir_path, new_file_name)
            counter += 1

        classification_reason = f"Content analysis category: {folder_name}"
        if description:
            classification_reason += f", description summary: {description[:100]}"

        operation = Operation(
            source_path=file_path,
            destination_path=new_file_path,
            mode_source=OrganizeMode.CONTENT,
            classification_reason=classification_reason,
            execution_strategy=ExecutionStrategy.HARDLINK,
            metadata={
                'folder_name': folder_name,
                'new_file_name': new_file_name,
                'description': description,
                'original_filename': data['filename'],
            }
        )
        operations.append(operation)
        renamed_files.add(new_file_path)

    return operations

def execute_operations(operations: List[Operation], dry_run=False, silent=False, log_file=None) -> List[Operation]:
    """Execute the file operations.

    This function only consumes unified Operation objects, regardless of the
    upstream organize mode (date/type/content). It handles all execution
    strategies and records failure reasons in the Operation objects.
    """
    total_operations = len(operations)

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TimeElapsedColumn(),
        transient=True
    ) as progress:
        task = progress.add_task("Organizing Files...", total=total_operations)
        for operation in operations:
            source = operation.source_path
            destination = operation.destination_path
            strategy = operation.execution_strategy
            dir_path = os.path.dirname(destination)

            if dry_run:
                operation.status = OperationStatus.PENDING
                message = f"Dry run: would create {strategy.value} from '{source}' to '{destination}'"
            else:
                os.makedirs(dir_path, exist_ok=True)

                try:
                    if strategy == ExecutionStrategy.HARDLINK:
                        os.link(source, destination)
                    elif strategy == ExecutionStrategy.SYMLINK:
                        os.symlink(source, destination)
                    elif strategy == ExecutionStrategy.COPY:
                        shutil.copy2(source, destination)
                    operation.status = OperationStatus.SUCCESS
                    message = f"Created {strategy.value} from '{source}' to '{destination}'"
                except Exception as e:
                    operation.status = OperationStatus.FAILED
                    operation.failure_reason = str(e)
                    message = f"Error creating {strategy.value} from '{source}' to '{destination}': {e}"

            progress.advance(task)

            if silent:
                if log_file:
                    with open(log_file, 'a') as f:
                        f.write(message + '\n')
            else:
                print(message)

    return operations
