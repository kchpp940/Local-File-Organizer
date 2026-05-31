import os
import time
import copy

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

from output_filter import filter_specific_output
from nexa.gguf import NexaVLMInference, NexaTextInference

from profile_manager import (
    list_profiles,
    get_profile,
    save_profile,
    delete_profile,
    apply_profile,
    get_default_profile,
    build_profile_payload,
    save_profile_from_payload,
    ValidationError,
)

image_inference = None
text_inference = None


def ensure_nltk_data():
    import nltk
    nltk.download('stopwords', quiet=True)
    nltk.download('punkt', quiet=True)
    nltk.download('wordnet', quiet=True)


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


def prompt_save_profile(active_profile):
    save = get_yes_no("\nWould you like to save these settings as a profile for future use? (yes/no): ")
    if not save:
        return

    while True:
        name = input("Enter a name for this profile: ").strip()
        if not name:
            print("Profile name cannot be empty.")
            continue

        existing = get_profile(name)
        if existing:
            overwrite = get_yes_no(f"Profile '{name}' already exists. Overwrite? (yes/no): ")
            if not overwrite:
                continue

        try:
            save_profile_from_payload(name, active_profile, overwrite=True)
            print(f"\nProfile '{name}' saved successfully!")
            break
        except ValidationError as e:
            print(f"Error saving profile: {e}")


def prompt_load_profile():
    profiles = list_profiles()
    if not profiles:
        return None, None

    print("\nSaved profiles:")
    for i, name in enumerate(profiles, 1):
        print(f"  {i}. {name}")

    while True:
        choice = input("\nEnter profile number to load (or press Enter to skip): ").strip()
        if not choice:
            return None, None
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(profiles):
                name = profiles[idx]
                return name, get_profile(name)
            else:
                print("Invalid number.")
        except ValueError:
            print("Please enter a valid number.")


def display_profile_summary(profile):
    mode_names = {'content': 'By Content', 'date': 'By Date', 'type': 'By Type'}
    print(f"  Mode: {mode_names.get(profile['mode'], profile['mode'])}")
    print(f"  Output path: {profile['output_path'] or 'Default (organized_folder in input directory)'}")
    print(f"  Silent mode: {'Enabled' if profile['silent_mode'] else 'Disabled'}")


def profile_intro_menu():
    print("\n" + "=" * 50)
    print("         FILE ORGANIZER")
    print("=" * 50)
    profiles = list_profiles()

    print("\n1. Start with saved profile")
    print("2. Manual configuration")
    if profiles:
        print(f"   ({len(profiles)} saved profile{'s' if len(profiles) > 1 else ''} available)")
    print("3. Manage profiles (view/delete)")
    print("4. Exit")

    while True:
        choice = input("\nEnter your choice (1-4): ").strip()
        if choice == '1':
            if not profiles:
                print("\nNo saved profiles. Starting manual configuration.")
                return None, None
            name, profile = prompt_load_profile()
            if profile:
                print(f"\nLoaded profile: {name}")
                display_profile_summary(profile)
                return name, profile
            return None, None
        elif choice == '2':
            return None, None
        elif choice == '3':
            manage_profiles_menu()
            profiles = list_profiles()
        elif choice == '4':
            print("Exiting program.")
            exit()
        else:
            print("Invalid choice. Please enter 1-4.")


def manage_profiles_menu():
    while True:
        print("\n" + "-" * 50)
        print("         MANAGE PROFILES")
        print("-" * 50)
        profiles = list_profiles()

        if not profiles:
            print("\nNo saved profiles.")
        else:
            print("\nSaved profiles:")
            for i, name in enumerate(profiles, 1):
                print(f"  {i}. {name}")

        print("\n1. View profile details")
        print("2. Delete profile")
        print("3. Back to main menu")

        choice = input("\nEnter choice (1-3): ").strip()

        if choice == '1':
            if not profiles:
                continue
            try:
                idx = int(input("Profile number to view: ")) - 1
                if 0 <= idx < len(profiles):
                    profile = get_profile(profiles[idx])
                    print("-" * 50)
                    print(f"Profile: {profile['name']}")
                    print("-" * 50)
                    display_profile_summary(profile)
                    print("  File type rules:")
                    rules = profile['file_type_rules']
                    print(f"    Image extensions: {', '.join(rules['image_extensions'])}")
                    print(f"    Text extensions: {', '.join(rules['text_extensions'])}")
                    print("-" * 50)
                else:
                    print("Invalid number.")
            except ValueError:
                print("Please enter a valid number.")

        elif choice == '2':
            if not profiles:
                continue
            try:
                idx = int(input("Profile number to delete: ")) - 1
                if 0 <= idx < len(profiles):
                    name = profiles[idx]
                    if get_yes_no(f"Delete profile '{name}'? (yes/no): "):
                        if delete_profile(name):
                            print(f"Profile '{name}' deleted.")
                else:
                    print("Invalid number.")
            except ValueError:
                print("Please enter a valid number.")

        elif choice == '3':
            break

        else:
            print("Invalid choice. Please enter 1-3.")


