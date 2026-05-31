import os
import json
import copy
import re
from typing import Dict, List, Optional, Any

PROFILES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config')
PROFILES_FILE = os.path.join(PROFILES_DIR, 'profiles.json')

DEFAULT_PROFILE = {
    'name': 'default',
    'mode': 'content',
    'output_path': None,
    'silent_mode': False,
    'log_file': 'operation_log.txt',
    'file_type_rules': {
        'image_extensions': ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.tiff'],
        'text_extensions': ['.txt', '.md', '.docx', '.doc', '.pdf', '.xls', '.xlsx', '.ppt', '.pptx', '.csv', '.epub', '.mobi', '.azw', '.azw3'],
        'type_subfolders': {
            'plain_text_files': ['.txt', '.md'],
            'doc_files': ['.doc', '.docx'],
            'pdf_files': ['.pdf'],
            'xls_files': ['.xls', '.xlsx'],
            'ppt_files': ['.ppt', '.pptx'],
            'csv_files': ['.csv'],
            'ebooks': ['.epub', '.mobi', '.azw', '.azw3']
        }
    }
}

PROFILE_SCHEMA = {
    'type': 'object',
    'required': ['name', 'mode', 'output_path', 'silent_mode', 'file_type_rules'],
    'properties': {
        'name': {'type': 'string', 'minLength': 1},
        'mode': {'type': 'string', 'enum': ['content', 'date', 'type']},
        'output_path': {'type': ['string', 'null']},
        'silent_mode': {'type': 'boolean'},
        'log_file': {'type': ['string', 'null']},
        'file_type_rules': {
            'type': 'object',
            'required': ['image_extensions', 'text_extensions', 'type_subfolders'],
            'properties': {
                'image_extensions': {
                    'type': 'array',
                    'items': {'type': 'string', 'pattern': r'^\.[a-zA-Z0-9]+$'}
                },
                'text_extensions': {
                    'type': 'array',
                    'items': {'type': 'string', 'pattern': r'^\.[a-zA-Z0-9]+$'}
                },
                'type_subfolders': {
                    'type': 'object',
                    'additionalProperties': {
                        'type': 'array',
                        'items': {'type': 'string', 'pattern': r'^\.[a-zA-Z0-9]+$'}
                    }
                }
            }
        }
    }
}


class ValidationError(Exception):
    """Raised when profile validation fails."""
    pass


