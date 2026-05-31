import os
import json
import time
import datetime
import hashlib


def _file_md5(file_path, chunk_size=8192):
    """Compute MD5 hash of a file."""
    md5 = hashlib.md5()
    try:
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(chunk_size), b''):
                md5.update(chunk)
        return md5.hexdigest()
    except Exception:
        return None


def apply_duplicate_strategy(operations, strategy='keep_all', output_path=None,
                             silent=False, log_file=None):
    """
    Apply duplicate handling strategy to operations.

    Strategies:
      - keep_all: Rename duplicates (file_1.ext, file_2.ext, ...)
      - skip_duplicates: Skip duplicate files, keep first occurrence only
      - move_to_duplicates: Move duplicates to _duplicates/ subfolder

    Returns:
        Tuple of (processed_operations, stats_dict)
    """
    def log_message(msg):
        if silent:
            if log_file:
                with open(log_file, 'a') as f:
                    f.write(msg + '\n')
        else:
            print(msg)

    stats = {
        'total': len(operations),
        'kept': 0,
        'skipped': 0,
        'renamed': 0,
        'moved_to_duplicates': 0,
    }

    seen_destinations = {}
    processed = []

    for op in operations:
        source = op['source']
        destination = op['destination']

        if destination not in seen_destinations:
            seen_destinations[destination] = source
            processed.append(op)
            stats['kept'] += 1
            continue

        if strategy == 'keep_all':
            base, ext = os.path.splitext(destination)
            counter = 1
            new_destination = f"{base}_{counter}{ext}"
            while new_destination in seen_destinations:
                counter += 1
                new_destination = f"{base}_{counter}{ext}"

            seen_destinations[new_destination] = source
            processed.append({**op, 'destination': new_destination})
            stats['kept'] += 1
            stats['renamed'] += 1
            log_message(f"Duplicate renamed: {source} -> {new_destination}")

        elif strategy == 'skip_duplicates':
            stats['skipped'] += 1
            log_message(f"Duplicate skipped: {source} (same dest as {seen_destinations[destination]})")

        elif strategy == 'move_to_duplicates':
            if output_path:
                filename = os.path.basename(destination)
                base, ext = os.path.splitext(filename)
                dup_dir = os.path.join(output_path, '_duplicates')
                new_destination = os.path.join(dup_dir, filename)

                counter = 1
                while new_destination in seen_destinations:
                    new_destination = os.path.join(dup_dir, f"{base}_{counter}{ext}")
                    counter += 1

                seen_destinations[new_destination] = source
                processed.append({**op, 'destination': new_destination})
                stats['kept'] += 1
                stats['moved_to_duplicates'] += 1
                log_message(f"Duplicate moved: {source} -> _duplicates/{os.path.basename(new_destination)}")
            else:
                processed.append(op)
                stats['kept'] += 1

        else:
            processed.append(op)
            stats['kept'] += 1

    return processed, stats


