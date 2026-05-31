import os
import re
import datetime
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from rich.progress import Progress, TextColumn, BarColumn, TimeElapsedColumn


@dataclass
class DuplicatePlan:
    """Plan for handling duplicate files, created before any processing."""
    file_path: str
    is_duplicate: bool = False
    is_primary: bool = False
    file_hash: Optional[str] = None
    primary_path: Optional[str] = None
    duplicate_paths: List[str] = field(default_factory=list)
    strategy: str = 'keep_all'
    skip_processing: bool = False
    target_folder: Optional[str] = None

    def to_dict(self) -> Dict:
        return {
            'file_path': self.file_path,
            'is_duplicate': self.is_duplicate,
            'is_primary': self.is_primary,
            'file_hash': self.file_hash,
            'primary_path': self.primary_path,
            'duplicate_paths': self.duplicate_paths,
            'strategy': self.strategy,
            'skip_processing': self.skip_processing,
            'target_folder': self.target_folder,
        }


def build_duplicate_plan(file_paths: List[str], duplicates: Dict[str, List[str]], 
                         strategy: str) -> Dict[str, DuplicatePlan]:
    """Build a DuplicatePlan for each file based on detected duplicates and strategy.
    
    Args:
        file_paths: all files to process
        duplicates: dict mapping file_hash -> list of duplicate paths
        strategy: 'keep_all', 'skip_duplicates', or 'move_to_duplicates'
    
    Returns:
        dict mapping file_path -> DuplicatePlan
    """
    plan_map: Dict[str, DuplicatePlan] = {}
    
    for file_path in file_paths:
        plan_map[file_path] = DuplicatePlan(
            file_path=file_path,
            strategy=strategy
        )
    
    for file_hash, dup_paths in duplicates.items():
        if len(dup_paths) < 2:
            continue
        
        primary_path = dup_paths[0]
        other_paths = dup_paths[1:]
        
        if primary_path in plan_map:
            primary_plan = plan_map[primary_path]
            primary_plan.is_primary = True
            primary_plan.is_duplicate = True
            primary_plan.file_hash = file_hash
            primary_plan.duplicate_paths = other_paths
        
        for dup_path in other_paths:
            if dup_path in plan_map:
                dup_plan = plan_map[dup_path]
                dup_plan.is_duplicate = True
                dup_plan.is_primary = False
                dup_plan.file_hash = file_hash
                dup_plan.primary_path = primary_path
                
                if strategy == 'skip_duplicates':
                    dup_plan.skip_processing = True
                    dup_plan.target_folder = None
                elif strategy == 'move_to_duplicates':
                    dup_plan.skip_processing = True
                    dup_plan.target_folder = 'duplicates'
                else:
                    dup_plan.skip_processing = False
                    dup_plan.target_folder = None
    
    return plan_map


def apply_duplicate_plan(operations, plan_map, output_path, renamed_files=None, processed_files=None):
    """Apply DuplicatePlan to operations, handling skip and move_to_duplicates strategies.
    
    This is a unified function used by all three modes (content/date/type) to ensure
    consistent duplicate handling behavior. All decisions are made here, so downstream
    (execute_operations, rollback_manager) only consume the final result.
    
    Strategy behaviors:
    - keep_all: keep all operations, no changes
    - skip_duplicates: mark non-primary duplicates as status='skipped' (no destination)
    - move_to_duplicates: redirect non-primary duplicates to 'duplicates' folder
    
    Args:
        operations: list of operations to filter/modify
        plan_map: dict mapping file_path -> DuplicatePlan
        output_path: base output path
        renamed_files: set of already-used destination paths (for collision handling)
        processed_files: set of already-processed source files
    
    Returns:
        list of operations with duplicate strategy applied (includes skipped entries)
    """
    if renamed_files is None:
        renamed_files = set()
    if processed_files is None:
        processed_files = set()
    
    duplicates_dir = os.path.join(output_path, 'duplicates')
    result_ops = []
    seen_sources = set(op['source'] for op in operations)
    
    for op in operations:
        source = op['source']
        dup_plan = plan_map.get(source) if plan_map else None
        
        if dup_plan is None:
            result_ops.append(op)
            processed_files.add(source)
            continue
        
        if dup_plan.strategy == 'skip_duplicates' and dup_plan.is_duplicate and not dup_plan.is_primary:
            skipped_op = {
                'source': source,
                'destination': '',
                'link_type': 'hardlink',
                'status': 'skipped',
                'folder_name': '',
                'new_file_name': '',
                'duplicate_info': dup_plan.to_dict(),
            }
            result_ops.append(skipped_op)
            processed_files.add(source)
            continue
        
        if dup_plan.strategy == 'move_to_duplicates' and dup_plan.is_duplicate and not dup_plan.is_primary:
            new_op = op.copy()
            new_file_name = os.path.basename(source)
            new_file_path = os.path.join(duplicates_dir, new_file_name)
            
            counter = 1
            base, ext = os.path.splitext(new_file_name)
            while new_file_path in renamed_files or new_file_path == op.get('destination'):
                new_file_name = f"{base}_{counter}{ext}"
                new_file_path = os.path.join(duplicates_dir, new_file_name)
                counter += 1
            
            new_op['destination'] = new_file_path
            new_op['folder_name'] = 'duplicates'
            new_op['new_file_name'] = new_file_name
            result_ops.append(new_op)
            renamed_files.add(new_file_path)
            processed_files.add(source)
            continue
        
        result_ops.append(op)
        processed_files.add(source)
    
    if plan_map:
        for source, plan in plan_map.items():
            if source in seen_sources:
                continue
            if plan.strategy == 'skip_duplicates' and plan.is_duplicate and not plan.is_primary:
                skipped_op = {
                    'source': source,
                    'destination': '',
                    'link_type': 'hardlink',
                    'status': 'skipped',
                    'folder_name': '',
                    'new_file_name': '',
                    'duplicate_info': plan.to_dict(),
                }
                result_ops.append(skipped_op)
                processed_files.add(source)
    
    return result_ops


