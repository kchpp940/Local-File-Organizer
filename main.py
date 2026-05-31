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

from output_manager import OutputManager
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

def initialize_models(output_manager=None):
    """Initialize the models if they haven't been initialized yet."""
    om = output_manager or OutputManager()
    global image_inference, text_inference
    if image_inference is None or text_inference is None:
        model_path = "llava-v1.6-vicuna-7b:q4_0"
        model_path_text = "Llama3.2-3B-Instruct:q3_K_M"

        with om.filter_output():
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
        om.model_init_output()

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

def print_simulated_tree(tree, output_manager, prefix=''):
    """Print the simulated directory tree."""
    pointers = ['├── '] * (len(tree) - 1) + ['└── '] if tree else []
    for pointer, key in zip(pointers, tree):
        output_manager.print(prefix + pointer + key)
        if tree[key]:
            extension = '│   ' if pointer == '├── ' else '    '
            print_simulated_tree(tree[key], output_manager, prefix + extension)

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

def main():
    ensure_nltk_data()

    dry_run = True

    print("-" * 50)
    print("**NOTE: Silent mode logs all outputs to a text file instead of displaying them in the terminal.")
    silent_mode = get_yes_no("Would you like to enable silent mode? (yes/no): ")
    log_file = 'operation_log.txt' if silent_mode else None

    output_manager = OutputManager(silent=silent_mode, log_file=log_file, dry_run=dry_run)

    while True:
        if not silent_mode:
            output_manager.separator()

        input_path = input("Enter the path of the directory you want to organize: ").strip()
        while not os.path.exists(input_path):
            output_manager.error(f"Input path {input_path} does not exist. Please enter a valid path.")
            input_path = input("Enter the path of the directory you want to organize: ").strip()

        output_manager.info(f"Input path successfully uploaded: {input_path}")
        if not silent_mode:
            output_manager.separator()

        output_path = input("Enter the path to store organized files and folders (press Enter to use 'organized_folder' in the input directory): ").strip()
        if not output_path:
            output_path = os.path.join(os.path.dirname(input_path), 'organized_folder')

        output_manager.info(f"Output path successfully set to: {output_path}")
        if not silent_mode:
            output_manager.separator()

        start_time = time.time()
        file_paths = collect_file_paths(input_path)
        end_time = time.time()

        output_manager.info(f"Time taken to load file paths: {end_time - start_time:.2f} seconds")
        if not silent_mode:
            output_manager.separator()
            output_manager.info("Directory tree before organizing:")
            display_directory_tree(input_path, output_manager=output_manager)

            output_manager.separator('*')

        while True:
            mode = get_mode_selection()

            if mode == 'content':
                if not silent_mode:
                    output_manager.info("Checking if the model is already downloaded. If not, downloading it now.")
                initialize_models(output_manager=output_manager)

                if not silent_mode:
                    output_manager.separator('*')
                    output_manager.info("The file upload was successful. Processing may take a few minutes.")
                    output_manager.separator('*')

                link_type_counts = {'hardlink': 0, 'symlink': 0}

                image_files, text_files = separate_files_by_type(file_paths)

                text_tuples = []
                for fp in text_files:
                    text_content = read_file_data(fp, output_manager=output_manager)
                    if text_content is None:
                        output_manager.warning(f"Unsupported or unreadable text file format: {fp}")
                        continue
                    text_tuples.append((fp, text_content))

                data_images = process_image_files(image_files, image_inference, text_inference, output_manager=output_manager)
                data_texts = process_text_files(text_tuples, text_inference, output_manager=output_manager)

                renamed_files = set()
                processed_files = set()

                all_data = data_images + data_texts

                operations = compute_operations(
                    all_data,
                    output_path,
                    renamed_files,
                    processed_files
                )

            elif mode == 'date':
                operations = process_files_by_date(file_paths, output_path, output_manager=output_manager)
            elif mode == 'type':
                operations = process_files_by_type(file_paths, output_path, output_manager=output_manager)
            else:
                output_manager.error("Invalid mode selected.")
                return

            output_manager.separator()
            output_manager.info("Proposed directory structure:")
            if not silent_mode:
                output_manager.print(os.path.abspath(output_path))
                simulated_tree = simulate_directory_tree(operations, output_path)
                print_simulated_tree(simulated_tree, output_manager)
            output_manager.separator()

            proceed = get_yes_no("Would you like to proceed with these changes? (yes/no): ")
            if proceed:
                os.makedirs(output_path, exist_ok=True)

                output_manager.info("Performing file operations...")
                execute_operations(operations, output_manager=output_manager)

                output_manager.separator()
                output_manager.success("The files have been organized successfully.")
                output_manager.separator()
                break
            else:
                another_sort = get_yes_no("Would you like to choose another sorting method? (yes/no): ")
                if another_sort:
                    continue
                else:
                    output_manager.info("Operation canceled by the user.")
                    break

        another_directory = get_yes_no("Would you like to organize another directory? (yes/no): ")
        if not another_directory:
            break


if __name__ == '__main__':
    main()
