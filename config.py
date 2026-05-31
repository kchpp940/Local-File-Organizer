import os
import json
import copy
from typing import Dict, Any, Optional, List, Callable, Tuple


DEFAULT_PROFILE = {
    "name": "default",
    "mode": "type",
    "output_path": None,
    "silent_mode": False,
    "log_file": "operation_log.txt",
    "dry_run": True,
    "duplicate_strategy": "keep_all",
    "file_type_rules": {
        "image_extensions": [
            ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tiff", ".webp"
        ],
        "text_extensions": [
            ".txt", ".md", ".docx", ".doc", ".pdf", ".xls", ".xlsx",
            ".ppt", ".pptx", ".csv", ".epub", ".mobi", ".azw", ".azw3"
        ],
        "type_subfolders": {
            "plain_text_files": [".txt", ".md"],
            "doc_files": [".doc", ".docx"],
            "pdf_files": [".pdf"],
            "xls_files": [".xls", ".xlsx"],
            "ppt_files": [".ppt", ".pptx"],
            "csv_files": [".csv"],
            "ebooks": [".epub", ".mobi", ".azw", ".azw3"]
        }
    }
}


VALID_DUPLICATE_STRATEGIES = ["keep_all", "skip_duplicates", "move_to_duplicates"]
VALID_MODES = ["content", "date", "type"]

CONFIG_FIELDS = [
    "mode",
    "output_path",
    "silent_mode",
    "log_file",
    "dry_run",
    "duplicate_strategy",
    "file_type_rules"
]


class ResolvedConfig:
    """Immutable resolved configuration view.

    Created by Config.resolve(), represents the final configuration
    after applying profile defaults, CLI overrides, and interactive selections.
    """

    def __init__(self, data: Dict[str, Any]):
        self._data = copy.deepcopy(data)
        self._validate()

    def _validate(self) -> None:
        if self._data.get("mode") not in VALID_MODES:
            raise ValueError(f"Invalid mode: {self._data.get('mode')}")
        if self._data.get("duplicate_strategy") not in VALID_DUPLICATE_STRATEGIES:
            raise ValueError(f"Invalid duplicate_strategy: {self._data.get('duplicate_strategy')}")
        if not isinstance(self._data.get("silent_mode"), bool):
            raise ValueError("silent_mode must be a boolean")
        if not isinstance(self._data.get("dry_run"), bool):
            raise ValueError("dry_run must be a boolean")

    def get(self, key: str, default: Any = None) -> Any:
        keys = key.split('.')
        value = self._data
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value

    @property
    def profile_name(self) -> str:
        return self._data.get("name", "default")

    @property
    def mode(self) -> str:
        return self._data.get("mode", "type")

    @property
    def output_path(self) -> Optional[str]:
        return self._data.get("output_path")

    @property
    def silent_mode(self) -> bool:
        return self._data.get("silent_mode", False)

    @property
    def log_file(self) -> str:
        return self._data.get("log_file", "operation_log.txt")

    @property
    def dry_run(self) -> bool:
        return self._data.get("dry_run", True)

    @property
    def duplicate_strategy(self) -> str:
        return self._data.get("duplicate_strategy", "keep_all")

    @property
    def file_type_rules(self) -> Dict[str, Any]:
        return copy.deepcopy(self._data.get("file_type_rules", {}))

    @property
    def image_extensions(self) -> List[str]:
        return self.file_type_rules.get("image_extensions", [])

    @property
    def text_extensions(self) -> List[str]:
        return self.file_type_rules.get("text_extensions", [])

    @property
    def type_subfolders(self) -> Dict[str, List[str]]:
        return self.file_type_rules.get("type_subfolders", {})

    def get_default_output_path(self, input_path: str) -> str:
        if self.output_path:
            return self.output_path
        return os.path.join(os.path.dirname(input_path), 'organized_folder')

    def to_dict(self) -> Dict[str, Any]:
        return copy.deepcopy(self._data)

    def __repr__(self) -> str:
        return (
            f"ResolvedConfig(profile='{self.profile_name}', "
            f"mode='{self.mode}', silent={self.silent_mode}, "
            f"dry_run={self.dry_run}, strategy='{self.duplicate_strategy}')"
        )


