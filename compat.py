from output_manager import OutputManager
from file_utils import read_file_data as _read_file_data, display_directory_tree as _display_directory_tree
from data_processing_common import (
    process_files_by_date as _process_files_by_date,
    process_files_by_type as _process_files_by_type,
    execute_operations as _execute_operations,
)
from image_data_processing import process_image_files as _process_image_files
from text_data_processing import process_text_files as _process_text_files
from main import initialize_models as _initialize_models


def _om(silent=False, log_file=None, dry_run=False, output_manager=None):
    return OutputManager.from_params(output_manager, silent=silent, log_file=log_file, dry_run=dry_run)


def read_file_data(file_path, silent=False, log_file=None, output_manager=None):
    return _read_file_data(file_path, output_manager=_om(silent, log_file, output_manager=output_manager))


def display_directory_tree(path, silent=False, log_file=None, output_manager=None):
    return _display_directory_tree(path, output_manager=_om(silent, log_file, output_manager=output_manager))


def process_files_by_date(file_paths, output_path, dry_run=False, silent=False, log_file=None, output_manager=None):
    return _process_files_by_date(file_paths, output_path, output_manager=_om(silent, log_file, dry_run, output_manager))


def process_files_by_type(file_paths, output_path, dry_run=False, silent=False, log_file=None, output_manager=None):
    return _process_files_by_type(file_paths, output_path, output_manager=_om(silent, log_file, dry_run, output_manager))


def execute_operations(operations, dry_run=False, silent=False, log_file=None, output_manager=None):
    return _execute_operations(operations, output_manager=_om(silent, log_file, dry_run, output_manager))


def process_image_files(image_paths, image_inference, text_inference, silent=False, log_file=None, output_manager=None):
    return _process_image_files(image_paths, image_inference, text_inference, output_manager=_om(silent, log_file, output_manager=output_manager))


def process_text_files(text_tuples, text_inference, silent=False, log_file=None, output_manager=None):
    return _process_text_files(text_tuples, text_inference, output_manager=_om(silent, log_file, output_manager=output_manager))


def initialize_models(silent=False, log_file=None, output_manager=None):
    return _initialize_models(output_manager=_om(silent, log_file, output_manager=output_manager))
