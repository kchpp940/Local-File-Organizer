import os
import time
from typing import Callable, Optional, Dict, Any

from path_manager import create_run_paths, RunPaths
from organize_manifest import save_manifest, save_dry_run_preview
from data_processing_common import (
    compute_operations,
    execute_operations,
    process_files_by_date,
    process_files_by_type,
)
from file_utils import collect_file_paths, separate_files_by_type, read_file_data
from text_data_processing import process_text_files
from image_data_processing import process_image_files


def make_log_fn(silent, run_paths: RunPaths) -> Callable[[str], None]:
    def log_fn(message):
        if silent:
            with open(run_paths.log_file(), 'a') as f:
                f.write(message + '\n')
        else:
            print(message)
    return log_fn


def organize_files(input_path, output_path, mode,
                   silent=False, dry_run=False, base_path=None,
                   image_inference=None, text_inference=None,
                   log_fn=None, run_paths=None) -> Dict[str, Any]:
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Input path does not exist: {input_path}")

    if run_paths is None:
        run_paths = create_run_paths(base_path)

    if log_fn is None:
        log_fn = make_log_fn(silent, run_paths)

    log_fn(f"Run directory: {run_paths.run_dir}")
    log_fn(f"Input: {input_path}")
    log_fn(f"Output: {output_path}")
    log_fn(f"Mode: {mode}")
    log_fn(f"Dry-run: {dry_run}")

    file_paths = collect_file_paths(input_path)

    if mode == 'content':
        if image_inference is None or text_inference is None:
            raise ValueError("image_inference and text_inference are required for content mode")

        image_files, text_files = separate_files_by_type(file_paths)

        text_tuples = []
        for fp in text_files:
            text_content = read_file_data(fp)
            if text_content is None:
                log_fn(f"Unsupported or unreadable text file format: {fp}")
                continue
            text_tuples.append((fp, text_content))

        data_images = process_image_files(image_files, image_inference, text_inference, log_fn=log_fn)
        data_texts = process_text_files(text_tuples, text_inference, log_fn=log_fn)

        renamed_files = set()
        processed_files = set()
        all_data = data_images + data_texts
        operations = compute_operations(all_data, output_path, renamed_files, processed_files)

    elif mode == 'date':
        operations = process_files_by_date(file_paths, output_path, dry_run=dry_run)

    elif mode == 'type':
        operations = process_files_by_type(file_paths, output_path, dry_run=dry_run)

    else:
        raise ValueError(f"Invalid mode: {mode}")

    if dry_run:
        preview_file = save_dry_run_preview(run_paths, input_path, output_path, mode, operations, time.time())
        log_fn(f"Dry-run preview saved to: {preview_file}")
        return {
            'operations': operations,
            'dry_run_preview': preview_file,
            'run_paths': run_paths,
            'log_fn': log_fn,
        }

    os.makedirs(output_path, exist_ok=True)
    execute_operations(operations, dry_run=False, log_fn=log_fn)
    manifest_file = save_manifest(run_paths, operations, input_path, output_path, mode)
    log_fn(f"Manifest saved to: {manifest_file}")
    log_fn("The files have been organized successfully.")

    return {
        'operations': operations,
        'manifest_file': manifest_file,
        'run_paths': run_paths,
        'log_fn': log_fn,
    }
