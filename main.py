import os
import time

from file_utils import (
    display_directory_tree,
    collect_file_paths,
    separate_files_by_type,
    read_file_data,
    find_duplicate_files
)

from data_processing_common import (
    DuplicatePlan,
    build_duplicate_plan,
    log_duplicate_plan,
    apply_duplicate_plan,
    compute_operations,
    execute_operations,
    process_files_by_date,
    process_files_by_type,
)

from rollback_manager import (
    build_execution_result,
    create_manifest,
    rollback,
    print_summary,
)

from text_data_processing import (
    process_text_files
)

from image_data_processing import (
    process_image_files
)

from output_filter import filter_specific_output  # Import the context manager
from nexa.gguf import NexaVLMInference, NexaTextInference  # Import model classes

def ensure_nltk_data():
    """Ensure that NLTK data is downloaded efficiently and quietly."""
    import nltk
    nltk.download('stopwords', quiet=True)
    nltk.download('punkt', quiet=True)
    nltk.download('wordnet', quiet=True)

# Initialize models
image_inference = None
text_inference = None

def initialize_models():
    """Initialize the models if they haven't been initialized yet."""
    global image_inference, text_inference
    if image_inference is None or text_inference is None:
        # Initialize the models
        model_path = "llava-v1.6-vicuna-7b:q4_0"
        model_path_text = "Llama3.2-3B-Instruct:q3_K_M"

        # Use the filter_specific_output context manager
        with filter_specific_output():
            # Initialize the image inference model
            image_inference = NexaVLMInference(
                model_path=model_path,
                local_path=None,
                stop_words=[],
                temperature=0.3,
                max_new_tokens=3000,
                top_k=3,
                top_p=0.2,
                profiling=False
                # add n_ctx if out of context window usage: n_ctx=2048
            )

            # Initialize the text inference model
            text_inference = NexaTextInference(
                model_path=model_path_text,
                local_path=None,
                stop_words=[],
                temperature=0.5,
                max_new_tokens=3000,  # Adjust as needed
                top_k=3,
                top_p=0.3,
                profiling=False
                # add n_ctx if out of context window usage: n_ctx=2048

            )
        print("**----------------------------------------------**")
        print("**       Image inference model initialized      **")
        print("**       Text inference model initialized       **")
        print("**----------------------------------------------**")

def simulate_directory_tree(operations, base_path):
    """Simulate the directory tree based on the proposed operations."""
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
    """Print the simulated directory tree."""
    pointers = ['├── '] * (len(tree) - 1) + ['└── '] if tree else []
    for pointer, key in zip(pointers, tree):
        print(prefix + pointer + key)
        if tree[key]:  # If there are subdirectories or files
            extension = '│   ' if pointer == '├── ' else '    '
            print_simulated_tree(tree[key], prefix + extension)

def get_yes_no(prompt):
    """Prompt the user for a yes/no response."""
    while True:
        response = input(prompt).strip().lower()
        if response in ('yes', 'y'):
            return True
        elif response in ('no', 'n'):
            return False
        elif response == '/exit':
            print("Exiting program.")
            exit()
        else:
            print("Please enter 'yes' or 'no'. To exit, type '/exit'.")

def get_mode_selection():
    """Prompt the user to select a mode."""
    while True:
        print("Please choose the mode to organize your files:")
        print("1. By Content")
        print("2. By Date")
        print("3. By Type")
        response = input("Enter 1, 2, or 3 (or type '/exit' to exit): ").strip()
        if response == '/exit':
            print("Exiting program.")
            exit()
        elif response == '1':
            return 'content'
        elif response == '2':
            return 'date'
        elif response == '3':
            return 'type'
        else:
            print("Invalid selection. Please enter 1, 2, or 3. To exit, type '/exit'.")

def get_duplicate_strategy_selection():
    """Prompt the user to select a duplicate file handling strategy."""
    while True:
        print("\nPlease choose how to handle duplicate files:")
        print("1. Keep all files")
        print("2. Skip duplicates (keep only one copy)")
        print("3. Move duplicates to 'duplicates' directory")
        response = input("Enter 1, 2, or 3 (or type '/exit' to exit): ").strip()
        if response == '/exit':
            print("Exiting program.")
            exit()
        elif response == '1':
            return 'keep_all'
        elif response == '2':
            return 'skip_duplicates'
        elif response == '3':
            return 'move_to_duplicates'
        else:
            print("Invalid selection. Please enter 1, 2, or 3. To exit, type '/exit'.")

