import os
import sys


def get_yes_no(prompt):
    while True:
        response = input(prompt).strip().lower()
        if response in ('yes', 'y'):
            return True
        elif response in ('no', 'n'):
            return False
        elif response == '/exit':
            print("Exiting program.")
            sys.exit()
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
            sys.exit()
        elif response == '1':
            return 'content'
        elif response == '2':
            return 'date'
        elif response == '3':
            return 'type'
        else:
            print("Invalid selection. Please enter 1, 2, or 3. To exit, type '/exit'.")


def get_profile_selection():
    from app import profile_loader
    profiles = profile_loader.list_profile_names()
    if not profiles:
        return None

    print("-" * 50)
    print("Available profiles:")
    print("0. No profile (use default settings)")
    for i, name in enumerate(profiles, 1):
        profile = profile_loader.get_profile(name)
        mode = profile.get('mode', 'unknown')
        print(f"{i}. {name} (mode: {mode})")

    while True:
        response = input(f"Enter profile number (0-{len(profiles)}) or '/exit' to exit: ").strip()
        if response == '/exit':
            print("Exiting program.")
            sys.exit()
        elif response == '0':
            return None
        elif response.isdigit() and 1 <= int(response) <= len(profiles):
            return profiles[int(response) - 1]
        else:
            print(f"Invalid selection. Please enter 0-{len(profiles)}.")


def get_duplicate_strategy():
    while True:
        print("-" * 50)
        print("Please choose how to handle duplicate files:")
        print("1. Skip - Do not process duplicate files")
        print("2. Overwrite - Replace existing files")
        print("3. Rename - Add numeric suffix to new files (Recommended)")
        response = input("Enter 1, 2, or 3 (or type '/exit' to exit): ").strip()
        if response == '/exit':
            print("Exiting program.")
            sys.exit()
        elif response == '1':
            return 'skip'
        elif response == '2':
            return 'overwrite'
        elif response == '3':
            return 'rename'
        else:
            print("Invalid selection. Please enter 1, 2, or 3. To exit, type '/exit'.")


def get_silent_mode():
    print("-" * 50)
    print("**NOTE: Silent mode logs all outputs to a text file instead of displaying them in the terminal.")
    return get_yes_no("Would you like to enable silent mode? (yes/no): ")


def ask_rollback():
    return get_yes_no("Would you like to rollback the last operation? (yes/no): ")


def get_input_path(silent=False, log_file=None):
    def _log(message):
        if silent and log_file:
            with open(log_file, 'a') as f:
                f.write(message + '\n')
        else:
            print(message)

    if not silent:
        print("-" * 50)

    input_path = input("Enter the path of the directory you want to organize: ").strip()
    while not os.path.exists(input_path):
        message = f"Input path {input_path} does not exist. Please enter a valid path."
        _log(message)
        input_path = input("Enter the path of the directory you want to organize: ").strip()

    message = f"Input path successfully uploaded: {input_path}"
    _log(message)
    if not silent:
        print("-" * 50)
    return input_path


def get_output_path(input_path, silent=False, log_file=None):
    def _log(message):
        if silent and log_file:
            with open(log_file, 'a') as f:
                f.write(message + '\n')
        else:
            print(message)

    output_path = input("Enter the path to store organized files and folders (press Enter to use 'organized_folder' in the input directory): ").strip()
    if not output_path:
        output_path = os.path.join(os.path.dirname(input_path), 'organized_folder')

    message = f"Output path successfully set to: {output_path}"
    _log(message)
    if not silent:
        print("-" * 50)
    return output_path


def confirm_proceed():
    return get_yes_no("Would you like to proceed with these changes? (yes/no): ")


def try_another_mode():
    return get_yes_no("Would you like to choose another sorting method? (yes/no): ")


def organize_another_directory():
    return get_yes_no("Would you like to organize another directory? (yes/no): ")
