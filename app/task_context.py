import os
import time
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any


@dataclass
class TaskContext:
    input_path: str
    output_path: str
    mode: str = ''
    silent: bool = False
    log_file: Optional[str] = None
    dry_run: bool = False
    profile_name: Optional[str] = None
    duplicate_mode: str = 'rename'

    file_paths: List[str] = field(default_factory=list)
    operations: List[Dict[str, Any]] = field(default_factory=list)
    manifest_data: Optional[Dict[str, Any]] = None

    scan_time: float = 0.0

    @property
    def file_type_rules(self) -> Optional[Dict[str, Any]]:
        from app import profile_loader
        return profile_loader.get_file_type_rules(self.profile_name)

    def log(self, message: str) -> None:
        if self.silent and self.log_file:
            with open(self.log_file, 'a') as f:
                f.write(message + '\n')
        else:
            print(message)

    def scan_files(self) -> None:
        from file_utils import collect_file_paths

        start_time = time.time()
        self.file_paths = collect_file_paths(self.input_path)
        end_time = time.time()
        self.scan_time = end_time - start_time

        message = f"Time taken to load file paths: {self.scan_time:.2f} seconds"
        self.log(message)

        if not self.silent:
            print("-" * 50)
            print("Directory tree before organizing:")
            from file_utils import display_directory_tree
            display_directory_tree(self.input_path)
            print("*" * 50)

    def apply_profile(self) -> None:
        if self.profile_name:
            from app import profile_loader
            ctx = {
                'mode': self.mode,
                'output_path': self.output_path,
                'silent': self.silent,
                'log_file': self.log_file,
            }
            ctx = profile_loader.apply_profile_defaults(self.profile_name, ctx)
            self.mode = ctx['mode']
            self.output_path = ctx['output_path']
            self.silent = ctx['silent']
            self.log_file = ctx['log_file']

    def display_proposed_structure(self) -> None:
        from data_processing_common import simulate_directory_tree, print_simulated_tree

        print("-" * 50)
        message = "Proposed directory structure:"
        self.log(message)
        if not self.silent:
            print(os.path.abspath(self.output_path))
            simulated_tree = simulate_directory_tree(self.operations, self.output_path)
            print_simulated_tree(simulated_tree)
            print("-" * 50)
