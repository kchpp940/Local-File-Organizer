import os
import time
import argparse
import sys
import json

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

from organize_flow import (
    rollback,
    run_organize_flow,
)

image_inference = None
text_inference = None


def ensure_nltk_data():
    """Ensure that NLTK data is downloaded efficiently and quietly."""
    import nltk
    nltk.download('stopwords', quiet=True)
    nltk.download('punkt', quiet=True)
    nltk.download('wordnet', quiet=True)


def initialize_models():
    """Initialize the models if they haven't been initialized yet."""
    global image_inference, text_inference
    if image_inference is None or text_inference is None:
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


def load_profile(profile_name=None):
    """Load profile configuration from profiles.json."""
    config_path = os.path.join(os.path.dirname(__file__), 'config', 'profiles.json')
    if os.path.exists(config_path):
        with open(config_path, 'r') as f:
            profiles = json.load(f)
        if profile_name and profile_name in profiles:
            return profiles[profile_name]
        elif profiles:
            return next(iter(profiles.values()))
    return None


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


def interactive_mode():
    """Run the program in interactive mode — only collects parameters, then calls run_organize_flow."""
    ensure_nltk_data()

    print("-" * 50)
    print("**NOTE: Silent mode logs all outputs to a text file instead of displaying them in the terminal.")
    silent_mode = get_yes_no("Would you like to enable silent mode? (yes/no): ")
    log_file = 'operation_log.txt' if silent_mode else None

    profile = None
    use_profile = get_yes_no("Would you like to use a profile from config/profiles.json? (yes/no): ")
    if use_profile:
        profile_name = input("Enter profile name (press Enter for default): ").strip()
        profile = load_profile(profile_name or None)
        if profile:
            print(f"Loaded profile: {profile.get('name', 'N/A')}")
        else:
            print("No profile found. Continuing without profile.")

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

        output_path = input("Enter the path to store organized files and folders (press Enter to use 'organized_folder' in the input directory): ").strip()
        if not output_path:
            output_path = os.path.join(os.path.dirname(input_path), 'organized_folder')

        message = f"Output path successfully set to: {output_path}"
        if silent_mode:
            with open(log_file, 'a') as f:
                f.write(message + '\n')
        else:
            print(message)
        if not silent_mode:
            print("-" * 50)

        if not silent_mode:
            print("Directory tree before organizing:")
            display_directory_tree(input_path)
            print("*" * 50)

        while True:
            mode = get_mode_selection()

            if mode == 'content':
                if not silent_mode:
                    print("Checking if the model is already downloaded. If not, downloading it now.")
                run_organize_flow(
                    input_path=input_path,
                    output_path=output_path,
                    mode=mode,
                    dry_run=True,
                    silent=silent_mode,
                    log_file=log_file,
                    profile=profile,
                )

                proceed = get_yes_no("Would you like to proceed with these changes? (yes/no): ")
                if not proceed:
                    another_sort = get_yes_no("Would you like to choose another sorting method? (yes/no): ")
                    if another_sort:
                        continue
                    else:
                        print("Operation canceled by the user.")
                        break

                run_organize_flow(
                    input_path=input_path,
                    output_path=output_path,
                    mode=mode,
                    dry_run=False,
                    silent=silent_mode,
                    log_file=log_file,
                    profile=profile,
                )

                message = "The files have been organized successfully."
                if silent_mode:
                    with open(log_file, 'a') as f:
                        f.write("-" * 50 + '\n' + message + '\n' + "-" * 50 + '\n')
                else:
                    print("-" * 50)
                    print(message)
                    print("-" * 50)
                break

            else:
                run_organize_flow(
                    input_path=input_path,
                    output_path=output_path,
                    mode=mode,
                    dry_run=True,
                    silent=silent_mode,
                    log_file=log_file,
                    profile=profile,
                )

                proceed = get_yes_no("Would you like to proceed with these changes? (yes/no): ")
                if proceed:
                    run_organize_flow(
                        input_path=input_path,
                        output_path=output_path,
                        mode=mode,
                        dry_run=False,
                        silent=silent_mode,
                        log_file=log_file,
                        profile=profile,
                    )

                    message = "The files have been organized successfully."
                    if silent_mode:
                        with open(log_file, 'a') as f:
                            f.write("-" * 50 + '\n' + message + '\n' + "-" * 50 + '\n')
                    else:
                        print("-" * 50)
                        print(message)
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


def main():
    parser = argparse.ArgumentParser(
        description='Local File Organizer - AI-powered file organization tool',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Batch mode examples:
  python main.py --input ./sample_data --output ./organized --mode type --dry-run
  python main.py -i ./sample_data -o ./organized -m date --silent
  python main.py -i ./docs -o ./sorted -m content --log-file batch_log.txt
  python main.py -i ./data -o ./result -m type --profile my_test_profile
  python main.py --rollback ./organized/.organize/manifest_latest.json

Interactive mode (no arguments):
  python main.py
        '''
    )

    parser.add_argument('-i', '--input', type=str, help='Input directory path to organize')
    parser.add_argument('-o', '--output', type=str, help='Output directory path for organized files')
    parser.add_argument('-m', '--mode', type=str, choices=['content', 'date', 'type'],
                        help='Organize mode: content (AI analysis), date (by modification date), type (by file type)')
    parser.add_argument('-p', '--profile', type=str, help='Profile name to use from config/profiles.json')
    parser.add_argument('--dry-run', action='store_true',
                        help='Dry run mode: preview only, no files modified, no manifest written')
    parser.add_argument('-s', '--silent', action='store_true',
                        help='Silent mode: suppress terminal output, log to file instead')
    parser.add_argument('-l', '--log-file', type=str, default='operation_log.txt',
                        help='Log file path (default: operation_log.txt, used with --silent)')
    parser.add_argument('--no-log', action='store_true',
                        help='Disable logging even in silent mode')
    parser.add_argument('--duplicate', type=str,
                        choices=['keep_all', 'skip_duplicates', 'move_to_duplicates'],
                        default=None,
                        help='Duplicate handling strategy (overrides profile setting)')
    parser.add_argument('--rollback', type=str, metavar='MANIFEST_FILE',
                        help='Rollback a previous operation using the specified manifest file')

    args = parser.parse_args()

    if args.rollback:
        ensure_nltk_data()
        log_file = args.log_file if not args.no_log else None
        success = rollback(args.rollback, silent=args.silent, log_file=log_file)
        sys.exit(0 if success else 1)

    batch_mode = args.input or args.output or args.mode

    if batch_mode:
        if not args.input or not args.output or not args.mode:
            print("Error: In batch mode, --input, --output, and --mode are all required.")
            print("Use --help for more information.")
            sys.exit(1)

        ensure_nltk_data()

        log_file = None
        if args.silent and not args.no_log:
            log_file = args.log_file

        profile = None
        if args.profile:
            profile = load_profile(args.profile)
            if not profile:
                print(f"Error: Profile '{args.profile}' not found in config/profiles.json")
                sys.exit(1)

        result = run_organize_flow(
            input_path=args.input,
            output_path=args.output,
            mode=args.mode,
            dry_run=args.dry_run,
            silent=args.silent,
            log_file=log_file,
            profile=profile,
            duplicate_strategy=args.duplicate,
        )

        if result is None:
            sys.exit(1)

    else:
        interactive_mode()


if __name__ == '__main__':
    main()
