import os
import re
import datetime
from dataclasses import dataclass, field, asdict
from typing import List, Optional
from rich.progress import Progress, TextColumn, BarColumn, TimeElapsedColumn

from filename_utils import (
    sanitize_filename,
    is_valid_name,
    get_unique_path,
    compute_content_hash,
    FilenameGenerator
)

@dataclass
class FileOperationResult:
    source: str
    raw_name: str
    final_name: str
    final_destination: str
    fallback_reason: Optional[str] = None
    used_fallback: bool = False
    folder_name: str = ''
    link_type: str = 'hardlink'
    success: bool = False
    error: Optional[str] = None

def build_summary(results: List[FileOperationResult]) -> str:
    """Build a human-readable summary from operation results.
    
    Shows the mapping from raw model suggestion to final on-disk name,
    with fallback reason when they differ.
    """
    if not results:
        return "No operations performed."
    
    total = len(results)
    succeeded = sum(1 for r in results if r.success)
    fallback_count = sum(1 for r in results if r.used_fallback)
    
    lines = []
    lines.append(f"Operations: {succeeded}/{total} succeeded, {fallback_count} used fallback")
    lines.append("-" * 60)
    
    for r in results:
        src_basename = os.path.basename(r.source)
        
        if r.raw_name == r.final_name and not r.used_fallback:
            line = f"  {src_basename}  ->  {r.final_name}"
        else:
            reason = r.fallback_reason or 'renamed'
            line = f"  {src_basename}  |  raw='{r.raw_name}'  ->  final='{r.final_name}'  ({reason})"
        
        if not r.success:
            line += f"  [FAILED: {r.error}]"
        
        lines.append(line)
    
    lines.append("-" * 60)
    return '\n'.join(lines)

def process_files_by_date(file_paths, output_path, dry_run=False, silent=False, log_file=None):
    """Process files to organize them by date."""
    operations = []
    for file_path in file_paths:
        mod_time = os.path.getmtime(file_path)
        mod_datetime = datetime.datetime.fromtimestamp(mod_time)
        year = mod_datetime.strftime('%Y')
        month = mod_datetime.strftime('%B')
        dir_path = os.path.join(output_path, year, month)
        new_file_name = os.path.basename(file_path)
        new_file_path = os.path.join(dir_path, new_file_name)
        link_type = 'hardlink'
        base_name = os.path.splitext(new_file_name)[0]
        operation = {
            'source': file_path,
            'destination': new_file_path,
            'link_type': link_type,
            'raw_name': base_name,
            'final_name': base_name,
            'final_destination': new_file_path,
            'fallback_reason': None,
            'used_fallback': False,
            'folder_name': os.path.join(year, month),
        }
        operations.append(operation)
    return operations

def process_files_by_type(file_paths, output_path, dry_run=False, silent=False, log_file=None):
    """Process files to organize them by type, first separating into text-based and image-based files."""
    operations = []

    image_extensions = ('.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tiff')
    text_extensions = ('.txt', '.md', '.docx', '.doc', '.pdf', '.xls', '.xlsx', '.epub', '.mobi', '.azw', '.azw3')

    for file_path in file_paths:
        if os.path.basename(file_path).startswith('.'):
            continue

        ext = os.path.splitext(file_path)[1].lower()

        if ext in image_extensions:
            top_folder = 'image_files'
            folder_name = top_folder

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

        else:
            folder_name = 'others'

        dir_path = os.path.join(output_path, folder_name)
        new_file_name = os.path.basename(file_path)
        new_file_path = os.path.join(dir_path, new_file_name)
        link_type = 'hardlink'
        base_name = os.path.splitext(new_file_name)[0]
        operation = {
            'source': file_path,
            'destination': new_file_path,
            'link_type': link_type,
            'raw_name': base_name,
            'final_name': base_name,
            'final_destination': new_file_path,
            'fallback_reason': None,
            'used_fallback': False,
            'folder_name': folder_name,
        }
        operations.append(operation)

    return operations

def compute_operations(data_list, new_path, renamed_files, processed_files):
    """Compute the file operations based on generated metadata.
    
    Final filename is determined solely by FilenameGenerator.
    Model layers only provide raw suggestions; description is not used
    for naming (only for display/logging).
    """
    operations = []
    
    filename_generator = FilenameGenerator(new_path)
    filename_generator.scan_existing_files()
    
    for data in data_list:
        file_path = data['file_path']
        if file_path in processed_files:
            continue
        processed_files.add(file_path)

        folder_name = data.get('foldername', '')
        raw_filename = data.get('filename', '')
        
        result = filename_generator.generate(
            raw_name=raw_filename,
            source_path=file_path,
            folder_name=folder_name,
            use_content_hash=True,
            check_disk=True
        )
        
        final_name = result['filename']
        final_destination = result['full_path']

        link_type = 'hardlink'

        operation = {
            'source': file_path,
            'destination': final_destination,
            'link_type': link_type,
            'folder_name': folder_name,
            'raw_name': raw_filename,
            'final_name': final_name,
            'final_destination': final_destination,
            'fallback_reason': result.get('fallback_reason'),
            'used_fallback': result['used_fallback'],
            '_filename_generator': filename_generator
        }
        operations.append(operation)
        renamed_files.add(final_destination)

    return operations

def _log_message(message, silent, log_file):
    if silent:
        if log_file:
            with open(log_file, 'a') as f:
                f.write(message + '\n')
    else:
        print(message)

