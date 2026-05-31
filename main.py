import os
import time
import sys
import argparse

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

from text_data_processing import (
    process_text_files
)

from image_data_processing import (
    process_image_files
)

from output_filter import filter_specific_output  # Import the context manager
from nexa.gguf import NexaVLMInference, NexaTextInference  # Import model classes

from rollback_manager import (
    create_manifest,
    save_manifest,
    list_manifests,
    load_manifest,
    execute_rollback,
    delete_manifest,
    clear_all_manifests,
    print_manifest_info,
    get_latest_manifest,
)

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

def run_interactive_mode():
    """Run the interactive file organization mode."""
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
                image_files, text_files = separate_files_by_type(file_paths)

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

                # Prepare for copying and renaming
                renamed_files = set()
                processed_files = set()

                # Combine all data
                all_data = data_images + data_texts

                # Compute the operations
                operations = compute_operations(
                    all_data,
                    output_path,
                    renamed_files,
                    processed_files
                )

            elif mode == 'date':
                # Process files by date
                operations = process_files_by_date(file_paths, output_path, dry_run=False, silent=silent_mode, log_file=log_file)
            elif mode == 'type':
                # Process files by type
                operations = process_files_by_type(file_paths, output_path, dry_run=False, silent=silent_mode, log_file=log_file)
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
                link_type_counts, execution_results, dirs_created_by_run = execute_operations(
                    operations,
                    dry_run=False,
                    silent=silent_mode,
                    log_file=log_file
                )

                manifest_id, manifest = create_manifest(
                    execution_results,
                    input_path,
                    output_path,
                    mode,
                    link_type_counts,
                    dirs_created_by_run,
                )
                manifest_path = save_manifest(manifest)

                message = "The files have been organized successfully."
                if silent_mode:
                    with open(log_file, 'a') as f:
                        f.write("-" * 50 + '\n' + message + '\n' + "-" * 50 + '\n')
                        f.write(f"Manifest saved to: {manifest_path}\n")
                        f.write(f"Manifest ID: {manifest_id}\n")
                        f.write(f"To rollback, run: python main.py rollback {manifest_id}\n")
                else:
                    print("-" * 50)
                    print(message)
                    print(f"Manifest saved to: {manifest_path}")
                    print(f"Manifest ID: {manifest_id}")
                    print(f"To rollback, run: python main.py rollback {manifest_id}")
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


def cmd_rollback(args):
    """Handle rollback command."""
    manifest_id = args.manifest_id
    if manifest_id == 'latest':
        latest = get_latest_manifest()
        if latest and not latest.get("is_rollback", False):
            manifest_id = latest["manifest_id"]
        else:
            print("No non-rollback manifest found.")
            return

    manifest = load_manifest(manifest_id)
    if not manifest:
        print(f"Manifest {manifest_id} not found.")
        return

    if manifest.get("is_rollback"):
        print(f"Manifest {manifest_id} is already a rollback operation, cannot rollback.")
        return

    print("Rollback preview:")
    print_manifest_info(manifest)

    if not args.dry_run:
        confirm = input("Are you sure you want to proceed with rollback? (yes/no): ").strip().lower()
        if confirm not in ('yes', 'y'):
            print("Rollback canceled.")
            return

    log_file = 'operation_log.txt' if args.silent else None

    success, message = execute_rollback(
        manifest_id,
        dry_run=args.dry_run,
        silent=args.silent,
        log_file=log_file
    )
    print(message)


def cmd_list(args):
    """Handle list command."""
    manifests = list_manifests(limit=args.limit)
    if not manifests:
        print("No manifests found.")
        return

    print(f"Found {len(manifests)} manifest(s):")
    print("-" * 100)
    print(f"{'ID':<22} {'Date':<20} {'Mode':<15} {'Ops':<5} {'Status':<20} {'Input Path'}")
    print("-" * 100)
    for m in manifests:
        mode_str = m.get('mode', 'unknown')
        if m.get('is_rollback', False):
            mode_str = f"[RB] " + mode_str
        rb_state = m.get('rollback_state', 'unknown')
        status_map = {
            'pending': 'Pending',
            'rolling_back': 'Rolling...',
            'rolled_back': 'Rolled Back',
            'rollback_failed': 'RB Failed',
            'unknown': 'Unknown',
        }
        status_str = status_map.get(rb_state, rb_state)
        manifest_id = m.get('manifest_id', 'unknown')
        timestamp = m.get('timestamp', '')
        op_count = m.get('operation_count', 0)
        input_path = m.get('input_path', '')
        print(f"{manifest_id:<22} {timestamp:<20} {mode_str:<15} {op_count:<5} {status_str:<20} {input_path}")
    print("-" * 100)


def cmd_show(args):
    """Handle show command."""
    manifest_id = args.manifest_id
    if manifest_id == 'latest':
        latest = get_latest_manifest()
        if latest:
            manifest_id = latest["manifest_id"]
        else:
            print("No manifests found.")
            return

    manifest = load_manifest(manifest_id)
    if not manifest:
        print(f"Manifest {manifest_id} not found.")
        return

    print_manifest_info(manifest)


def cmd_delete(args):
    """Handle delete command."""
    if args.all:
        confirm = input("Are you sure you want to delete ALL manifests? This cannot be undone. (yes/no): ").strip().lower()
        if confirm not in ('yes', 'y'):
            print("Delete canceled.")
            return
        success, message = clear_all_manifests()
        print(message)
    else:
        success, message = delete_manifest(args.manifest_id)
        print(message)


def main():
    parser = argparse.ArgumentParser(
        description="Local File Organizer - AI-powered file organization with rollback support."
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    subparsers.add_parser("organize", help="Run interactive organization (default)")

    rollback_parser = subparsers.add_parser("rollback", help="Rollback a previous organization")
    rollback_parser.add_argument("manifest_id", nargs="?", default="latest", help="Manifest ID to rollback, or 'latest' for the most recent")
    rollback_parser.add_argument("--dry-run", action="store_true", help="Preview rollback without making changes")
    rollback_parser.add_argument("--silent", action="store_true", help="Silent mode, log to file")

    list_parser = subparsers.add_parser("list", help="List all manifests")
    list_parser.add_argument("--limit", type=int, default=10, help="Maximum number of manifests to show (default: 10)")

    show_parser = subparsers.add_parser("show", help="Show details of a manifest")
    show_parser.add_argument("manifest_id", nargs="?", default="latest", help="Manifest ID to show, or 'latest' for the most recent")

    delete_parser = subparsers.add_parser("delete", help="Delete manifest(s)")
    delete_parser.add_argument("manifest_id", nargs="?", help="Manifest ID to delete")
    delete_parser.add_argument("--all", action="store_true", help="Delete all manifests")

    args = parser.parse_args()

    if args.command is None or args.command == "organize":
        run_interactive_mode()
    elif args.command == "rollback":
        cmd_rollback(args)
    elif args.command == "list":
        cmd_list(args)
    elif args.command == "show":
        cmd_show(args)
    elif args.command == "delete":
        cmd_delete(args)
    else:
        parser.print_help()


if __name__ == '__main__':
    main()
