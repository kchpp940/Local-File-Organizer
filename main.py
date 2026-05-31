import os
import time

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

from profile_manager import (
    get_file_type_rules,
    get_extension_to_folder_map,
    get_content_category_for_extension,
    get_profile_names,
    get_profile,
    save_profile,
    delete_profile,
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


def get_profile_selection():
    """Prompt the user to select or manage profiles."""
    while True:
        profile_names = get_profile_names()
        print("\n" + "-" * 50)
        print("Available Profiles:")
        for i, name in enumerate(profile_names, 1):
            print(f"{i}. {name}")
        print(f"{len(profile_names) + 1}. Create new profile")
        print(f"{len(profile_names) + 2}. Delete a profile")
        print("-" * 50)

        response = input(f"Select a profile (1-{len(profile_names) + 2}), or press Enter for 'default': ").strip()

        if response == '/exit':
            print("Exiting program.")
            exit()
        elif response == '':
            return 'default'
        elif response.isdigit():
            idx = int(response) - 1
            if 0 <= idx < len(profile_names):
                return profile_names[idx]
            elif idx == len(profile_names):
                return create_new_profile()
            elif idx == len(profile_names) + 1:
                delete_existing_profile()
                continue
            else:
                print("Invalid selection.")
        else:
            if response in profile_names:
                return response
            else:
                print(f"Profile '{response}' not found.")


def create_new_profile():
    """Create a new profile."""
    while True:
        name = input("Enter new profile name (or '/cancel' to cancel): ").strip()
        if name == '/cancel':
            return 'default'
        if name == '/exit':
            print("Exiting program.")
            exit()
        if not name:
            print("Profile name cannot be empty.")
            continue

        existing = get_profile_names()
        if name in existing:
            overwrite = get_yes_no(f"Profile '{name}' already exists. Overwrite? (yes/no): ")
            if not overwrite:
                continue

        default_profile = get_profile('default')
        new_profile = dict(default_profile)
        new_profile['name'] = name
        save_profile(name, new_profile)
        print(f"Profile '{name}' created successfully.")
        return name


def delete_existing_profile():
    """Delete an existing profile."""
    profile_names = [p for p in get_profile_names() if p != 'default']
    if not profile_names:
        print("No profiles available to delete (default profile cannot be deleted).")
        return

    print("\nProfiles available for deletion:")
    for i, name in enumerate(profile_names, 1):
        print(f"{i}. {name}")

    response = input("Enter number of profile to delete (or '/cancel' to cancel): ").strip()
    if response == '/cancel':
        return
    if response.isdigit():
        idx = int(response) - 1
        if 0 <= idx < len(profile_names):
            name = profile_names[idx]
            confirm = get_yes_no(f"Are you sure you want to delete profile '{name}'? (yes/no): ")
            if confirm:
                delete_profile(name)
                print(f"Profile '{name}' deleted.")
        else:
            print("Invalid selection.")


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

        # Load file_type_rules via profile_manager from active_profile
        profile_name = get_profile_selection()
        active_profile = get_profile(profile_name)
        if not silent_mode:
            print(f"Using profile: {profile_name}")
        file_type_rules = get_file_type_rules(profile_name)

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

                # Use file_type_rules from active_profile
                ext_to_folder = get_extension_to_folder_map(file_type_rules)

                # Prepare to collect link type statistics
                link_type_counts = {'hardlink': 0, 'symlink': 0}

                # Separate files by type using active_profile rules
                image_files, text_files = separate_files_by_type(file_paths, file_type_rules)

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

                # Combine AI-processed data
                all_data = data_images + data_texts

                # Track which files have been processed by AI
                ai_processed_files = set(d['file_path'] for d in all_data)

                # Process remaining files using type configuration from active_profile
                type_based_data = []
                for fp in file_paths:
                    if fp in ai_processed_files:
                        continue
                    if os.path.basename(fp).startswith('.'):
                        continue

                    ext = os.path.splitext(fp)[1].lower()
                    if ext in ext_to_folder:
                        content_category = get_content_category_for_extension(ext, file_type_rules)
                        filename = os.path.splitext(os.path.basename(fp))[0]
                        type_based_data.append({
                            'file_path': fp,
                            'foldername': content_category,
                            'filename': filename,
                            'description': f'Type-based classification: {content_category}'
                        })
                    else:
                        type_based_data.append({
                            'file_path': fp,
                            'foldername': 'others',
                            'filename': os.path.splitext(os.path.basename(fp))[0],
                            'description': 'Unclassified file'
                        })

                all_data = all_data + type_based_data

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
                # Process files by type using active_profile['file_type_rules']
                operations = process_files_by_type(file_paths, output_path, file_type_rules, dry_run=False, silent=silent_mode, log_file=log_file)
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
                execute_operations(
                    operations,
                    dry_run=False,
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