def prompt_file_type_rules_quick():
    default = get_default_profile()['file_type_rules']
    if get_yes_no("\nUse default file type rules? (yes/no): "):
        return default

    rules = copy.deepcopy(default)

    print(f"\nCurrent image extensions: {', '.join(rules['image_extensions'])}")
    new_exts = input("Enter new image extensions (comma-separated, Enter to keep): ").strip()
    if new_exts:
        rules['image_extensions'] = [
            e.strip().lower() if e.strip().startswith('.') else '.' + e.strip().lower()
            for e in new_exts.split(',') if e.strip()
        ]

    print(f"\nCurrent text extensions: {', '.join(rules['text_extensions'])}")
    new_exts = input("Enter new text extensions (comma-separated, Enter to keep): ").strip()
    if new_exts:
        rules['text_extensions'] = [
            e.strip().lower() if e.strip().startswith('.') else '.' + e.strip().lower()
            for e in new_exts.split(',') if e.strip()
        ]

    return rules


def main():
    ensure_nltk_data()

    profile_name, loaded_profile = profile_intro_menu()

    active_profile = None
    is_loaded_profile = False

    if loaded_profile:
        active_profile = copy.deepcopy(loaded_profile)
        is_loaded_profile = True
        print(f"\nUsing profile: {profile_name}")
    else:
        active_profile = get_default_profile()

    dry_run = True

    if not is_loaded_profile:
        print("-" * 50)
        print("**NOTE: Silent mode logs all outputs to a text file instead of displaying them in the terminal.")
        silent_mode = get_yes_no("Would you like to enable silent mode? (yes/no): ")
        active_profile['silent_mode'] = silent_mode

    silent_mode = active_profile['silent_mode']

    if silent_mode:
        log_file = 'operation_log.txt'
    else:
        log_file = None

    while True:
        if not silent_mode:
            print("-" * 50)

        input_path = input("Enter the path of the directory you want to organize: ").strip()
        while not os.path.exists(input_path):
            message = f"Input path {input_path} does not exist. Please enter a valid path."
            if silent_mode:
                with open(log_file, 'a') as f:
                    f.write(message + '\n')
            else:
                print(message)
            input_path = input("Enter the path of the directory you want to organize: ").strip()

        message = f"Input path successfully uploaded: {input_path}"
        if silent_mode:
            with open(log_file, 'a') as f:
                f.write(message + '\n')
        else:
            print(message)
        if not silent_mode:
            print("-" * 50)

        if is_loaded_profile and active_profile['output_path']:
            output_path = active_profile['output_path']
            message = f"Output path from profile: {output_path}"
        else:
            output_path = input("Enter the path to store organized files and folders (press Enter to use 'organized_folder' in the input directory): ").strip()
            if not output_path:
                output_path = os.path.join(os.path.dirname(input_path), 'organized_folder')
            message = f"Output path successfully set to: {output_path}"
            if not is_loaded_profile:
                active_profile['output_path'] = output_path

        if silent_mode:
            with open(log_file, 'a') as f:
                f.write(message + '\n')
        else:
            print(message)
        if not silent_mode:
            print("-" * 50)

        if not is_loaded_profile:
            file_type_rules = prompt_file_type_rules_quick()
            active_profile['file_type_rules'] = file_type_rules
        else:
            file_type_rules = active_profile['file_type_rules']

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

        while True:
            if is_loaded_profile:
                mode = active_profile['mode']
                mode_name = {'content': 'By Content', 'date': 'By Date', 'type': 'By Type'}.get(mode, mode)
                print(f"Mode from profile: {mode_name}")
            else:
                mode = get_mode_selection()
                active_profile['mode'] = mode

            if mode == 'content':
                if not silent_mode:
                    print("Checking if the model is already downloaded. If not, downloading it now.")
                initialize_models()

                if not silent_mode:
                    print("*" * 50)
                    print("The file upload was successful. Processing may take a few minutes.")
                    print("*" * 50)

                link_type_counts = {'hardlink': 0, 'symlink': 0}

                image_files, text_files = separate_files_by_type(file_paths, file_type_rules)

                text_tuples = []
                for fp in text_files:
                    text_content = read_file_data(fp)
                    if text_content is None:
                        message = f"Unsupported or unreadable text file format: {fp}"
                        if silent_mode:
                            with open(log_file, 'a') as f:
                                f.write(message + '\n')
                        else:
                            print(message)
                        continue
                    text_tuples.append((fp, text_content))

                data_images = process_image_files(image_files, image_inference, text_inference, silent=silent_mode, log_file=log_file)
                data_texts = process_text_files(text_tuples, text_inference, silent=silent_mode, log_file=log_file)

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
                operations = process_files_by_date(file_paths, output_path, dry_run=False, silent=silent_mode, log_file=log_file)
            elif mode == 'type':
                operations = process_files_by_type(file_paths, output_path, dry_run=False, silent=silent_mode, log_file=log_file, file_type_rules=file_type_rules)
            else:
                print("Invalid mode selected.")
                return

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

            proceed = get_yes_no("Would you like to proceed with these changes? (yes/no): ")
            if proceed:
                os.makedirs(output_path, exist_ok=True)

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

                if not is_loaded_profile:
                    active_profile = build_profile_payload(
                        mode=active_profile['mode'],
                        output_path=active_profile['output_path'],
                        silent_mode=active_profile['silent_mode'],
                        file_type_rules=active_profile['file_type_rules']
                    )
                    prompt_save_profile(active_profile)

                break
            else:
                another_sort = get_yes_no("Would you like to choose another sorting method? (yes/no): ")
                if another_sort:
                    is_loaded_profile = False
                    continue
                else:
                    print("Operation canceled by the user.")
                    break

        another_directory = get_yes_no("Would you like to organize another directory? (yes/no): ")
        if not another_directory:
            break


if __name__ == '__main__':
    main()
