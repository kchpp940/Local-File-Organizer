import os
import time

from file_utils import (
    display_directory_tree,
    collect_file_paths,
    separate_files_by_type,
    read_file_data
)

from organizer import organize_files, make_log_fn

from output_filter import filter_specific_output
from path_manager import RunPaths
from nexa.gguf import NexaVLMInference, NexaTextInference

def ensure_nltk_data():
    import nltk
    nltk.download('stopwords', quiet=True)
    nltk.download('punkt', quiet=True)
    nltk.download('wordnet', quiet=True)

image_inference = None
text_inference = None

def initialize_models():
    global image_inference, text_inference
    if image_inference is None or text_inference is None:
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

def get_yes_no(prompt):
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

def log_message(message, silent_mode, run_paths: RunPaths):
    if silent_mode:
        log_file = run_paths.log_file()
        with open(log_file, 'a') as f:
            f.write(message + '\n')
    else:
        print(message)

def main():
    ensure_nltk_data()

    print("-" * 50)
    print("**NOTE: Silent mode logs all outputs to a text file instead of displaying them in the terminal.")
    silent_mode = get_yes_no("Would you like to enable silent mode? (yes/no): ")

    while True:
        if not silent_mode:
            print("-" * 50)

        input_path = input("Enter the path of the directory you want to organize: ").strip()
        while not os.path.exists(input_path):
            print(f"Input path {input_path} does not exist. Please enter a valid path.")
            input_path = input("Enter the path of the directory you want to organize: ").strip()

        if not silent_mode:
            print("-" * 50)
        output_path = input("Enter the path to store organized files and folders (press Enter to use 'organized_folder' in the input directory): ").strip()
        if not output_path:
            output_path = os.path.join(os.path.dirname(input_path), 'organized_folder')

        if not silent_mode:
            print("-" * 50)
            print("Directory tree before organizing:")
            display_directory_tree(input_path)
            print("*" * 50)

        while True:
            mode = get_mode_selection()

            if mode == 'content':
                if not silent_mode:
                    print("Checking if the model is already downloaded. If not, downloading it now.")
                initialize_models()

                if not silent_mode:
                    print("*" * 50)
                    print("The file upload was successful. Processing may take a few minutes.")
                    print("*" * 50)

            result = organize_files(
                input_path=input_path,
                output_path=output_path,
                mode=mode,
                silent=silent_mode,
                dry_run=True,
                image_inference=image_inference,
                text_inference=text_inference,
            )

            run_paths = result['run_paths']
            log_fn = result['log_fn']
            operations = result['operations']

            print("-" * 50)
            if not silent_mode:
                print("Proposed directory structure:")
                print(os.path.abspath(output_path))
                simulated_tree = simulate_directory_tree(operations, output_path)
                print_simulated_tree(simulated_tree)
                print("-" * 50)

            log_fn(f"Dry-run preview saved to: {result['dry_run_preview']}")

            proceed = get_yes_no("Would you like to proceed with these changes? (yes/no): ")
            if proceed:
                result = organize_files(
                    input_path=input_path,
                    output_path=output_path,
                    mode=mode,
                    silent=silent_mode,
                    dry_run=False,
                    image_inference=image_inference,
                    text_inference=text_inference,
                    log_fn=log_fn,
                    run_paths=run_paths,
                )

                if silent_mode:
                    log_file = result['run_paths'].log_file()
                    with open(log_file, 'a') as f:
                        f.write("-" * 50 + '\nThe files have been organized successfully.\n' + "-" * 50 + '\n')
                else:
                    print("-" * 50)
                    print("The files have been organized successfully.")
                    print("-" * 50)
                break
            else:
                another_sort = get_yes_no("Would you like to choose another sorting method? (yes/no): ")
                if another_sort:
                    continue
                else:
                    print("Operation canceled by the user.")
                    break

        another_directory = get_yes_no("Would you like to organize another directory? (yes/no): ")
        if not another_directory:
            break


if __name__ == '__main__':
    main()