def _write_manifest(output_path, input_path, mode, profile, operations, exec_results,
                    duplicate_strategy=None, duplicate_stats=None):
    """Write operation manifest to output/.organize/ directory."""
    manifest_dir = os.path.join(output_path, '.organize')
    os.makedirs(manifest_dir, exist_ok=True)

    ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    manifest_path = os.path.join(manifest_dir, f'manifest_{ts}.json')

    data = {
        'timestamp': datetime.datetime.now().isoformat(),
        'input_path': os.path.abspath(input_path),
        'output_path': os.path.abspath(output_path),
        'mode': mode,
        'profile': profile.get('name') if profile else None,
        'duplicate_strategy': duplicate_strategy,
        'duplicate_stats': duplicate_stats,
        'operations': []
    }

    for op, result in zip(operations, exec_results):
        entry = {
            'source': op['source'],
            'destination': op['destination'],
            'link_type': op.get('link_type', 'hardlink'),
            'status': 'success' if result.get('success') else 'error',
        }
        if result.get('error'):
            entry['error'] = str(result['error'])
        data['operations'].append(entry)

    with open(manifest_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    latest_path = os.path.join(manifest_dir, 'manifest_latest.json')
    with open(latest_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    return manifest_path


def rollback(manifest_path, silent=False, log_file=None):
    """Rollback operations recorded in a manifest file."""
    def log_message(msg):
        if silent:
            if log_file:
                with open(log_file, 'a') as f:
                    f.write(msg + '\n')
        else:
            print(msg)

    if not os.path.exists(manifest_path):
        log_message(f"Manifest not found: {manifest_path}")
        return False

    with open(manifest_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    output_path = data['output_path']
    operations = data['operations']
    rolled_back = 0
    errors = 0

    log_message(f"Rolling back {len(operations)} operations from {manifest_path}")

    for entry in reversed(operations):
        destination = entry['destination']
        if entry['status'] != 'success':
            continue

        try:
            if os.path.islink(destination) or os.path.isfile(destination):
                os.remove(destination)
                log_message(f"Removed: {destination}")
                rolled_back += 1
        except Exception as e:
            log_message(f"Error removing {destination}: {e}")
            errors += 1

    empty_dirs_removed = 0
    for entry in reversed(operations):
        dest_dir = os.path.dirname(entry['destination'])
        if os.path.isdir(dest_dir):
            try:
                if not os.listdir(dest_dir):
                    os.rmdir(dest_dir)
                    empty_dirs_removed += 1
            except OSError:
                pass

    organize_dir = os.path.join(output_path, '.organize')
    if os.path.isdir(organize_dir):
        rb_path = os.path.join(organize_dir, 'rollback_history')
        os.makedirs(rb_path, exist_ok=True)
        ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        archive = os.path.join(rb_path, f'rolled_back_{ts}.json')
        with open(archive, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    log_message(f"Rollback complete: {rolled_back} files removed, "
                f"{empty_dirs_removed} empty dirs cleaned, {errors} errors")
    return errors == 0


def _compute_ops_by_mode(mode, file_paths, output_path, profile, silent, log_file):
    """Compute operations for the given mode using existing processing functions."""
    from data_processing_common import (
        compute_operations, process_files_by_date, process_files_by_type,
    )
    from file_utils import separate_files_by_type, read_file_data

    if mode == 'content':
        import main as main_mod
        from text_data_processing import process_text_files
        from image_data_processing import process_image_files

        main_mod.initialize_models()

        image_files, text_files = separate_files_by_type(file_paths)

        text_tuples = []
        for fp in text_files:
            text_content = read_file_data(fp)
            if text_content is None:
                if silent and log_file:
                    with open(log_file, 'a') as f:
                        f.write(f"Unsupported or unreadable text file format: {fp}\n")
                elif not silent:
                    print(f"Unsupported or unreadable text file format: {fp}")
                continue
            text_tuples.append((fp, text_content))

        data_images = process_image_files(
            image_files, main_mod.image_inference, main_mod.text_inference,
            silent=silent, log_file=log_file)
        data_texts = process_text_files(
            text_tuples, main_mod.text_inference,
            silent=silent, log_file=log_file)

        renamed_files = set()
        processed_files = set()
        all_data = data_images + data_texts
        operations = compute_operations(all_data, output_path, renamed_files, processed_files)

    elif mode == 'date':
        operations = process_files_by_date(
            file_paths, output_path, dry_run=False, silent=silent, log_file=log_file)

    elif mode == 'type':
        operations = process_files_by_type(
            file_paths, output_path, dry_run=False, silent=silent,
            log_file=log_file, profile=profile)

    else:
        raise ValueError(f"Invalid mode: {mode}")

    return operations


def _simulate_tree(operations, base_path):
    """Build a tree structure from operations for preview."""
    tree = {}
    for op in operations:
        rel_path = os.path.relpath(op['destination'], base_path)
        parts = rel_path.split(os.sep)
        current = tree
        for part in parts:
            if part not in current:
                current[part] = {}
            current = current[part]
    return tree


def _tree_lines(tree, prefix=''):
    """Convert tree to printable lines."""
    lines = []
    pointers = ['├── '] * (len(tree) - 1) + ['└── '] if tree else []
    for ptr, key in zip(pointers, tree):
        lines.append(prefix + ptr + key)
        if tree[key]:
            ext = '│   ' if ptr == '├── ' else '    '
            lines.extend(_tree_lines(tree[key], prefix + ext))
    return lines


def run_organize_flow(input_path, output_path, mode, dry_run=False,
                      silent=False, log_file=None, profile=None,
                      duplicate_strategy=None):
    """
    Unified organization flow used by both interactive and batch modes.

    Args:
        input_path: Directory to organize.
        output_path: Destination directory.
        mode: 'content', 'date', or 'type'.
        dry_run: If True, only preview; no files modified, no manifest written.
        silent: If True, suppress terminal output.
        log_file: Path for log file when silent=True.
        profile: Optional profile dict from config/profiles.json.
        duplicate_strategy: 'keep_all', 'skip_duplicates', or 'move_to_duplicates'.
                            If None, uses profile's duplicate_strategy or defaults to 'keep_all'.

    Steps:
      1. Collect file paths
      2. Compute operations using existing mode-specific functions (profile rules applied)
      3. Apply duplicate strategy (keep_all / skip_duplicates / move_to_duplicates)
      4. If dry-run: preview directory tree (no manifest, no file changes)
      5. If not dry-run: execute_operations → write manifest
    """
    from file_utils import collect_file_paths
    from data_processing_common import execute_operations

    def log_message(msg):
        if silent:
            if log_file:
                with open(log_file, 'a') as f:
                    f.write(msg + '\n')
        else:
            print(msg)

    if not os.path.exists(input_path):
        log_message(f"Error: Input path does not exist: {input_path}")
        return None

    if duplicate_strategy is None:
        if profile and 'duplicate_strategy' in profile:
            duplicate_strategy = profile['duplicate_strategy']
        else:
            duplicate_strategy = 'keep_all'

    log_message("=" * 60)
    log_message("Local File Organizer")
    log_message("=" * 60)
    log_message(f"Input path:  {input_path}")
    log_message(f"Output path: {output_path}")
    log_message(f"Mode:        {mode}")
    log_message(f"Dry run:     {dry_run}")
    log_message(f"Silent:      {silent}")
    log_message(f"Duplicate:   {duplicate_strategy}")
    if profile:
        log_message(f"Profile:     {profile.get('name', 'N/A')}")
    log_message("-" * 60)

    start_time = time.time()
    file_paths = collect_file_paths(input_path)
    end_time = time.time()
    log_message(f"Found {len(file_paths)} files in {end_time - start_time:.2f} seconds")

    operations = _compute_ops_by_mode(
        mode, file_paths, output_path, profile, silent, log_file)

    log_message(f"Before duplicate handling: {len(operations)} files")
    operations, dup_stats = apply_duplicate_strategy(
        operations,
        strategy=duplicate_strategy,
        output_path=output_path,
        silent=silent,
        log_file=log_file
    )
    log_message(f"After duplicate handling: kept {dup_stats['kept']}, "
                f"skipped {dup_stats['skipped']}, "
                f"renamed {dup_stats['renamed']}, "
                f"moved {dup_stats['moved_to_duplicates']}")
    log_message("-" * 60)

    if dry_run:
        log_message("DRY RUN - No files will be modified, no manifest will be written.")
        log_message("")
        log_message("Proposed directory structure:")
        log_message(os.path.abspath(output_path))

        tree = _simulate_tree(operations, output_path)
        for line in _tree_lines(tree):
            log_message(line)
        log_message("=" * 60)
        return operations

    os.makedirs(output_path, exist_ok=True)

    log_message("Executing file operations...")
    exec_results = execute_operations(
        operations,
        dry_run=False,
        silent=silent,
        log_file=log_file,
        return_results=True
    )

    manifest_path = _write_manifest(
        output_path, input_path, mode, profile, operations, exec_results,
        duplicate_strategy=duplicate_strategy,
        duplicate_stats=dup_stats
    )
    log_message(f"Manifest written: {manifest_path}")
    log_message("=" * 60)
    log_message("File organization completed successfully.")
    log_message("=" * 60)

    return operations
