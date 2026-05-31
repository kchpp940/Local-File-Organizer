import os
import sys
import json
import logging
import argparse

from config import (
    Config,
    ResolvedConfig,
    VALID_DUPLICATE_STRATEGIES,
    VALID_MODES,
)
from exit_codes import (
    EXIT_OK,
    EXIT_PARAM_ERROR,
    EXIT_INPUT_DIR_ERROR,
    EXIT_ROLLBACK_FAILURE,
    format_error,
)
from path_manager import RunPaths


def setup_logging(run_paths: RunPaths, silent: bool = False) -> str:
    log_file = run_paths.log_file_path()
    log_level = logging.WARNING if silent else logging.INFO

    class JSONFormatter(logging.Formatter):
        def format(self, record):
            import datetime
            entry = {
                "ts": datetime.datetime.fromtimestamp(record.created).isoformat(),
                "level": record.levelname,
                "module": record.module,
                "msg": record.getMessage(),
            }
            if record.exc_info and record.exc_info[0]:
                entry["exc"] = self.formatException(record.exc_info)
            return json.dumps(entry, ensure_ascii=False)

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(JSONFormatter())

    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setLevel(log_level)
    console_fmt = logging.Formatter("%(levelname)s %(message)s")
    console_handler.setFormatter(console_fmt)

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)
    root.addHandler(file_handler)
    root.addHandler(console_handler)

    logger = logging.getLogger("organize")
    logger.info("log_file=%s", log_file)
    logger.info("organize_dir=%s", run_paths.organize_dir)
    return log_file


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Local File Organizer - Organize your files intelligently",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exit codes (see exit_codes.py for full definitions):
  0  - OK
  1  - PARAM_ERROR       (invalid args, profile not found, etc.)
  2  - INPUT_DIR_ERROR   (input dir missing, unreadable, no files)
  3  - EXEC_FAILURE      (file operations failed mid-execution)
  4  - ROLLBACK_FAILURE  (rollback did not complete cleanly)

Runtime paths (see path_manager.py for full definitions):
  <output>/.organize/manifest_*.json   - operation manifests
  <output>/.organize/logs/              - JSON log files
  <output>/.organize/rollback_history/  - archived manifests

