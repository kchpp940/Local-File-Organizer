import os
import sys
import time

from config import ResolvedConfig
from file_utils import (
    display_directory_tree,
    collect_file_paths,
    separate_files_by_type,
    read_file_data
)
from data_processing_common import (
    compute_operations,
    execute_operations,
    process_files_by_date,
    process_files_by_type,
)
from text_data_processing import process_text_files
from image_data_processing import process_image_files


image_inference = None
text_inference = None


def _initialize_models():
    global image_inference, text_inference
    if image_inference is not None and text_inference is not None:
        return
    from output_filter import filter_specific_output
    from nexa.gguf import NexaVLMInference, NexaTextInference

    model_path = "llava-v1.6-vicuna-7b:q4_0"
    model_path_text = "Llama3.2-3B-Instruct:q3_K_M"

    with filter_specific_output():
        image_inference = NexaVLMInference(
            model_path=model_path,
            local_path=None,
            stop_words=[],
            temperature=0.3,
            max_new_tokens=3000,
            top_k=3,
            top_p=0.2,
            profiling=False
        )
        text_inference = NexaTextInference(
            model_path=model_path_text,
            local_path=None,
            stop_words=[],
            temperature=0.5,
            max_new_tokens=3000,
            top_k=3,
            top_p=0.3,
            profiling=False
        )
    print("**----------------------------------------------**")
    print("**       Image inference model initialized      **")
    print("**       Text inference model initialized       **")
    print("**----------------------------------------------**")


def output_message(message: str, config: ResolvedConfig) -> None:
    if config.silent_mode:
        if config.log_file:
            with open(config.log_file, 'a') as f:
                f.write(message + '\n')
    else:
        print(message)


def simulate_directory_tree(operations, base_path):
    tree = {}
    for op in operations:
        rel_path = os.path.relpath(op['destination'], base_path)
        parts = rel_path.split(os.sep)
        current_level = tree
        for part in parts:
            if part not in current_level:
                current_level[part] = {}
            current_level = current_level[part]
    return tree


def print_simulated_tree(tree, prefix=''):
    pointers = ['├── '] * (len(tree) - 1) + ['└── '] if tree else []
    for pointer, key in zip(pointers, tree):
        print(prefix + pointer + key)
        if tree[key]:
            extension = '│   ' if pointer == '├── ' else '    '
            print_simulated_tree(tree[key], prefix + extension)


def organize_files(runtime_config: ResolvedConfig, input_path: str) -> int:
    """Execute file organization with a single ResolvedConfig.

    Unified entry point used by both CLI and interactive modes.

    Args:
        runtime_config: Final immutable configuration
        input_path: Input directory to organize

    Returns:
        int: 0 on success, non-zero on failure
    """
    output_path = runtime_config.output_path

    output_message(f"Input path: {input_path}", runtime_config)
    output_message(f"Output path: {output_path}", runtime_config)
    output_message(f"Mode: {runtime_config.mode}", runtime_config)
    output_message(f"Duplicate strategy: {runtime_config.duplicate_strategy}", runtime_config)

    if not runtime_config.silent_mode:
        print("-" * 50)

    start_time = time.time()
    file_paths = collect_file_paths(input_path)
    end_time = time.time()

    output_message(f"Time taken to load file paths: {end_time - start_time:.2f} seconds", runtime_config)
    if not runtime_config.silent_mode:
        print("-" * 50)
        print("Directory tree before organizing:")
        display_directory_tree(input_path)
        print("*" * 50)

    mode = runtime_config.mode

    if mode == 'content':
        if not runtime_config.silent_mode:
            print("Checking if the model is already downloaded. If not, downloading it now.")
        _initialize_models()

        if not runtime_config.silent_mode:
            print("*" * 50)
            print("The file upload was successful. Processing may take a few minutes.")
            print("*" * 50)

        image_files, text_files = separate_files_by_type(file_paths, config=runtime_config)

        text_tuples = []
        for fp in text_files:
            text_content = read_file_data(fp)
            if text_content is None:
                output_message(f"Unsupported or unreadable text file format: {fp}", runtime_config)
                continue
            text_tuples.append((fp, text_content))

        data_images = process_image_files(image_files, image_inference, text_inference, config=runtime_config)
        data_texts = process_text_files(text_tuples, text_inference, config=runtime_config)

        renamed_files = set()
        processed_files = set()
        all_data = data_images + data_texts

        operations = compute_operations(
            all_data,
            output_path,
            renamed_files,
            processed_files,
            config=runtime_config
        )

    elif mode == 'date':
        operations = process_files_by_date(file_paths, output_path, config=runtime_config)

    elif mode == 'type':
        operations = process_files_by_type(file_paths, output_path, config=runtime_config)

    else:
        print(f"Error: Invalid mode '{mode}'", file=sys.stderr)
        return 1

    if not runtime_config.silent_mode:
        print("-" * 50)
        print("Proposed directory structure:")
        print(os.path.abspath(output_path))
        simulated_tree = simulate_directory_tree(operations, output_path)
        print_simulated_tree(simulated_tree)
        print("-" * 50)

    if runtime_config.dry_run:
        output_message("Dry run mode - no changes will be made", runtime_config)
        for op in operations[:5]:
            output_message(f"  Would: {op['source']} -> {op['destination']}", runtime_config)
        if len(operations) > 5:
            output_message(f"  ... and {len(operations) - 5} more operations", runtime_config)
        return 0

    os.makedirs(output_path, exist_ok=True)
    output_message("Performing file operations...", runtime_config)
    execute_operations(operations, config=runtime_config)
    output_message(f"Successfully organized {len(operations)} files", runtime_config)

    if not runtime_config.silent_mode:
        print("-" * 50)
        print("The files have been organized successfully.")
        print("-" * 50)

    return 0
