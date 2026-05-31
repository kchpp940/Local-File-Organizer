import os
import sys
import argparse

from config import Config, VALID_DUPLICATE_STRATEGIES, VALID_MODES
from cli.organize import organize_files


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Local File Organizer - Organize your files intelligently",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --list-profiles
  %(prog)s -i ./sample_data --mode type
  %(prog)s -i ./sample_data -o ./organized --mode date --silent
  %(prog)s -i ./sample_data --profile my_test_profile
  %(prog)s -i ./sample_data --duplicate-strategy move_to_duplicates
        """
    )

    parser.add_argument(
        "-i", "--input",
        required=False,
        help="Input directory path to organize"
    )
    parser.add_argument(
        "-o", "--output",
        help="Output directory path (default: ./organized_folder in input parent)"
    )
    parser.add_argument(
        "-m", "--mode",
        choices=VALID_MODES,
        help=f"Organization mode: {', '.join(VALID_MODES)} (default: from profile)"
    )
    parser.add_argument(
        "-p", "--profile",
        help="Profile name to use (default: current profile in config)"
    )
    parser.add_argument(
        "-s", "--silent",
        action="store_true",
        help="Enable silent mode (log to file instead of terminal)"
    )
    parser.add_argument(
        "--log-file",
        help="Log file path for silent mode (default: operation_log.txt)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without actually doing it"
    )
    parser.add_argument(
        "--no-dry-run",
        action="store_true",
        help="Execute operations immediately (skip dry run)"
    )
    parser.add_argument(
        "-d", "--duplicate-strategy",
        choices=VALID_DUPLICATE_STRATEGIES,
        help=f"Strategy for handling duplicates: {', '.join(VALID_DUPLICATE_STRATEGIES)} (default: from profile)"
    )
    parser.add_argument(
        "--list-profiles",
        action="store_true",
        help="List all available profiles and exit"
    )
    parser.add_argument(
        "--save-profile",
        metavar="NAME",
        help="Save current settings as a new profile with given name"
    )

    return parser.parse_args()


def build_cli_overrides(args: argparse.Namespace) -> dict:
    overrides = {}
    if args.mode:
        overrides["mode"] = args.mode
    if args.output:
        overrides["output_path"] = args.output
    if args.silent:
        overrides["silent_mode"] = True
    if args.log_file:
        overrides["log_file"] = args.log_file
    if args.dry_run:
        overrides["dry_run"] = True
    if args.no_dry_run:
        overrides["dry_run"] = False
    if args.duplicate_strategy:
        overrides["duplicate_strategy"] = args.duplicate_strategy
    return overrides


def main_cli() -> int:
    args = parse_args()

    config = Config()

    if args.list_profiles:
        print("Available profiles:")
        for profile in config.list_profiles():
            marker = " *" if profile == config.current_profile else ""
            print(f"  {profile}{marker}")
            if profile == config.current_profile:
                p = config.get_profile(profile)
                print(f"    mode: {p.get('mode')}, silent: {p.get('silent_mode')}, "
                      f"strategy: {p.get('duplicate_strategy')}")
        return 0

    if not args.input:
        print("Error: --input/-i is required for file operations", file=sys.stderr)
        print("Use --list-profiles to view available profiles without input path", file=sys.stderr)
        return 1

    if not os.path.exists(args.input):
        print(f"Error: Input path '{args.input}' does not exist", file=sys.stderr)
        return 1

    overrides = build_cli_overrides(args)

    profile_name = args.profile if args.profile else config.current_profile
    if profile_name not in config.list_profiles():
        print(f"Error: Profile '{profile_name}' does not exist", file=sys.stderr)
        print(f"Available profiles: {', '.join(config.list_profiles())}", file=sys.stderr)
        return 1

    runtime_config = config.build_runtime_config(
        input_path=args.input,
        overrides=overrides,
        profile_name=profile_name
    )

    print(f"Using profile: {runtime_config.profile_name}")
    print(f"Runtime config: {runtime_config}")
    print("-" * 50)

    result = organize_files(runtime_config, args.input)

    if args.save_profile:
        try:
            config.set_profile(args.save_profile, runtime_config.to_dict())
            config.current_profile = args.save_profile
            config.save()
            print(f"Profile '{args.save_profile}' saved successfully.")
        except Exception as e:
            print(f"Error saving profile: {e}", file=sys.stderr)
            return 1

    return result