Examples:
  %(prog)s --list-profiles
  %(prog)s -i ./sample_data --mode type --dry-run
  %(prog)s -i ./sample_data -o ./organized --mode date --silent
  %(prog)s -i ./sample_data --profile my_test_profile
  %(prog)s --rollback ./organized/.organize/manifest_latest.json
  %(prog)s -i ./sample_data --log-dir /var/log/organize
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
        help="Enable silent mode (minimal stderr output, full JSON to log file)"
    )
    parser.add_argument(
        "--log-dir",
        help="Override log directory (default: <output>/.organize/logs/)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Compute operations only, do not execute"
    )
    parser.add_argument(
        "--no-dry-run",
        action="store_true",
        help="Execute operations immediately (skip dry run mode)"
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
    parser.add_argument(
        "--rollback",
        metavar="MANIFEST",
        help="Rollback a previous run by specifying its manifest JSON path"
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
    if args.dry_run:
        overrides["dry_run"] = True
    if args.no_dry_run:
        overrides["dry_run"] = False
    if args.duplicate_strategy:
        overrides["duplicate_strategy"] = args.duplicate_strategy
    return overrides


def _print_error(code: int, message: str, detail=None) -> None:
    err = format_error(code, message, detail)
    print(json.dumps(err, ensure_ascii=False), file=sys.stderr)


def _resolve_organize_dir(manifest_path: str) -> str:
    """Given a manifest path, find the parent .organize directory."""
    dir_path = os.path.dirname(os.path.abspath(manifest_path))
    while dir_path and os.path.basename(dir_path) != ".organize":
        parent = os.path.dirname(dir_path)
        if parent == dir_path:
            break
        dir_path = parent
    if os.path.basename(dir_path) == ".organize":
        return os.path.dirname(dir_path)
    return os.path.dirname(dir_path)


def handle_rollback(args: argparse.Namespace) -> int:
    manifest_path = args.rollback
    if not os.path.isfile(manifest_path):
        _print_error(EXIT_PARAM_ERROR, f"Rollback manifest not found: {manifest_path}")
        return EXIT_PARAM_ERROR

    output_dir = _resolve_organize_dir(manifest_path)
    run_paths = RunPaths(output_dir, log_dir_override=args.log_dir)
    setup_logging(run_paths, silent=args.silent)
    logger = logging.getLogger("organize")

    try:
        from organize_rollback import rollback_operations, save_rollback_history
        from organize_manifest import load_manifest
        ops, meta = load_manifest(manifest_path)
        result_ops = rollback_operations(ops, silent=args.silent, log_file=None)
        save_rollback_history(result_ops, output_dir, original_manifest_path=manifest_path)
        logger.info("rollback completed manifest=%s", manifest_path)
        return EXIT_OK
    except Exception as exc:
        _print_error(
            EXIT_ROLLBACK_FAILURE,
            "Rollback failed",
            detail=str(exc),
        )
        logger.exception("rollback failed")
        return EXIT_ROLLBACK_FAILURE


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
        return EXIT_OK

    if args.rollback:
        if args.input:
            _print_error(EXIT_PARAM_ERROR, "--rollback and --input are mutually exclusive")
            return EXIT_PARAM_ERROR
        return handle_rollback(args)

    if not args.input:
        _print_error(EXIT_PARAM_ERROR, "--input/-i is required for file operations")
        print("Use --list-profiles to view available profiles without input path", file=sys.stderr)
        return EXIT_PARAM_ERROR

    if not os.path.exists(args.input):
        _print_error(EXIT_INPUT_DIR_ERROR, f"Input path '{args.input}' does not exist")
        return EXIT_INPUT_DIR_ERROR

    if not os.path.isdir(args.input):
        _print_error(EXIT_INPUT_DIR_ERROR, f"Input path '{args.input}' is not a directory")
        return EXIT_INPUT_DIR_ERROR

    if not os.access(args.input, os.R_OK):
        _print_error(EXIT_INPUT_DIR_ERROR, f"Input directory is not readable: {args.input}")
        return EXIT_INPUT_DIR_ERROR

    overrides = build_cli_overrides(args)

    profile_name = args.profile if args.profile else config.current_profile
    if profile_name not in config.list_profiles():
        _print_error(
            EXIT_PARAM_ERROR,
            f"Profile '{profile_name}' does not exist",
            detail=f"Available profiles: {', '.join(config.list_profiles())}",
        )
        return EXIT_PARAM_ERROR

    runtime_config = config.build_runtime_config(
        input_path=args.input,
        overrides=overrides,
        profile_name=profile_name
    )

    run_paths = RunPaths(runtime_config.output_path, log_dir_override=args.log_dir)
    setup_logging(run_paths, silent=args.silent)
    logger = logging.getLogger("organize")

    logger.info(
        "config input=%s output=%s mode=%s dry_run=%s profile=%s",
        args.input,
        runtime_config.output_path,
        runtime_config.mode,
        runtime_config.dry_run,
        profile_name,
    )

    if not args.silent:
        print(f"Using profile: {runtime_config.profile_name}")
        print(f"Runtime config: {runtime_config}")
        print(f"Log file: {run_paths.log_file_path()}")
        print("-" * 50)

    from cli.organize import organize_files
    result = organize_files(runtime_config, args.input, run_paths)

    if args.save_profile:
        try:
            config.set_profile(args.save_profile, runtime_config.to_dict())
            config.current_profile = args.save_profile
            config.save()
            logger.info("profile saved name=%s", args.save_profile)
            if not args.silent:
                print(f"Profile '{args.save_profile}' saved successfully.")
        except Exception as e:
            _print_error(EXIT_PARAM_ERROR, f"Error saving profile: {e}")
            return EXIT_PARAM_ERROR

    return result