def display_duplicate_summary(duplicates, silent=False, log_file=None):
    """Display a summary of duplicate files found."""
    if not duplicates:
        message = "No duplicate files found."
        if silent:
            if log_file:
                with open(log_file, 'a') as f:
                    f.write(message + '\n')
        else:
            print(message)
        return
    
    total_duplicates = sum(len(paths) - 1 for paths in duplicates.values())
    total_groups = len(duplicates)
    
    message = f"Found {total_duplicates} duplicate files in {total_groups} groups:"
    if silent:
        if log_file:
            with open(log_file, 'a') as f:
                f.write("-" * 50 + '\n')
                f.write(message + '\n')
                for file_hash, paths in duplicates.items():
                    f.write(f"  Group (hash: {file_hash[:12]}...): {len(paths)} files\n")
                f.write("-" * 50 + '\n')
    else:
        print("-" * 50)
        print(message)
        for file_hash, paths in duplicates.items():
            print(f"  Group (hash: {file_hash[:12]}...): {len(paths)} files")
            for path in paths:
                print(f"    - {path}")
        print("-" * 50)

def main():
    # Ensure NLTK data is downloaded efficiently and quietly
    ensure_nltk_data()

    # Start with dry run set to True
    dry_run = True

    # Display silent mode explanation before asking
    print("-" * 50)
    print("**NOTE: Silent mode logs all outputs to a text file instead of displaying them in the terminal.")
    silent_mode = get_yes_no("Would you like to enable silent mode? (yes/no): ")
    if silent_mode:
        log_file = 'operation_log.txt'
    else:
        log_file = None

    while True:
        # Paths configuration
        if not silent_mode:
            print("-" * 50)

        # Get input and output paths once per directory
        input_path = input("Enter the path of the directory you want to organize: ").strip()
        while not os.path.exists(input_path):
            message = f"Input path {input_path} does not exist. Please enter a valid path."
            if silent_mode:
                with open(log_file, 'a') as f:
                    f.write(message + '\n')
            else:
                print(message)
            input_path = input("Enter the path of the directory you want to organize: ").strip()

        # Confirm successful input path
        message = f"Input path successfully uploaded: {input_path}"
        if silent_mode:
            with open(log_file, 'a') as f:
                f.write(message + '\n')
        else:
            print(message)
        if not silent_mode:
            print("-" * 50)

        # Default output path is a folder named "organized_folder" in the same directory as the input path
        output_path = input("Enter the path to store organized files and folders (press Enter to use 'organized_folder' in the input directory): ").strip()
        if not output_path:
            # Get the parent directory of the input path and append 'organized_folder'
            output_path = os.path.join(os.path.dirname(input_path), 'organized_folder')

        # Confirm successful output path
        message = f"Output path successfully set to: {output_path}"
        if silent_mode:
            with open(log_file, 'a') as f:
                f.write(message + '\n')
        else:
            print(message)
        if not silent_mode:
            print("-" * 50)

        # Start processing files
        start_time = time.time()
        file_paths = collect_file_paths(input_path)
        end_time = time.time()

        message = f"Time taken to load file paths: {end_time - start_time:.2f} seconds"
        if silent_mode:
            with open(log_file, 'a') as f:
                f.write(message + '\n')
        else:
            print(message)
        if not silent_mode:
            print("-" * 50)
            print("Directory tree before organizing:")
            display_directory_tree(input_path)

            print("*" * 50)

        # Detect duplicate files
        if not silent_mode:
            print("Scanning for duplicate files...")
        start_time = time.time()
        duplicates = find_duplicate_files(file_paths)
        end_time = time.time()

        message = f"Time taken to scan duplicates: {end_time - start_time:.2f} seconds"
        if silent_mode:
            with open(log_file, 'a') as f:
                f.write(message + '\n')
        else:
            print(message)
        
        display_duplicate_summary(duplicates, silent=silent_mode, log_file=log_file)
        
        # Get duplicate handling strategy
        if duplicates:
            duplicate_strategy = get_duplicate_strategy_selection()
        else:
            duplicate_strategy = 'keep_all'
        
        # Build DuplicatePlan BEFORE any processing
        plan_map = build_duplicate_plan(file_paths, duplicates, duplicate_strategy)
        log_duplicate_plan(plan_map, silent=silent_mode, log_file=log_file)

        # Loop for selecting sorting methods
        while True:
            mode = get_mode_selection()

            if mode == 'content':
                # Proceed with content mode
                # Initialize models once
                if not silent_mode:
                    print("Checking if the model is already downloaded. If not, downloading it now.")
                initialize_models()

                if not silent_mode:
                    print("*" * 50)
                    print("The file upload was successful. Processing may take a few minutes.")
                    print("*" * 50)

                # Prepare to collect link type statistics
                link_type_counts = {'hardlink': 0, 'symlink': 0}

                # Separate files by type
                all_image_files, all_text_files = separate_files_by_type(file_paths)
                
                # Filter out files that should be skipped per DuplicatePlan
                image_files = []
                for fp in all_image_files:
                    plan = plan_map.get(fp)
                    if plan and plan.skip_processing:
                        if not silent_mode:
                            print(f"Skipping model inference for duplicate file: {os.path.basename(fp)}")
                        continue
                    image_files.append(fp)
                
                text_files = []
                for fp in all_text_files:
                    plan = plan_map.get(fp)
                    if plan and plan.skip_processing:
                        if not silent_mode:
                            print(f"Skipping model inference for duplicate file: {os.path.basename(fp)}")
                        continue
                    text_files.append(fp)

                # Prepare text tuples for processing
                text_tuples = []
                for fp in text_files:
                    # Use read_file_data to read the file content
                    text_content = read_file_data(fp)
                    if text_content is None:
                        message = f"Unsupported or unreadable text file format: {fp}"
                        if silent_mode:
                            with open(log_file, 'a') as f:
                                f.write(message + '\n')
                        else:
                            print(message)
                        continue  # Skip unsupported or unreadable files
                    text_tuples.append((fp, text_content))

                # Process files sequentially
                data_images = process_image_files(image_files, image_inference, text_inference, silent=silent_mode, log_file=log_file)
                data_texts = process_text_files(text_tuples, text_inference, silent=silent_mode, log_file=log_file)

                # Combine all data
                all_data = data_images + data_texts

                # Compute the operations
                renamed_files = set()
                processed_files = set()
                operations = compute_operations(
                    all_data,
                    output_path,
                    renamed_files,
                    processed_files,
                    plan_map=plan_map
                )
                
                # Apply duplicate plan (unified handling for all modes)
                operations = apply_duplicate_plan(
                    operations,
                    plan_map,
                    output_path,
                    renamed_files,
                    processed_files
                )

            elif mode == 'date':
                # Process files by date
                operations = process_files_by_date(
                    file_paths, 
                    output_path, 
                    plan_map=plan_map,
                    silent=silent_mode, 
                    log_file=log_file
                )
                
                # Apply duplicate plan (unified handling for all modes)
                operations = apply_duplicate_plan(
                    operations,
                    plan_map,
                    output_path
                )
            elif mode == 'type':
                # Process files by type
                operations = process_files_by_type(
                    file_paths, 
                    output_path, 
                    plan_map=plan_map,
                    silent=silent_mode, 
                    log_file=log_file
                )
                
                # Apply duplicate plan (unified handling for all modes)
                operations = apply_duplicate_plan(
                    operations,
                    plan_map,
                    output_path
                )
            else:
                print("Invalid mode selected.")
                return

            # Simulate and display the proposed directory tree
            print("-" * 50)
            message = "Proposed directory structure:"
            if silent_mode:
                with open(log_file, 'a') as f:
                    f.write(message + '\n')
            else:
                print(message)
                print(os.path.abspath(output_path))
                simulated_tree = simulate_directory_tree(operations, output_path)
                print_simulated_tree(simulated_tree)
                print("-" * 50)

            # Ask user if they want to proceed
            proceed = get_yes_no("Would you like to proceed with these changes? (yes/no): ")
            if proceed:
                # Create the output directory now
                os.makedirs(output_path, exist_ok=True)

                # Perform the actual file operations
                message = "Performing file operations..."
                if silent_mode:
                    with open(log_file, 'a') as f:
                        f.write(message + '\n')
                else:
                    print(message)
                op_results = execute_operations(
                    operations,
                    dry_run=False,
                    silent=silent_mode,
                    log_file=log_file
                )

                # Build execution result from operation results (pure aggregation, no plan_map needed)
                execution_result = build_execution_result(op_results)

                # Save manifest via rollback_manager
                manifest_path = create_manifest(
                    execution_result,
                    output_path,
                    silent=silent_mode,
                    log_file=log_file
                )

                # Print execution summary via rollback_manager
                print_summary(
                    execution_result,
                    silent=silent_mode,
                    log_file=log_file
                )

                message = "The files have been organized successfully."
                if silent_mode:
                    with open(log_file, 'a') as f:
                        f.write("-" * 50 + '\n' + message + '\n' + "-" * 50 + '\n')
                else:
                    print("-" * 50)
                    print(message)
                    print(f"Manifest saved to: {manifest_path}")
                    print("-" * 50)
                break  # Exit the sorting method loop after successful operation
            else:
                # Ask if the user wants to try another sorting method
                another_sort = get_yes_no("Would you like to choose another sorting method? (yes/no): ")
                if another_sort:
                    continue  # Loop back to mode selection
                else:
                    print("Operation canceled by the user.")
                    break  # Exit the sorting method loop

        # Ask if the user wants to organize another directory
        another_directory = get_yes_no("Would you like to organize another directory? (yes/no): ")
        if not another_directory:
            break  # Exit the main loop


if __name__ == '__main__':
    main()