def log_duplicate_plan(plan_map: Dict[str, DuplicatePlan], silent: bool = False, 
                       log_file: Optional[str] = None) -> None:
    """Log the duplicate plan with clear per-hash details.
    
    For each hash group, clearly shows:
    - The primary file to keep
    - All duplicate files
    - The strategy result for each duplicate
    """
    duplicates = [p for p in plan_map.values() if p.is_duplicate]
    if not duplicates:
        message = "No duplicate files found."
        if silent and log_file:
            with open(log_file, 'a') as f:
                f.write(message + '\n')
        elif not silent:
            print(message)
        return
    
    primary_files = [p for p in duplicates if p.is_primary]
    total_duplicates = len(duplicates) - len(primary_files)
    
    log_messages = [
        "=" * 60,
        f"DUPLICATE PROCESSING PLAN",
        f"Strategy: {duplicates[0].strategy}",
        f"Total duplicate groups: {len(primary_files)}",
        f"Total duplicate files (excluding primary): {total_duplicates}",
        "-" * 60,
    ]
    
    for primary in primary_files:
        file_hash = primary.file_hash or 'unknown'
        log_messages.append(f"Group (hash: {file_hash[:12]}...):")
        log_messages.append(f"  [KEEP - PRIMARY] {os.path.basename(primary.file_path)}")
        
        for dup_path in primary.duplicate_paths:
            if dup_path in plan_map:
                dup = plan_map[dup_path]
                dup_name = os.path.basename(dup_path)
                if dup.strategy == 'skip_duplicates':
                    status = "[SKIP]"
                    result = "-> will be skipped entirely (no link created)"
                elif dup.strategy == 'move_to_duplicates':
                    status = "[MOVE]"
                    result = "-> will be placed in 'duplicates/' folder"
                else:
                    status = "[KEEP]"
                    result = "-> will be kept alongside primary"
                log_messages.append(f"    {status} {dup_name} {result}")
        
        log_messages.append("")
    
    log_messages.append("=" * 60)
    
    if silent and log_file:
        with open(log_file, 'a') as f:
            for msg in log_messages:
                f.write(msg + '\n')
    elif not silent:
        for msg in log_messages:
            print(msg)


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

def process_files_by_date(file_paths, output_path, plan_map=None, silent=False, log_file=None):
    """Process files to organize them by date.
    
    Duplicate handling is applied via apply_duplicate_plan.
    """
    operations = []
    
    for file_path in file_paths:
        mod_time = os.path.getmtime(file_path)
        mod_datetime = datetime.datetime.fromtimestamp(mod_time)
        year = mod_datetime.strftime('%Y')
        month = mod_datetime.strftime('%B')
        dir_path = os.path.join(output_path, year, month)
        
        new_file_name = os.path.basename(file_path)
        new_file_path = os.path.join(dir_path, new_file_name)
        
        dup_plan = plan_map.get(file_path) if plan_map else None
        operation = {
            'source': file_path,
            'destination': new_file_path,
            'link_type': 'hardlink',
            'folder_name': f'{year}/{month}',
            'new_file_name': new_file_name,
            'duplicate_info': dup_plan.to_dict() if dup_plan else None,
        }
        operations.append(operation)
    
    return operations

def process_files_by_type(file_paths, output_path, plan_map=None, silent=False, log_file=None):
    """Process files to organize them by type.
    
    Duplicate handling is applied via apply_duplicate_plan.
    """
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
        
        dup_plan = plan_map.get(file_path) if plan_map else None
        operation = {
            'source': file_path,
            'destination': new_file_path,
            'link_type': 'hardlink',
            'folder_name': folder_name,
            'new_file_name': new_file_name,
            'duplicate_info': dup_plan.to_dict() if dup_plan else None,
        }
        operations.append(operation)

    return operations