class Config:
    def __init__(self, config_dir: str = None):
        if config_dir is None:
            config_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config")
        self.config_dir = config_dir
        self.profiles_file = os.path.join(config_dir, "profiles.json")
        self._profiles: Dict[str, Dict[str, Any]] = {}
        self._current_profile: str = "default"
        self._load_profiles()

    def _load_profiles(self) -> None:
        self._profiles = {}

        if os.path.exists(self.profiles_file):
            try:
                with open(self.profiles_file, 'r', encoding='utf-8') as f:
                    file_profiles = json.load(f)
                    for name, profile in file_profiles.items():
                        self._profiles[name] = self._merge_profile(
                            DEFAULT_PROFILE, profile
                        )
            except Exception as e:
                print(f"Warning: Failed to load profiles.json: {e}")

        if "default" not in self._profiles:
            self._profiles["default"] = copy.deepcopy(DEFAULT_PROFILE)
            self._profiles["default"]["name"] = "default"

    def _merge_profile(self, default: Dict, override: Dict) -> Dict:
        result = copy.deepcopy(default)
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result

    def _deep_merge(self, base: Dict, override: Dict) -> Dict:
        result = copy.deepcopy(base)
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result

    def save(self) -> None:
        os.makedirs(self.config_dir, exist_ok=True)
        with open(self.profiles_file, 'w', encoding='utf-8') as f:
            json.dump(self._profiles, f, indent=2, ensure_ascii=False)

    def get(self, key: str, default: Any = None) -> Any:
        keys = key.split('.')
        profile = self._profiles.get(self._current_profile, {})
        value = profile
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value

    def set(self, key: str, value: Any) -> None:
        keys = key.split('.')
        if self._current_profile not in self._profiles:
            self._profiles[self._current_profile] = copy.deepcopy(DEFAULT_PROFILE)
            self._profiles[self._current_profile]["name"] = self._current_profile
        profile = self._profiles[self._current_profile]
        for k in keys[:-1]:
            if k not in profile or not isinstance(profile[k], dict):
                profile[k] = {}
            profile = profile[k]
        profile[keys[-1]] = value

    @property
    def current_profile(self) -> str:
        return self._current_profile

    @current_profile.setter
    def current_profile(self, name: str) -> None:
        if name not in self._profiles:
            raise ValueError(f"Profile '{name}' does not exist")
        self._current_profile = name

    def get_profile(self, name: Optional[str] = None) -> Dict[str, Any]:
        if name is None:
            name = self._current_profile
        return copy.deepcopy(self._profiles.get(name, {}))

    def set_profile(self, name: str, profile_data: Dict[str, Any]) -> None:
        if name not in self._profiles:
            self._profiles[name] = copy.deepcopy(DEFAULT_PROFILE)
        self._profiles[name] = self._merge_profile(
            self._profiles[name], profile_data
        )
        self._profiles[name]["name"] = name

    def delete_profile(self, name: str) -> None:
        if name == "default":
            raise ValueError("Cannot delete default profile")
        if name not in self._profiles:
            raise ValueError(f"Profile '{name}' does not exist")
        del self._profiles[name]
        if self._current_profile == name:
            self._current_profile = "default"

    def list_profiles(self) -> List[str]:
        return list(self._profiles.keys())

    @property
    def mode(self) -> str:
        return self.get("mode", "type")

    @mode.setter
    def mode(self, value: str) -> None:
        self.set("mode", value)

    @property
    def output_path(self) -> Optional[str]:
        return self.get("output_path")

    @output_path.setter
    def output_path(self, value: Optional[str]) -> None:
        self.set("output_path", value)

    @property
    def silent_mode(self) -> bool:
        return self.get("silent_mode", False)

    @silent_mode.setter
    def silent_mode(self, value: bool) -> None:
        self.set("silent_mode", value)

    @property
    def log_file(self) -> str:
        return self.get("log_file", "operation_log.txt")

    @log_file.setter
    def log_file(self, value: str) -> None:
        self.set("log_file", value)

    @property
    def dry_run(self) -> bool:
        return self.get("dry_run", True)

    @dry_run.setter
    def dry_run(self, value: bool) -> None:
        self.set("dry_run", value)

    @property
    def duplicate_strategy(self) -> str:
        return self.get("duplicate_strategy", "keep_all")

    @duplicate_strategy.setter
    def duplicate_strategy(self, value: str) -> None:
        if value not in VALID_DUPLICATE_STRATEGIES:
            raise ValueError(
                f"Invalid duplicate strategy: {value}. Must be one of {VALID_DUPLICATE_STRATEGIES}"
            )
        self.set("duplicate_strategy", value)

    @property
    def file_type_rules(self) -> Dict[str, Any]:
        return copy.deepcopy(self.get("file_type_rules", {}))

    @property
    def image_extensions(self) -> List[str]:
        return self.file_type_rules.get("image_extensions", [])

    @property
    def text_extensions(self) -> List[str]:
        return self.file_type_rules.get("text_extensions", [])

    @property
    def type_subfolders(self) -> Dict[str, List[str]]:
        return self.file_type_rules.get("type_subfolders", {})

    def get_default_output_path(self, input_path: str) -> str:
        if self.output_path:
            return self.output_path
        return os.path.join(os.path.dirname(input_path), 'organized_folder')

    def resolve(
        self,
        overrides: Optional[Dict[str, Any]] = None,
        profile_name: Optional[str] = None,
        interactive: bool = False,
        input_prompts: Optional[Dict[str, Callable[[], Any]]] = None
    ) -> ResolvedConfig:
        """Resolve the final configuration through the unified chain.

        Chain: profile defaults -> CLI overrides -> interactive selections

        Args:
            overrides: Dictionary of CLI/API overrides (e.g., {'mode': 'date', 'silent_mode': True})
            profile_name: Profile name to use, defaults to current_profile
            interactive: If True, prompt user for missing required values
            input_prompts: Dictionary of field name to prompt function for interactive mode

        Returns:
            ResolvedConfig: Immutable resolved configuration
        """
        if profile_name is None:
            profile_name = self._current_profile
        if profile_name not in self._profiles:
            raise ValueError(f"Profile '{profile_name}' does not exist")

        # Step 1: Start with profile defaults
        resolved = copy.deepcopy(self._profiles[profile_name])

        # Step 2: Apply overrides
        if overrides:
            for key, value in overrides.items():
                if key in CONFIG_FIELDS:
                    if isinstance(resolved.get(key), dict) and isinstance(value, dict):
                        resolved[key] = self._deep_merge(resolved[key], value)
                    else:
                        resolved[key] = value

        # Step 3: Interactive prompts for missing values
        if interactive and input_prompts:
            for field, prompt_func in input_prompts.items():
                if field not in overrides or overrides.get(field) is None:
                    resolved[field] = prompt_func()

        # Validate and return immutable config
        return ResolvedConfig(resolved)

    def build_runtime_config(
        self,
        input_path: str,
        overrides: Optional[Dict[str, Any]] = None,
        profile_name: Optional[str] = None,
        interactive: bool = False,
        input_prompts: Optional[Dict[str, Callable[[], Any]]] = None
    ) -> ResolvedConfig:
        """Build final runtime configuration for file organization.

        Unified entry point for both CLI and interactive modes.
        Resolves output_path based on input_path if not explicitly provided.

        Chain: profile defaults -> CLI overrides -> interactive selections -> output_path resolution

        Args:
            input_path: Input directory being organized (used for default output_path)
            overrides: Dictionary of overrides from CLI or interactive choices
            profile_name: Profile name to use
            interactive: If True, prompt for missing values
            input_prompts: Prompt functions for interactive mode

        Returns:
            ResolvedConfig: Final immutable runtime configuration
        """
        # First resolve through the standard chain
        resolved = self.resolve(
            overrides=overrides,
            profile_name=profile_name,
            interactive=interactive,
            input_prompts=input_prompts
        )

        # Now build the final runtime config with output_path resolution
        data = resolved.to_dict()

        # Resolve output_path if not set
        if not data.get('output_path'):
            data['output_path'] = os.path.join(
                os.path.dirname(input_path),
                'organized_folder'
            )

        return ResolvedConfig(data)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "profiles": copy.deepcopy(self._profiles),
            "current_profile": self._current_profile
        }

    def __repr__(self) -> str:
        return (
            f"Config(current_profile='{self._current_profile}', "
            f"profiles={self.list_profiles()})"
        )
