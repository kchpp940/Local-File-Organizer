import os

from config import Config, VALID_DUPLICATE_STRATEGIES


def get_yes_no(prompt: str) -> bool:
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


def get_silent_mode_prompt() -> bool:
    print("-" * 50)
    print("**NOTE: Silent mode logs all outputs to a text file instead of displaying them in the terminal.")
    return get_yes_no("Would you like to enable silent mode? (yes/no): ")


def get_duplicate_strategy_prompt() -> str:
    while True:
        print("\nPlease choose the strategy for handling duplicate files:")
        print("1. Keep all duplicates (rename with numeric suffix) - keep_all")
        print("2. Skip duplicates - skip_duplicates")
        print("3. Move duplicates to '_duplicates' folder - move_to_duplicates")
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


def get_profile_prompt(config: Config) -> str:
    profiles = config.list_profiles()
    if len(profiles) <= 1:
        return config.current_profile

    print("\nAvailable profiles:")
    for i, profile in enumerate(profiles, 1):
        p = config.get_profile(profile)
        mode = p.get('mode', 'type')
        strategy = p.get('duplicate_strategy', 'keep_all')
        print(f"  {i}. {profile} (mode={mode}, strategy={strategy})")

    while True:
        response = input(f"Select a profile (1-{len(profiles)}, or press Enter for default '{config.current_profile}'): ").strip()
        if response == '/exit':
            print("Exiting program.")
            exit()
        elif not response:
            return config.current_profile
        elif response.isdigit():
            idx = int(response) - 1
            if 0 <= idx < len(profiles):
                return profiles[idx]
        print(f"Invalid selection. Please enter 1-{len(profiles)} or press Enter.")


def get_mode_prompt() -> str:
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


def get_input_path_prompt() -> str:
    while True:
        path = input("Enter the path of the directory you want to organize: ").strip()
        if os.path.exists(path):
            return path
        print(f"Input path '{path}' does not exist. Please enter a valid path.")


def get_output_path_prompt(default_path: str) -> str:
    prompt = f"Enter the path to store organized files and folders (press Enter to use '{default_path}'): "
    response = input(prompt).strip()
    return response if response else default_path


def gather_interactive_overrides(config: Config, input_path: str) -> tuple[str, dict]:
    """Gather all interactive overrides at once.

    Returns:
        tuple: (profile_name, overrides_dict)
    """
    overrides = {}

    overrides['silent_mode'] = get_silent_mode_prompt()
    overrides['duplicate_strategy'] = get_duplicate_strategy_prompt()
    profile_name = get_profile_prompt(config)

    default_output = os.path.join(os.path.dirname(input_path), 'organized_folder')
    output_path = get_output_path_prompt(default_output)
    if output_path:
        overrides['output_path'] = output_path

    overrides['mode'] = get_mode_prompt()

    return profile_name, overrides