def execute_operations(operations, dry_run=False, silent=False, log_file=None):
    """Execute the file operations with pre-execution conflict checks.
    
    Performs a final verification of each destination path immediately before
    execution to catch any files created between planning and execution.
    When conflict resolution changes the destination, all tracking fields
    (final_name, final_destination, fallback_reason) are updated in place.
    
    Returns a list of FileOperationResult for downstream summary.
    """
    total_operations = len(operations)
    results = []
    executed_paths = set()

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TimeElapsedColumn(),
        transient=True
    ) as progress:
        task = progress.add_task("Organizing Files...", total=total_operations)
        for operation in operations:
            source = operation['source']
            destination = operation['destination']
            link_type = operation['link_type']
            raw_name = operation.get('raw_name', '')
            planned_name = operation.get('final_name', '')
            planned_dest = operation.get('final_destination', destination)
            fallback_reason = operation.get('fallback_reason')
            folder_name = operation.get('folder_name', '')
            
            filename_gen = operation.get('_filename_generator')
            
            if filename_gen and not dry_run:
                resolved = filename_gen.verify_and_resolve(destination, source)
                if resolved != destination:
                    destination = resolved
            
            if destination in executed_paths:
                content_hash = compute_content_hash(source) or str(len(executed_paths))
                dir_path = os.path.dirname(destination)
                base, ext = os.path.splitext(os.path.basename(destination))
                destination = os.path.join(dir_path, f"{base}_{content_hash}{ext}")

            actual_name = os.path.splitext(os.path.basename(destination))[0]
            name_changed = (destination != planned_dest)
            
            if name_changed:
                operation['destination'] = destination
                operation['final_destination'] = destination
                operation['final_name'] = actual_name
                operation['fallback_reason'] = fallback_reason or 'exec_conflict'
            
            actual_reason = operation.get('fallback_reason', fallback_reason)
            actual_used_fallback = operation.get('used_fallback', False) or name_changed
            
            dir_path = os.path.dirname(destination)

            if dry_run:
                parts = [
                    f"Dry run: {link_type} '{source}' -> '{destination}'",
                ]
                if raw_name:
                    parts.append(f"raw_name='{raw_name}'")
                if name_changed:
                    parts.append(f"planned='{planned_name}'")
                    parts.append(f"reason={actual_reason}")
                message = ' | '.join(parts)
                
                results.append(FileOperationResult(
                    source=source,
                    raw_name=raw_name,
                    final_name=actual_name,
                    final_destination=destination,
                    fallback_reason=actual_reason,
                    used_fallback=actual_used_fallback,
                    folder_name=folder_name,
                    link_type=link_type,
                    success=True,
                ))
            else:
                os.makedirs(dir_path, exist_ok=True)

                try:
                    if link_type == 'hardlink':
                        os.link(source, destination)
                    else:
                        os.symlink(source, destination)
                    executed_paths.add(destination)
                    
                    parts = [f"Created {link_type} '{source}' -> '{destination}'"]
                    if raw_name:
                        parts.append(f"raw_name='{raw_name}'")
                    if name_changed:
                        parts.append(f"planned='{planned_name}'")
                        parts.append(f"reason={actual_reason}")
                    message = ' | '.join(parts)
                    
                    results.append(FileOperationResult(
                        source=source,
                        raw_name=raw_name,
                        final_name=actual_name,
                        final_destination=destination,
                        fallback_reason=actual_reason,
                        used_fallback=actual_used_fallback,
                        folder_name=folder_name,
                        link_type=link_type,
                        success=True,
                    ))
                    
                except FileExistsError:
                    content_hash = compute_content_hash(source) or 'dup'
                    base, ext = os.path.splitext(destination)
                    alt_dest = f"{base}_{content_hash}{ext}"
                    try:
                        if link_type == 'hardlink':
                            os.link(source, alt_dest)
                        else:
                            os.symlink(source, alt_dest)
                        executed_paths.add(alt_dest)
                        
                        alt_name = os.path.splitext(os.path.basename(alt_dest))[0]
                        operation['destination'] = alt_dest
                        operation['final_destination'] = alt_dest
                        operation['final_name'] = alt_name
                        operation['fallback_reason'] = 'exec_conflict'
                        
                        parts = [
                            f"Created {link_type} '{source}' -> '{alt_dest}'",
                            f"raw_name='{raw_name}'",
                            f"planned='{planned_name}'",
                            f"reason=exec_conflict",
                        ]
                        message = ' | '.join(parts)
                        
                        results.append(FileOperationResult(
                            source=source,
                            raw_name=raw_name,
                            final_name=alt_name,
                            final_destination=alt_dest,
                            fallback_reason='exec_conflict',
                            used_fallback=True,
                            folder_name=folder_name,
                            link_type=link_type,
                            success=True,
                        ))
                    except Exception as e2:
                        err_msg = str(e2)
                        message = f"Error creating {link_type} '{source}' (tried {destination}, {alt_dest}): {err_msg}"
                        
                        results.append(FileOperationResult(
                            source=source,
                            raw_name=raw_name,
                            final_name=actual_name,
                            final_destination=destination,
                            fallback_reason=actual_reason,
                            used_fallback=actual_used_fallback,
                            folder_name=folder_name,
                            link_type=link_type,
                            success=False,
                            error=err_msg,
                        ))
                except Exception as e:
                    err_msg = str(e)
                    message = f"Error creating {link_type} '{source}' -> '{destination}': {err_msg}"
                    
                    results.append(FileOperationResult(
                        source=source,
                        raw_name=raw_name,
                        final_name=actual_name,
                        final_destination=destination,
                        fallback_reason=actual_reason,
                        used_fallback=actual_used_fallback,
                        folder_name=folder_name,
                        link_type=link_type,
                        success=False,
                        error=err_msg,
                    ))

            progress.advance(task)
            _log_message(message, silent, log_file)
    
    return results