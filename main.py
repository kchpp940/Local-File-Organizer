import os
import time

from file_utils import (
    display_directory_tree,
    collect_file_paths,
    separate_files_by_type,
    read_file_data,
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

from output_filter import OutputManager
from nexa.gguf import NexaVLMInference, NexaTextInference

image_inference = None
text_inference = None
output_mgr = None


def ensure_nltk_data():
    import nltk
    nltk.download('stopwords', quiet=True)
    nltk.download('punkt', quiet=True)
    nltk.download('wordnet', quiet=True)


def initialize_models(om):
    global image_inference, text_inference
    if image_inference is not None and text_inference is not None:
        return

    model_path = "llava-v1.6-vicuna-7b:q4_0"
    model_path_text = "Llama3.2-3B-Instruct:q3_K_M"

    with om.suppress_output():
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

    om.log("**----------------------------------------------**")
    om.log("**       Image inference model initialized      **")
    om.log("**       Text inference model initialized       **")
    om.log("**----------------------------------------------**")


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
        output_mgr.log(prefix + pointer + key)
        if tree[key]:
            extension = '│   ' if pointer == '├── ' else '    '
            print_simulated_tree(tree[key], prefix + extension)


def get_yes_no(om, prompt):
    while True:
        response = om.user_input(prompt).strip().lower()
        if response in ('yes', 'y'):
            return True
        elif response in ('no', 'n'):
            return False
        elif response == '/exit':
            om.user_prompt("Exiting program.")
            exit()
        else:
            om.user_prompt("Please enter 'yes' or 'no'. To exit, type '/exit'.")


def get_mode_selection(om):
    while True:
        om.user_prompt("Please choose the mode to organize your files:")
        om.user_prompt("1. By Content")
        om.user_prompt("2. By Date")
        om.user_prompt("3. By Type")
        response = om.user_input("Enter 1, 2, or 3 (or type '/exit' to exit): ").strip()
        if response == '/exit':
            om.user_prompt("Exiting program.")
            exit()
        elif response == '1':
            return 'content'
        elif response == '2':
            return 'date'
        elif response == '3':
            return 'type'
        else:
            om.user_prompt("Invalid selection. Please enter 1, 2, or 3. To exit, type '/exit'.")


def main():
    global output_mgr

    dry_run = True

    output_mgr.user_prompt("-" * 50)
    output_mgr.user_prompt("**NOTE: Silent mode logs all outputs to a text file instead of displaying them in the terminal.")
    silent_mode = get_yes_no(output_mgr, "Would you like to enable silent mode? (yes/no): ")

    if silent_mode:
        log_file = 'operation_log.txt'
    else:
        log_file = None

    output_mgr = OutputManager(silent=silent_mode, log_file=log_file)

    with output_mgr.suppress_output():
        ensure_nltk_data()

    while True:
        output_mgr.separator()

        input_path = output_mgr.user_input("Enter the path of the directory you want to organize: ").strip()
        while not os.path.exists(input_path):
            output_mgr.user_prompt(f"Input path {input_path} does not exist. Please enter a valid path.")
            input_path = output_mgr.user_input("Enter the path of the directory you want to organize: ").strip()

        output_mgr.log(f"Input path successfully uploaded: {input_path}")
        output_mgr.separator()

        output_path = output_mgr.user_input("Enter the path to store organized files and folders (press Enter to use 'organized_folder' in the input directory): ").strip()
        if not output_path:
            output_path = os.path.join(os.path.dirname(input_path), 'organized_folder')

        output_mgr.log(f"Output path successfully set to: {output_path}")
        output_mgr.separator()

        start_time = time.time()
        file_paths = collect_file_paths(input_path)
        end_time = time.time()

        output_mgr.log(f"Time taken to load file paths: {end_time - start_time:.2f} seconds")
        output_mgr.separator()

        if not output_mgr.silent:
            output_mgr.log("Directory tree before organizing:")
            display_directory_tree(input_path, output_mgr=output_mgr)
            output_mgr.log("*" * 50)

        while True:
            mode = get_mode_selection(output_mgr)

            if mode == 'content':
                output_mgr.log("Checking if the model is already downloaded. If not, downloading it now.")
                initialize_models(output_mgr)

                output_mgr.log("*" * 50)
                output_mgr.log("The file upload was successful. Processing may take a few minutes.")
                output_mgr.log("*" * 50)

                link_type_counts = {'hardlink': 0, 'symlink': 0}

                image_files, text_files = separate_files_by_type(file_paths)

                text_tuples = []
                for fp in text_files:
                    text_content = read_file_data(fp, output_mgr=output_mgr)
                    if text_content is None:
                        output_mgr.error(f"Unsupported or unreadable text file format: {fp}")
                        continue
                    text_tuples.append((fp, text_content))

                data_images = process_image_files(image_files, image_inference, text_inference, output_mgr)
                data_texts = process_text_files(text_tuples, text_inference, output_mgr)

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
                operations = process_files_by_date(file_paths, output_path, dry_run=False, output_mgr=output_mgr)
            elif mode == 'type':
                operations = process_files_by_type(file_paths, output_path, dry_run=False, output_mgr=output_mgr)
            else:
                output_mgr.error("Invalid mode selected.")
                return

            output_mgr.separator()
            output_mgr.log("Proposed directory structure:")
            if not output_mgr.silent:
                output_mgr.log(os.path.abspath(output_path))
                simulated_tree = simulate_directory_tree(operations, output_path)
                print_simulated_tree(simulated_tree)
                output_mgr.separator()

            proceed = get_yes_no(output_mgr, "Would you like to proceed with these changes? (yes/no): ")
            if proceed:
                os.makedirs(output_path, exist_ok=True)

                output_mgr.log("Performing file operations...")
                execute_operations(
                    operations,
                    dry_run=False,
                    output_mgr=output_mgr
                )

                output_mgr.log("-" * 50)
                output_mgr.log("The files have been organized successfully.")
                output_mgr.log("-" * 50)
                break
            else:
                another_sort = get_yes_no(output_mgr, "Would you like to choose another sorting method? (yes/no): ")
                if another_sort:
                    continue
                else:
                    output_mgr.log("Operation canceled by the user.")
                    break

        another_directory = get_yes_no(output_mgr, "Would you like to organize another directory? (yes/no): ")
        if not another_directory:
            break


if __name__ == '__main__':
    output_mgr = OutputManager()
    main()