def compute_operations(data_list, new_path, renamed_files, processed_files, plan_map=None):
    """Compute the file operations based on generated metadata.
    
    Duplicate handling is applied via apply_duplicate_plan after this function.
    """
    operations = []
    
    for data in data_list:
        file_path = data['file_path']
        if file_path in processed_files:
            continue
        processed_files.add(file_path)
        
        folder_name = data['foldername']
        new_file_name = data['filename'] + os.path.splitext(file_path)[1]
        dir_path = os.path.join(new_path, folder_name)
        new_file_path = os.path.join(dir_path, new_file_name)

        counter = 1
        original_new_file_name = new_file_name
        while new_file_path in renamed_files:
            new_file_name = f"{data['filename']}_{counter}" + os.path.splitext(file_path)[1]
            new_file_path = os.path.join(dir_path, new_file_name)
            counter += 1

        dup_plan = plan_map.get(file_path) if plan_map else None
        operation = {
            'source': file_path,
            'destination': new_file_path,
            'link_type': 'hardlink',
            'folder_name': folder_name,
            'new_file_name': new_file_name,
            'duplicate_info': dup_plan.to_dict() if dup_plan else None,
        }
        operations.append(operation)
        renamed_files.add(new_file_path)

    return operations

def execute_operations(operations, dry_run=False, silent=False, log_file=None):
    """Execute the file operations and return list of result dicts.
    
    Operations may already have status='skipped' set by apply_duplicate_plan.
    Such operations are logged but not executed.
    
    Each result dict contains:
    - source, destination, link_type: from the operation
    - status: 'success', 'failed', or 'skipped'
    - error_message: error string if failed
    - duplicate_info: duplicate metadata (hash, strategy, primary, etc.) if present
    """
    results = []
    total_operations = len(operations)

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TimeElapsedColumn(),
        transient=True
    ) as progress:
        task = progress.add_task("Organizing Files...", total=total_operations)
        for operation in operations:
            source = operation['source']
            destination = operation.get('destination', '')
            link_type = operation.get('link_type', 'hardlink')
            dir_path = os.path.dirname(destination) if destination else ''
            dup_info = operation.get('duplicate_info')
            pre_status = operation.get('status')

            result = {
                'source': source,
                'destination': destination,
                'link_type': link_type,
                'status': pre_status or 'pending',
                'error_message': None,
                'duplicate_info': dup_info,
            }

            if pre_status == 'skipped':
                dup_name = os.path.basename(source)
                if dup_info and dup_info.get('is_duplicate'):
                    primary = dup_info.get('primary_path', '')
                    primary_name = os.path.basename(primary) if primary else 'unknown'
                    message = f"Skipped duplicate file: {dup_name} (duplicate of {primary_name})"
                else:
                    message = f"Skipped: {dup_name}"
                result['status'] = 'skipped'
                result['error_message'] = 'Skipped by duplicate strategy'
            elif dry_run:
                message = f"Dry run: would create {link_type} from '{source}' to '{destination}'"
                result['status'] = 'success'
            else:
                if destination:
                    os.makedirs(dir_path, exist_ok=True)

                try:
                    if link_type == 'hardlink':
                        os.link(source, destination)
                    else:
                        os.symlink(source, destination)
                    message = f"Created {link_type} from '{source}' to '{destination}'"
                    result['status'] = 'success'
                except Exception as e:
                    message = f"Error creating {link_type} from '{source}' to '{destination}': {e}"
                    result['status'] = 'failed'
                    result['error_message'] = str(e)

            if dup_info and dup_info.get('is_duplicate') and result['status'] != 'skipped':
                strategy = dup_info.get('strategy', 'unknown')
                file_hash = dup_info.get('file_hash', 'unknown')
                if dup_info.get('is_primary'):
                    dup_status = f"[DUPLICATE_PRIMARY] (hash: {file_hash[:12]}..., strategy: {strategy})"
                    dup_files = dup_info.get('duplicate_paths', [])
                    if dup_files:
                        dup_status += f" | duplicates: {', '.join(os.path.basename(p) for p in dup_files)}"
                else:
                    primary = dup_info.get('primary_path', 'unknown')
                    if strategy == 'move_to_duplicates':
                        dup_status = f"[DUPLICATE_MOVED] (hash: {file_hash[:12]}..., primary: {os.path.basename(primary)}, target: duplicates)"
                    else:
                        dup_status = f"[DUPLICATE_KEPT] (hash: {file_hash[:12]}..., primary: {os.path.basename(primary)})"
                message = f"{message} | {dup_status}"

            results.append(result)
            progress.advance(task)

            if silent:
                if log_file:
                    with open(log_file, 'a') as f:
                        f.write(message + '\n')
            else:
                print(message)

    return results