class ProfileManager:
    """Unified profile configuration manager."""

    def __init__(self, profiles_file: Optional[str] = None):
        self.profiles_file = profiles_file or PROFILES_FILE
        self._ensure_storage()
        self._profiles: Dict[str, Dict] = {}
        self._load()

    def _ensure_storage(self) -> None:
        """Ensure storage directory and file exist."""
        os.makedirs(os.path.dirname(self.profiles_file), exist_ok=True)
        if not os.path.exists(self.profiles_file):
            with open(self.profiles_file, 'w', encoding='utf-8') as f:
                json.dump({}, f, indent=2, ensure_ascii=False)

    def _load(self) -> None:
        """Load profiles from storage."""
        try:
            with open(self.profiles_file, 'r', encoding='utf-8') as f:
                raw_profiles = json.load(f)
            self._profiles = {}
            for name, data in raw_profiles.items():
                try:
                    profile = self._merge_with_defaults(data)
                    self._validate_profile(profile)
                    self._profiles[name] = profile
                except ValidationError as e:
                    print(f"Warning: Skipping invalid profile '{name}': {e}")
        except (json.JSONDecodeError, IOError) as e:
            print(f"Warning: Could not load profiles: {e}")
            self._profiles = {}

    def _save(self) -> None:
        """Save profiles to storage."""
        with open(self.profiles_file, 'w', encoding='utf-8') as f:
            json.dump(self._profiles, f, indent=2, ensure_ascii=False)

    def _validate_profile(self, profile: Dict[str, Any]) -> None:
        """Validate profile against schema."""
        schema = PROFILE_SCHEMA

        for field in schema['required']:
            if field not in profile:
                raise ValidationError(f"Missing required field: {field}")

        if not isinstance(profile['name'], str) or len(profile['name'].strip()) == 0:
            raise ValidationError("'name' must be a non-empty string")

        if profile['mode'] not in schema['properties']['mode']['enum']:
            raise ValidationError(f"'mode' must be one of: {schema['properties']['mode']['enum']}")

        if profile['output_path'] is not None and not isinstance(profile['output_path'], str):
            raise ValidationError("'output_path' must be a string or null")

        if not isinstance(profile['silent_mode'], bool):
            raise ValidationError("'silent_mode' must be a boolean")

        rules = profile['file_type_rules']
        for field in ['image_extensions', 'text_extensions', 'type_subfolders']:
            if field not in rules:
                raise ValidationError(f"Missing 'file_type_rules.{field}'")

        ext_pattern = re.compile(r'^\.[a-zA-Z0-9]+$')
        for ext_list_name in ['image_extensions', 'text_extensions']:
            ext_list = rules[ext_list_name]
            if not isinstance(ext_list, list):
                raise ValidationError(f"'file_type_rules.{ext_list_name}' must be a list")
            for ext in ext_list:
                if not isinstance(ext, str) or not ext_pattern.match(ext):
                    raise ValidationError(f"Invalid extension '{ext}' in {ext_list_name}")

        if not isinstance(rules['type_subfolders'], dict):
            raise ValidationError("'file_type_rules.type_subfolders' must be an object")
        for folder_name, exts in rules['type_subfolders'].items():
            if not isinstance(exts, list):
                raise ValidationError(f"'type_subfolders.{folder_name}' must be a list")
            for ext in exts:
                if not isinstance(ext, str) or not ext_pattern.match(ext):
                    raise ValidationError(f"Invalid extension '{ext}' in type_subfolders.{folder_name}")

    def _merge_with_defaults(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Deep merge profile data with defaults."""
        result = copy.deepcopy(DEFAULT_PROFILE)

        if 'name' in data:
            result['name'] = data['name']
        if 'mode' in data:
            result['mode'] = data['mode']
        if 'output_path' in data:
            result['output_path'] = data['output_path']
        if 'silent_mode' in data:
            result['silent_mode'] = data['silent_mode']
        if 'log_file' in data:
            result['log_file'] = data['log_file']

        if 'file_type_rules' in data and isinstance(data['file_type_rules'], dict):
            rules = data['file_type_rules']
            if 'image_extensions' in rules and isinstance(rules['image_extensions'], list):
                result['file_type_rules']['image_extensions'] = copy.deepcopy(rules['image_extensions'])
            if 'text_extensions' in rules and isinstance(rules['text_extensions'], list):
                result['file_type_rules']['text_extensions'] = copy.deepcopy(rules['text_extensions'])
            if 'type_subfolders' in rules and isinstance(rules['type_subfolders'], dict):
                merged_subfolders = copy.deepcopy(DEFAULT_PROFILE['file_type_rules']['type_subfolders'])
                for folder_name, exts in rules['type_subfolders'].items():
                    if isinstance(exts, list):
                        merged_subfolders[folder_name] = copy.deepcopy(exts)
                result['file_type_rules']['type_subfolders'] = merged_subfolders

        return result

    def list(self) -> List[str]:
        """List all profile names."""
        return sorted(self._profiles.keys())

    def get(self, name: str) -> Optional[Dict[str, Any]]:
        """Get a profile by name."""
        return copy.deepcopy(self._profiles.get(name))

    def get_default(self) -> Dict[str, Any]:
        """Get a copy of the default profile template."""
        return copy.deepcopy(DEFAULT_PROFILE)

    def create(self, name: str, mode: str, output_path: Optional[str] = None,
               silent_mode: bool = False, file_type_rules: Optional[Dict] = None,
               log_file: Optional[str] = None, overwrite: bool = False) -> Dict[str, Any]:
        """Create a new profile."""
        if not overwrite and name in self._profiles:
            raise ValidationError(f"Profile '{name}' already exists. Use overwrite=True to replace it.")

        profile_data = {
            'name': name,
            'mode': mode,
            'output_path': output_path,
            'silent_mode': silent_mode,
            'log_file': log_file or ('operation_log.txt' if silent_mode else None),
            'file_type_rules': file_type_rules or {}
        }

        profile = self._merge_with_defaults(profile_data)
        self._validate_profile(profile)
        self._profiles[name] = profile
        self._save()
        return copy.deepcopy(profile)

    def update(self, name: str, mode: Optional[str] = None,
               output_path: Optional[str] = None, silent_mode: Optional[bool] = None,
               file_type_rules: Optional[Dict] = None, log_file: Optional[str] = None,
               new_name: Optional[str] = None) -> Dict[str, Any]:
        """Update an existing profile. Use new_name to rename."""
        if name not in self._profiles:
            raise ValidationError(f"Profile '{name}' does not exist")

        existing = self._profiles[name]
        updated = copy.deepcopy(existing)

        if mode is not None:
            updated['mode'] = mode
        if output_path is not None:
            updated['output_path'] = output_path
        if silent_mode is not None:
            updated['silent_mode'] = silent_mode
        if file_type_rules is not None:
            updated['file_type_rules'] = file_type_rules
        if log_file is not None:
            updated['log_file'] = log_file
        if new_name is not None:
            updated['name'] = new_name

        profile = self._merge_with_defaults(updated)
        self._validate_profile(profile)

        if new_name is not None and new_name != name:
            del self._profiles[name]

        self._profiles[profile['name']] = profile
        self._save()
        return copy.deepcopy(profile)

    def delete(self, name: str) -> bool:
        """Delete a profile."""
        if name in self._profiles:
            del self._profiles[name]
            self._save()
            return True
        return False

    def validate(self, profile_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and return a complete profile with defaults merged in."""
        profile = self._merge_with_defaults(profile_data)
        self._validate_profile(profile)
        return profile

    def apply(self, name: str, input_path: Optional[str] = None) -> Dict[str, Any]:
        """
        Apply a profile and return the runtime configuration ready for execution.
        Resolves output_path based on input_path if needed.
        """
        profile = self.get(name)
        if not profile:
            raise ValidationError(f"Profile '{name}' does not exist")

        runtime_config = copy.deepcopy(profile)

        if runtime_config['output_path'] is None and input_path:
            runtime_config['output_path'] = os.path.join(
                os.path.dirname(os.path.abspath(input_path)),
                'organized_folder'
            )

        if runtime_config['silent_mode']:
            runtime_config['log_file'] = runtime_config.get('log_file') or 'operation_log.txt'
        else:
            runtime_config['log_file'] = None

        return runtime_config

    def get_extension_map(self, file_type_rules: Dict[str, Any]) -> Dict[str, str]:
        """
        Build a flat extension -> subfolder map from type_subfolders.
        Used by type mode for file classification.
        """
        ext_map = {}
        for subfolder, exts in file_type_rules.get('type_subfolders', {}).items():
            for ext in exts:
                ext_map[ext.lower()] = subfolder
        return ext_map


_default_manager: Optional[ProfileManager] = None


def get_manager() -> ProfileManager:
    """Get the default profile manager instance."""
    global _default_manager
    if _default_manager is None:
        _default_manager = ProfileManager()
    return _default_manager


def list_profiles() -> List[str]:
    return get_manager().list()


def get_profile(name: str) -> Optional[Dict[str, Any]]:
    return get_manager().get(name)


def get_default_profile() -> Dict[str, Any]:
    return get_manager().get_default()


def save_profile(name: str, mode: str, output_path: Optional[str] = None,
                 silent_mode: bool = False, file_type_rules: Optional[Dict] = None,
                 overwrite: bool = False) -> Dict[str, Any]:
    return get_manager().create(name, mode, output_path, silent_mode, file_type_rules, overwrite=overwrite)


def update_profile(name: str, mode: Optional[str] = None,
                   output_path: Optional[str] = None, silent_mode: Optional[bool] = None,
                   file_type_rules: Optional[Dict] = None, log_file: Optional[str] = None,
                   new_name: Optional[str] = None) -> Dict[str, Any]:
    return get_manager().update(
        name=name,
        mode=mode,
        output_path=output_path,
        silent_mode=silent_mode,
        file_type_rules=file_type_rules,
        log_file=log_file,
        new_name=new_name
    )


def delete_profile(name: str) -> bool:
    return get_manager().delete(name)


def validate_profile(profile_data: Dict[str, Any]) -> Dict[str, Any]:
    return get_manager().validate(profile_data)


def apply_profile(name: str, input_path: Optional[str] = None) -> Dict[str, Any]:
    return get_manager().apply(name, input_path)


def get_extension_map(file_type_rules: Dict[str, Any]) -> Dict[str, str]:
    return get_manager().get_extension_map(file_type_rules)


def get_default_file_type_rules() -> Dict[str, Any]:
    return copy.deepcopy(DEFAULT_PROFILE['file_type_rules'])


def build_profile_payload(mode: str, output_path: Optional[str],
                          silent_mode: bool, file_type_rules: Dict[str, Any],
                          name: Optional[str] = None) -> Dict[str, Any]:
    """
    Build a complete, validated profile payload that is structurally identical
    regardless of whether it came from loading a saved profile or manual input.

    This ensures that save_profile() always receives a consistent payload
    without the caller having to re-assemble fields.
    """
    payload = {
        'name': name or 'unnamed',
        'mode': mode,
        'output_path': output_path,
        'silent_mode': silent_mode,
        'file_type_rules': copy.deepcopy(file_type_rules),
    }
    return get_manager().validate(payload)


def save_profile_from_payload(name: str, payload: Dict[str, Any],
                              overwrite: bool = False) -> Dict[str, Any]:
    """
    Save a profile directly from a complete payload (as returned by
    build_profile_payload or get_profile). Does not re-assemble fields.
    """
    validated = get_manager().validate(payload)
    return get_manager().create(
        name=name,
        mode=validated['mode'],
        output_path=validated['output_path'],
        silent_mode=validated['silent_mode'],
        file_type_rules=validated['file_type_rules'],
        log_file=validated.get('log_file'),
        overwrite=overwrite
    )


def merge_file_type_rules(custom_rules: Optional[Dict] = None) -> Dict[str, Any]:
    return get_manager()._merge_with_defaults({'file_type_rules': custom_rules or {}})['file_type_rules']
